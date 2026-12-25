# SubtitleGapFiller 开发规范

本文件记录本项目在开发中踩过的坑与必须遵守的规则。改动代码前请完整阅读。

---

## 一、动手前：先定义口径，再改代码

### 1.1 统计口径必须先确认

「什么算一部电影」这类业务定义，**先写成表格与人确认，再改代码**。
本项目曾因口径未定义清楚，连续改了 6 个版本（2.34 → 2.41）。

当前口径（已确认）：

| 场景 | 算几部 |
|---|---|
| `.remuxing.` 等封装中间产物 | 0（不计入，扫描阶段跳过） |
| 同目录下 `.iso` + `.mkv` 并存 | 1 部 |
| 同目录多个 nfo（旧文件未清理） | 不影响（nfo 不参与统计） |
| 同名不同年份 | 2 部 |
| 同名不同目录 | 2 部 |
| 记录存在但文件已删除 | 不计入（须校验 `Path.is_file()`） |
| CD1 + CD2 / Disc1 + Disc2 分卷 | 1 部（2 卷，显示合并、下载分开） |

去重键：**`目录 + 标题 + 年份`**

年份取值顺序：`目录名（片名 (年份)/）` → nfo 里的 year → 文件名。
**文件名必须最后考虑**：`xxx 1080p PCM.iso` 里的 `1080p` 会被误判成 1980 年。

### 1.2 状态机必须先在文档里写清

本项目有多个互相影响的标志位，**改动前先把语义写下来，再逐处对照**：

| 标志 | 含义 | 谁设置 | 谁清除 |
|---|---|---|---|
| `_stop` | 停止扫描：扫描线程退出，当前文件处理完 | `orchestrator.stop()` | `scan()` 开头、`start_fill_worker()` 启动前 |
| `_fill_stop` | 停止下载线程：队列保留，下次继续 | `stop_fill_worker()` | `start_fill_worker()` 启动前 |
| `_scan_running` | 只读状态：下载线程据此判断「队列空了要不要再等」 | `scan()` | `scan()` 结束 |

**历史事故**：
- v2.37.0：`stop()` 里调用了 `stop_fill_worker()`，把 `_fill_stop` 永久置位 → 点过一次「停止扫描」后，下载线程再也起不来。
- v2.37.3：`_fill_loop` 的循环条件写成 `while not self._fill_stop.is_set() and not self._stop.is_set()` → 同样导致线程退出。

**规则**：`_stop` 只属于扫描，**下载线程只看 `_fill_stop`**。

---

## 二、写代码时

### 2.1 接口参数必须实测

MoviePilot 插件接口的参数传递方式**不能凭假定**。已踩过的坑：

| 接口 | 错误 | 后果 |
|---|---|---|
| `api_scan` | 只读 query 参数，前端把 `mode` 放在 body | 「缓存扫描」被当成「全盘扫描」 |
| `test_provider` | 只读来源配置，绕过代理总开关 | 代理设置不生效 |

**规则**：每个接口写完，用 `urllib` 发一次真实请求，打印返回结果确认参数生效，**再改前端**。

后端同时兼容 query 与 body 更稳妥：

```python
path = str(path or payload.get("path") or "")
```

### 2.2 队列与统计必须同源

**同一份数据不要在两个地方用不同逻辑算**。已踩过的坑：

- 队列视图用 `gaps()[:200]`（硬截断 200 条），与下载线程实际消费的 `queue()` 不是同一份数据 → 缺口 474 部却只显示 200 条。

**规则**：展示层直接读业务本体（`store.queue()`），需要聚合就聚合同一份数据，不要另算一份。

### 2.3 入队必须去重、限量

多次扫描会把同一批文件反复入队。已踩过的坑：
- v2.40.2 之前，连续几次扫描累积了 19 条重复项（488 条 vs 469 个唯一路径）。

**规则**：
- `enqueue()` 同路径不重复入队
- 队列有长度上限（当前 500）
- 扫描开始时重置队列（`replace_queue([])`），结束时 `dedupe_queue()` 兜底

### 2.4 文件存在性必须校验

原盘转封装后 `.iso` 会被删除，但状态文件里的记录还在 → 同一部片看起来有「两个版本」。

**规则**：凡是要统计或展示记录的地方，都过一遍 `Path(path).is_file()`。
扫描结束后调用 `store.prune_missing()` 自动清理。

### 2.5 `ffprobe` / 大文件探测要走缓存

内封字幕探测按「路径 + 大小 + 修改时间」缓存，三者都没变就复用结论。
否则全盘扫描 15000 个文件要一小时。

---

## 三、交付前：必须对账

### 3.1 打印自洽性检查

统计类改动，交付前**必须打印并检查**：

```
已扫描电影: 2495 部
缺字幕:     468 部
已满足:    2027 部
自洽: 468 + 2027 = 2495          ✅
队列行数(按部): 468
一致: ✅
```

**不自洽就不交付。**

