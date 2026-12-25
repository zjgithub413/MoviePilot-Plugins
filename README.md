# MoviePilot-Plugins

个人自用插件集合，适配 MoviePilot **V3**（`system_version >= 3.0.0`）。

作者一行代码不会写，用 AI 搓的屎山代码，纯自用。能跑起来靠的是实测和反复踩坑，
不能保证在所有环境都正常工作。

## 插件列表

| 插件 ID | 名称 | 作用 |
| --- | --- | --- |
| `BDmvRemuxer` | 原盘封装 | 扫描媒体库中的蓝光原盘电影，逐部无损转封装为 MKV 并整理刮削，完成后删除原盘文件 |
| `MovieDuplicateLimiter` | 重复清理 | 同一部电影存在多个版本（BDMV 目录 / ISO 镜像 / 单文件视频）时，按优先级规则组保留最高优先级版本 |
| `SubtitleGapFiller` | 字幕补齐 | 按目录扫描媒体库，判定缺中文字幕的视频，从 MP 站点与第三方字幕源补齐 |

每个插件的详细说明见各自目录下的 README：

- [原盘封装](plugins.v3/bdmvremuxer/README.md)
- [重复清理](plugins.v3/movieduplicatelimiter/README.md)
- [字幕补齐](plugins.v3/subtitlegapfiller/README.md)

## 安装

在 MoviePilot 的「设置 → 插件 → 插件仓库」中添加本仓库地址：

```
https://github.com/zjgithub413/MoviePilot-Plugins
```

保存后刷新插件市场，即可看到以上三个插件。

## 通用依赖

三个插件都会调用宿主机里的外部工具，**没装依赖不会崩，但判定能力会降级**。

- `ffprobe`：MoviePilot 镜像自带
- `mkvmerge`（MKVToolNix）：**镜像不带**。蓝光原盘 m2ts 的音轨 / 字幕语言写在 PMT 里，
  `ffprobe` 读不出（语言字段为空），只有 `mkvmerge` 能解析。
  插件内置在线安装（x86_64 下载官方 AppImage 解包到 `/config/tools/mkvtoolnix`）与离线解包安装；
  ARM 设备需用发行版包管理器安装，容器重建后需重装。
- ISO 镜像挂载（原盘封装 / 重复清理）：需要容器具备 `CAP_SYS_ADMIN` 与 `/dev/loop*`。

字幕补齐另有 `opencc`、`chardet`、`webrtcvad`、`numpy` 等依赖，
详见[该插件说明](plugins.v3/subtitlegapfiller/README.md)。

## 目录结构

```
MoviePilot-Plugins/
├── LICENSE                  GPL-3.0
├── README.md
├── package.v3.json          插件清单
└── plugins.v3/
    ├── bdmvremuxer/
    ├── movieduplicatelimiter/
    └── subtitlegapfiller/
```

每个插件目录内包含后端 Python 源码、`dist/assets/` 前端产物、`package.v3.json` 元数据与 README。

## 致谢

「字幕补齐」在实现思路与交互上参考了以下项目，特此说明：

- [海拉鲁字幕大师](https://github.com/ifsherlock/MoviePilot-Plugins)（`SubtitleManualUpload`，GPL-3.0）
- [ChineseSubFinder](https://github.com/ChineseSubFinder/ChineseSubFinder)（MIT）

## 许可

[GNU General Public License v3.0](LICENSE)

## 免责声明

本项目仅供个人学习与自用。使用者需自行承担因使用本插件造成的任何后果，
包括但不限于媒体文件被删除、整理结果不符合预期、站点账号受限等。
作者不对任何数据丢失或损失承担责任。

使用前请务必备份重要数据。