历史事故：788 + 2026 = 2814 ≠ 2833，差 19 —— 因为一部片可能同时在缺口侧和有字侧各算一次。
修法：以「任一版本有中字即算满足」为准，`gap = total - ok`。

### 3.2 在隔离环境测试，不碰生产数据

**禁止在真实媒体库上跑测试扫描**。会污染 `state.json`、制造重复队列项、消耗站点配额。

测试方式：在 `/config/temp` 造假的 `state.json` 与假目录，用真实类跑逻辑。

### 3.3 用户指出方向不同时，先按用户方向验证

本项目曾把「记录残留」误判为「NFO 文件重复」，用户指出后才查清是 `.iso` 已删除。

**规则**：用户提出的方向优先验证，不要先辩解。

---

## 四、发布流程

```bash
# 1. 语法校验
python -c "import ast; ast.parse(open('xxx.py', encoding='utf-8').read())"

# 2. 同步到运行实例
cp /config/local-plugins/plugins.v3/subtitlegapfiller/*.py \
   /app/app/plugins/subtitlegapfiller/
rm -rf /app/app/plugins/subtitlegapfiller/__pycache__

# 3. 前端构建（如改动前端）
export PATH=/config/tools/node/bin:$PATH
cd frontend && npm run build
rm -rf ../dist && cp -r dist ../dist
rm -rf /app/app/plugins/subtitlegapfiller/dist
cp -r ../dist /app/app/plugins/subtitlegapfiller/dist

# 4. 升版本号：__init__.py 的 plugin_version
#    + package.v3.json（插件目录与 /config/local-plugins/package.v3.json 两份都要改）

# 5. 重载
POST http://127.0.0.1:3001/api/v1/plugin/reload/SubtitleGapFiller?apikey=<API_TOKEN>

# 6. 验证接口返回
GET .../status  → version 是否正确
GET .../overview → 数字是否自洽

# 7. 备份
cd /config/local-plugins-backups && python backup_version.py --plugin subtitlegapfiller
```

### 版本号规则

逐次递增，数字到 9 进 1：`2.39.9 → 2.40.0`，`2.9.9 → 3.0.0`。

---

## 五、其他踩过的坑

### 5.1 MoviePilot 插件接口鉴权

- 宿主注册路由时**忽略 `get_api()` 里的 `auth` 字段，只认 `allow_anonymous`**
- 非匿名接口一律走 `verify_token`，本实例的 Web 令牌解码器未装配，**任何 Bearer JWT / 资源 Cookie 都 401**
- 唯一可用凭据是查询参数 `apikey` 或 `token`（= `settings.API_TOKEN`）
- 插件 API **直接返回业务对象本身**，没有 `{success, data}` 外层

### 5.2 前端容器 `overflow: hidden` 会裁掉下拉菜单

```
症状：移动端点击 v-select 无反应
原因：卡片容器 .block 的 overflow: hidden 把下拉菜单裁掉了
修法：overflow: visible + :menu-props="{ attach: 'body' }"
```

另外 `chips` 模式下列表被选项撑满时，用户点到的全是 chip 而非输入区，
需限制显示数量（本项目最多 2 个 chip，其余显示 `+N`）。

### 5.3 Vue 联邦前端不要引入 `vuetify/styles`

会把整套 Vuetify 全局样式打进产物并注入宿主，导致宿主前端崩溃（点击插件闪退回登录页）。

```js
// vite.config.js：shared 只留 vue + vuetify
// postcss 用 vuetify-filter 剔除 .v-*/.mdi-*
// main.js 只 createApp().mount()
```

### 5.4 修改后必须同步两处

- 源码：`/config/local-plugins/plugins.v3/subtitlegapfiller/`
- 运行：`/app/app/plugins/subtitlegapfiller/`

**只改一处会导致「代码看起来对了但行为没变」。**

### 5.5 备份前清理构建产物

`backup_version.py` 会比对源码，`dist/`、`node_modules/`、`__pycache__` 需排除，否则报「备份与源码存在差异」。

---

## 六、已实现的核心机制

### 扫描与下载并行

```
扫描线程：每检查完一个视频 → on_record 回调 → 是缺口就 enqueue()
下载线程：while not _fill_stop: dequeue() → fetcher.fill() → wait(间隔)
```

- `fill_interval_seconds`：任务间隔，默认 20 秒，可配置
- 扫到一个缺口就开始补，不必等全盘扫描结束
- 分卷共用一次搜索结果（`Fetcher._search_cache`）

### 分卷识别

`_PART_MARKER` 匹配 `CD1`/`Disc2`/`Disk3`。
「前篇/后篇」**不**算分卷（是两部独立影片）。

---

## 七、待办 / 已知限制

- [ ] 预演模式（`dry_run`）开启时不会真正下载，只搜索并选源
- [ ] `MoviePilot 站点字幕`来源会并发查 40+ PT 站，单任务约 15 秒，是主要耗时来源
- [ ] 每日配额（每源默认 20）用完后任务会失败，属预期行为
