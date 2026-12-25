import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, g as getBootstrap, a as getOverview, s as startScan, b as stopTask, c as callPlugin, d as getMedia, e as getMediaDetail, f as fixTimeline, h as getQueue, i as getConfig, j as startFill, q as queueAction, k as queueTask, l as setApi, S as SettingsPane } from './SettingsPane-ToINMzi4.js';

/**
 * 错误边界：插件内部渲染出错时只在自己区域内提示，绝不冒泡到宿主前端。
 *
 * 宿主前端把插件组件当作普通组件挂载，插件抛出未捕获异常时整个 Vue 应用会卸载，
 * 表现为页面跳回登录界面。这一层负责兜住，并把崩溃现场写进 sessionStorage，
 * 这样即使页面被踢走，下次打开也能看到上次崩溃的原因。
 */
const {defineComponent,onErrorCaptured,onMounted: onMounted$4,ref: ref$4} = await importShared('vue');


const STORAGE_KEY = 'sgf.lastError';
const failure = ref$4(null);

/**
 * 提取可展示的错误文案。
 *
 * Safari（iPhone 上的 MoviePilot 客户端就是 iOS WebView 内核）抛出的错误不一定是 Error 实例，
 * 直接读 err.message 会得到 undefined，所以这里做兜底。
 *
 * @param {any} err 错误
 * @returns {string} 文案
 */
function describeError(err) {
  if (!err) return '未知错误'
  if (typeof err === 'string') return err
  return String(err.message || err.reason || err.name || err)
}

/**
 * 把崩溃现场存起来。
 *
 * @param {any} err 错误
 */
function remember(err) {
  try {
    window.sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        at: new Date().toISOString(),
        message: describeError(err),
        stack: String((err && err.stack) || '').split('\n').slice(0, 6).join('\n'),
      })
    );
  } catch (e) {
    // 存储不可用时忽略
  }
}

/**
 * 读取五分钟内的崩溃记录。
 *
 * @returns {{message: string, stack: string} | null} 记录
 */
function lastCrash() {
  const raw = window.sessionStorage.getItem(STORAGE_KEY);
  if (!raw) return null
  const saved = JSON.parse(raw);
  const at = new Date(saved && saved.at).getTime();
  if (!at || Date.now() - at > 5 * 60 * 1000) return null
  return { message: String((saved && saved.message) || '未知错误'), stack: String((saved && saved.stack) || '') }
}

function reset() {
  failure.value = null;
}

function reload() {
  window.location.reload();
}

/**
 * 崩溃现场的人话说明。
 *
 * 宿主报错往往是压缩后的片段（Can't find variable: h），只把原文丢给用户等于没说。
 *
 * @param {string} message 原始信息
 * @returns {string} 说明
 */
function hintOf(message) {
  const text = String(message || '');
  if (/Can't find variable|is not defined|before initialization/i.test(text)) {
    return '本次失败可能是页面里其它组件或插件刚崩过留下的记录，点「重试」重新加载本页即可。'
  }
  if (/Loading chunk|dynamically imported module|Failed to fetch|Importing a module script failed/i.test(text)) {
    return '前端资源没有取到，通常是版本刚更新、旧缓存还在。刷新页面即可加载新版本。'
  }
  return '如果每次打开都这样，请点「刷新页面」；仍不行就把这段记录发给助手排查。'
}

const _sfc_main$4 = defineComponent({
  name: 'PluginBoundary',
  setup() {
    onErrorCaptured((err) => {
      remember(err);
      failure.value = {
        message: describeError(err),
        stack: String((err && err.stack) || '').split('\n').slice(0, 4).join('\n'),
      };
      // 返回 false 阻止向上冒泡
      return false
    });

    onMounted$4(() => {
      try {
        const saved = lastCrash();
        if (saved) {
          failure.value = { message: '上次崩溃记录：' + saved.message, stack: saved.stack };
        }
        window.sessionStorage.removeItem(STORAGE_KEY);
      } catch (e) {
        // 忽略解析错误
      }
    });

    return { failure, reset, reload, hintOf }
  },
});

const {toDisplayString:_toDisplayString$4,createElementVNode:_createElementVNode$4,openBlock:_openBlock$4,createElementBlock:_createElementBlock$4,createCommentVNode:_createCommentVNode$4,createTextVNode:_createTextVNode$4,resolveComponent:_resolveComponent$4,withCtx:_withCtx$4,createVNode:_createVNode$4,renderSlot:_renderSlot} = await importShared('vue');


const _hoisted_1$4 = {
  key: 0,
  class: "sgf-fallback"
};
const _hoisted_2$4 = { class: "sgf-fallback__message" };
const _hoisted_3$4 = { class: "sgf-fallback__hint" };
const _hoisted_4$4 = {
  key: 0,
  class: "sgf-fallback__stack"
};
const _hoisted_5$4 = { class: "sgf-fallback__actions" };

function _sfc_render(_ctx, _cache, $props, $setup, $data, $options) {
  const _component_v_btn = _resolveComponent$4("v-btn");
  const _component_v_alert = _resolveComponent$4("v-alert");

  return (_ctx.failure)
    ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_1$4, [
        _createVNode$4(_component_v_alert, {
          type: "error",
          variant: "tonal"
        }, {
          default: _withCtx$4(() => [
            _cache[2] || (_cache[2] = _createTextVNode$4(" 字幕补齐页面渲染出错，已隔离，不影响其它页面。 ", -1)),
            _createElementVNode$4("div", _hoisted_2$4, _toDisplayString$4(_ctx.failure.message), 1),
            _createElementVNode$4("div", _hoisted_3$4, _toDisplayString$4(_ctx.hintOf(_ctx.failure.message)), 1),
            (_ctx.failure.stack)
              ? (_openBlock$4(), _createElementBlock$4("pre", _hoisted_4$4, _toDisplayString$4(_ctx.failure.stack), 1))
              : _createCommentVNode$4("", true),
            _createElementVNode$4("div", _hoisted_5$4, [
              _createVNode$4(_component_v_btn, {
                size: "small",
                variant: "tonal",
                onClick: _ctx.reset
              }, {
                default: _withCtx$4(() => [...(_cache[0] || (_cache[0] = [
                  _createTextVNode$4("重试", -1)
                ]))]),
                _: 1
              }, 8, ["onClick"]),
              _createVNode$4(_component_v_btn, {
                size: "small",
                variant: "text",
                onClick: _ctx.reload
              }, {
                default: _withCtx$4(() => [...(_cache[1] || (_cache[1] = [
                  _createTextVNode$4("刷新页面", -1)
                ]))]),
                _: 1
              }, 8, ["onClick"])
            ])
          ]),
          _: 1
        })
      ]))
    : _renderSlot(_ctx.$slots, "default", {}, undefined, true, 1)
}
const PluginBoundary = /*#__PURE__*/_export_sfc(_sfc_main$4, [['render',_sfc_render],['__scopeId',"data-v-daba6046"]]);

const {createElementVNode:_createElementVNode$3,createTextVNode:_createTextVNode$3,resolveComponent:_resolveComponent$3,withCtx:_withCtx$3,createVNode:_createVNode$3,toDisplayString:_toDisplayString$3,openBlock:_openBlock$3,createElementBlock:_createElementBlock$3,createCommentVNode:_createCommentVNode$3,createBlock:_createBlock$3,renderList:_renderList$3,Fragment:_Fragment$3,normalizeClass:_normalizeClass$3} = await importShared('vue');


const _hoisted_1$3 = { class: "pane" };
const _hoisted_2$3 = { class: "pane-head" };
const _hoisted_3$3 = { class: "pane-actions" };
const _hoisted_4$3 = {
  key: 0,
  class: "progress-row"
};
const _hoisted_5$3 = { class: "progress-head" };
const _hoisted_6$3 = { class: "progress-label" };
const _hoisted_7$3 = {
  key: 0,
  class: "progress-percent"
};
const _hoisted_8$3 = {
  key: 0,
  class: "progress-text"
};
const _hoisted_9$3 = {
  key: 1,
  class: "progress-row"
};
const _hoisted_10$3 = { class: "progress-head" };
const _hoisted_11$3 = { class: "progress-label" };
const _hoisted_12$3 = { class: "progress-text" };
const _hoisted_13$3 = { class: "progress-text" };
const _hoisted_14$3 = {
  key: 2,
  class: "progress-row"
};
const _hoisted_15$2 = { class: "progress-head" };
const _hoisted_16$2 = { class: "progress-label" };
const _hoisted_17$2 = { class: "progress-text" };
const _hoisted_18$2 = {
  key: 3,
  class: "idle"
};
const _hoisted_19$2 = { class: "stat-card wide" };
const _hoisted_20$2 = { class: "stat-value small" };
const _hoisted_21$2 = { class: "stat-hint" };
const _hoisted_22$2 = { class: "stat-grid" };
const _hoisted_23$2 = { class: "stat-card" };
const _hoisted_24$2 = { class: "stat-split" };
const _hoisted_25$2 = { class: "stat-num" };
const _hoisted_26$2 = { class: "stat-split" };
const _hoisted_27$2 = { class: "stat-num" };
const _hoisted_28$2 = { class: "stat-card" };
const _hoisted_29$2 = { class: "stat-split" };
const _hoisted_30$2 = { class: "stat-num warn" };
const _hoisted_31$2 = { class: "stat-split" };
const _hoisted_32$2 = { class: "stat-num warn" };
const _hoisted_33$2 = { class: "stat-card" };
const _hoisted_34$2 = { class: "stat-split" };
const _hoisted_35$2 = { class: "stat-num ok" };
const _hoisted_36$2 = { class: "stat-split" };
const _hoisted_37$2 = { class: "stat-num ok" };
const _hoisted_38$2 = { class: "two-col" };
const _hoisted_39$2 = {
  key: 0,
  class: "idle"
};
const _hoisted_40$2 = { class: "source-name" };
const _hoisted_41$2 = {
  key: 0,
  class: "tag off"
};
const _hoisted_42$2 = { class: "tag" };
const _hoisted_43$2 = {
  key: 0,
  class: "tag danger"
};
const _hoisted_44$2 = {
  key: 1,
  class: "tag warn"
};
const _hoisted_45$2 = {
  key: 0,
  class: "idle"
};
const _hoisted_46$2 = { class: "history-time" };
const _hoisted_47$2 = { class: "history-title" };
const _hoisted_48$2 = { class: "history-reason" };

const {computed: computed$3,onMounted: onMounted$3,onUnmounted: onUnmounted$2,ref: ref$3} = await importShared('vue');


const _sfc_main$3 = {
  __name: 'OverviewPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
},
  emits: ['refresh'],
  setup(__props, { emit: __emit }) {
const emit = __emit;

const loading = ref$3(true);
const error = ref$3('');
const message = ref$3('');
const overview = ref$3({});
const refreshing = ref$3(false);
let timer = null;

/**
 * 统一取错误文案：Safari 抛出的不一定是 Error 实例，err.message 可能是 undefined。
 *
 * @param {any} err 错误
 * @returns {string} 文案
 */
function errorText(err) {
  if (!err) return '未知错误'
  if (typeof err === 'string') return err
  return String(err.message || err.reason || err.name || err)
}

const progress = computed$3(() => overview.value.progress || {});
const running = computed$3(() => Boolean(progress.value.running));
// 正在遍历目录、还没拿到文件总数时为「收集文件」阶段，此时进度条走不确定态动画
const collecting = computed$3(() => running.value && !Number((progress.value || {}).total));
const percent = computed$3(() => {
  const p = progress.value || {};
  if (!p.total) return 0
  return Math.min(100, Math.round(((p.done || p.scanned || 0) / p.total) * 100))
});
// 进度条文案：收集阶段与扫描阶段分开表述，避免出现 0/0
const progressLabel = computed$3(() => {
  const p = progress.value || {};
  const action = p.kind === 'fill'
    ? '补齐中'
    : '全盘扫描中';
  if (!p.total) return `${action} · 正在收集文件…`
  const done = p.done || p.scanned || 0;
  return `${action} · 已处理 ${done} / ${p.total}`
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    overview.value = (await getOverview()) || {};
    emit('refresh');
  } catch (err) {
    error.value = '读取总览失败：' + errorText(err);
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}

async function doScan(mode = 'full') {
  message.value = '';
  try {
    const data = await startScan('', mode);
    message.value = (data && data.message) || '扫描已开始';
    startPolling();
  } catch (err) {
    message.value = '启动扫描失败：' + errorText(err);
  }
}

// 停止当前扫描或补齐：后端只是置停止标志，正在处理的文件会走完当前一步
const stopping = ref$3(false);
async function doStop() {
  message.value = '';
  stopping.value = true;
  try {
    const data = await stopTask();
    message.value = (data && data.message) || '已请求停止';
    // 停止后继续轮询一次，让界面状态跟上（后端把进度标记为已停止）
    window.setTimeout(load, 1200);
  } catch (err) {
    message.value = '停止失败：' + errorText(err);
  } finally {
    stopping.value = false;
  }
}


function startPolling() {
  if (timer) return
  timer = window.setInterval(async () => {
    await load();
    if (!running.value) {
      window.clearInterval(timer);
      timer = null;
    }
  }, 4000);
}

function fmtTime(value) {
  return value ? String(value).replace('T', ' ') : '—'
}


onMounted$3(async () => {
  await load();
  if (!overview.value.total) {
    // 首次打开且还没有扫描数据：让后端后台补扫一次，再轮询结果
    try {
      await getBootstrap();
      startPolling();
    } catch (err) {
      // 引导失败不影响已渲染的数据
    }
  } else if (running.value) {
    startPolling();
  }
});
onUnmounted$2(() => {
  if (timer) window.clearInterval(timer);
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$3("v-btn");
  const _component_v_card_title = _resolveComponent$3("v-card-title");
  const _component_v_progress_linear = _resolveComponent$3("v-progress-linear");
  const _component_v_card_text = _resolveComponent$3("v-card-text");
  const _component_v_card = _resolveComponent$3("v-card");
  const _component_v_alert = _resolveComponent$3("v-alert");

  return (_openBlock$3(), _createElementBlock$3("section", _hoisted_1$3, [
    _createElementVNode$3("div", _hoisted_2$3, [
      _cache[6] || (_cache[6] = _createElementVNode$3("div", null, [
        _createElementVNode$3("h2", null, "总览"),
        _createElementVNode$3("p", null, "扫描结果、补齐进度与来源用量")
      ], -1)),
      _createElementVNode$3("div", _hoisted_3$3, [
        _createVNode$3(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: refreshing.value,
          onClick: _cache[0] || (_cache[0] = $event => {refreshing.value = true; load();})
        }, {
          default: _withCtx$3(() => [...(_cache[3] || (_cache[3] = [
            _createTextVNode$3("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$3(_component_v_btn, {
          color: "primary",
          variant: "tonal",
          "prepend-icon": "mdi-magnify-scan",
          disabled: running.value,
          onClick: _cache[1] || (_cache[1] = $event => (doScan('full')))
        }, {
          default: _withCtx$3(() => [...(_cache[4] || (_cache[4] = [
            _createTextVNode$3("全盘扫描", -1)
          ]))]),
          _: 1
        }, 8, ["disabled"]),
        _createVNode$3(_component_v_btn, {
          color: "error",
          variant: "tonal",
          "prepend-icon": "mdi-stop-circle-outline",
          disabled: !running.value,
          loading: stopping.value,
          onClick: _cache[2] || (_cache[2] = $event => (doStop()))
        }, {
          default: _withCtx$3(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode$3("停止扫描", -1)
          ]))]),
          _: 1
        }, 8, ["disabled", "loading"])
      ])
    ]),
    _createVNode$3(_component_v_card, {
      variant: "flat",
      class: "block"
    }, {
      default: _withCtx$3(() => [
        _createVNode$3(_component_v_card_title, { class: "block-title" }, {
          default: _withCtx$3(() => [...(_cache[7] || (_cache[7] = [
            _createTextVNode$3("当前任务", -1)
          ]))]),
          _: 1
        }),
        _createVNode$3(_component_v_card_text, null, {
          default: _withCtx$3(() => [
            (running.value)
              ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_4$3, [
                  _createElementVNode$3("div", _hoisted_5$3, [
                    _createElementVNode$3("span", _hoisted_6$3, _toDisplayString$3(progressLabel.value), 1),
                    (!collecting.value)
                      ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_7$3, _toDisplayString$3(percent.value) + "%", 1))
                      : _createCommentVNode$3("", true)
                  ]),
                  _createVNode$3(_component_v_progress_linear, {
                    "model-value": collecting.value ? 0 : percent.value,
                    indeterminate: collecting.value,
                    height: "10",
                    rounded: "",
                    color: "primary",
                    "bg-color": "surface-variant"
                  }, null, 8, ["model-value", "indeterminate"]),
                  (!collecting.value && progress.value.current)
                    ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_8$3, _toDisplayString$3(progress.value.current), 1))
                    : _createCommentVNode$3("", true)
                ]))
              : (progress.value.error)
                ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_9$3, [
                    _createElementVNode$3("div", _hoisted_10$3, [
                      _createElementVNode$3("span", _hoisted_11$3, " 上次" + _toDisplayString$3(progress.value.kind === 'fill' ? '补齐' : '扫描') + "失败 ", 1),
                      _cache[8] || (_cache[8] = _createElementVNode$3("span", {
                        class: "progress-percent",
                        style: {"color":"rgb(var(--v-theme-error))"}
                      }, "中断", -1))
                    ]),
                    _createVNode$3(_component_v_progress_linear, {
                      "model-value": 0,
                      height: "10",
                      rounded: "",
                      color: "error"
                    }),
                    _createElementVNode$3("div", _hoisted_12$3, _toDisplayString$3(progress.value.error), 1),
                    _createElementVNode$3("div", _hoisted_13$3, " 共处理 " + _toDisplayString$3(progress.value.total || progress.value.scanned || 0) + " 个 · 结束于 " + _toDisplayString$3(fmtTime(progress.value.finished_at)), 1)
                  ]))
                : (progress.value.finished_at)
                  ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_14$3, [
                      _createElementVNode$3("div", _hoisted_15$2, [
                        _createElementVNode$3("span", _hoisted_16$2, " 上次" + _toDisplayString$3(progress.value.kind === 'fill' ? '补齐' : '全盘扫描') + "已完成 ", 1),
                        _cache[9] || (_cache[9] = _createElementVNode$3("span", { class: "progress-percent" }, "100%", -1))
                      ]),
                      _createVNode$3(_component_v_progress_linear, {
                        "model-value": 100,
                        height: "10",
                        rounded: "",
                        color: "success"
                      }),
                      _createElementVNode$3("div", _hoisted_17$2, " 共处理 " + _toDisplayString$3(progress.value.total || progress.value.scanned || 0) + " 个 · 结束于 " + _toDisplayString$3(fmtTime(progress.value.finished_at)), 1)
                    ]))
                  : (_openBlock$3(), _createElementBlock$3("div", _hoisted_18$2, "空闲中。启用后按设定周期自动扫描；补齐受下载周期与每日自动上限约束。"))
          ]),
          _: 1
        })
      ]),
      _: 1
    }),
    (error.value)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact",
          class: "mb-3"
        }, {
          default: _withCtx$3(() => [
            _createTextVNode$3(_toDisplayString$3(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    (message.value)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 1,
          type: "info",
          variant: "tonal",
          density: "compact",
          class: "mb-3"
        }, {
          default: _withCtx$3(() => [
            _createTextVNode$3(_toDisplayString$3(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    (overview.value.enabled === false)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 2,
          type: "warning",
          variant: "tonal",
          density: "compact",
          class: "mb-3"
        }, {
          default: _withCtx$3(() => [...(_cache[10] || (_cache[10] = [
            _createTextVNode$3(" 插件未启用：请在「设置」里打开“启用插件”后保存。 ", -1)
          ]))]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    _createElementVNode$3("div", _hoisted_19$2, [
      _cache[11] || (_cache[11] = _createElementVNode$3("div", { class: "stat-label" }, "最近扫描", -1)),
      _createElementVNode$3("div", _hoisted_20$2, _toDisplayString$3(fmtTime((overview.value.meta || {}).last_scan_at)), 1),
      _createElementVNode$3("div", _hoisted_21$2, "最近补齐：" + _toDisplayString$3(fmtTime((overview.value.meta || {}).last_fill_at)), 1)
    ]),
    _createElementVNode$3("div", _hoisted_22$2, [
      _createElementVNode$3("div", _hoisted_23$2, [
        _createElementVNode$3("div", _hoisted_24$2, [
          _cache[12] || (_cache[12] = _createTextVNode$3("已扫描电影 ", -1)),
          _createElementVNode$3("span", _hoisted_25$2, _toDisplayString$3(overview.value.total_movies || 0), 1),
          _cache[13] || (_cache[13] = _createTextVNode$3(" 部", -1))
        ]),
        _createElementVNode$3("div", _hoisted_26$2, [
          _cache[14] || (_cache[14] = _createTextVNode$3("已扫描剧集 ", -1)),
          _createElementVNode$3("span", _hoisted_27$2, _toDisplayString$3(overview.value.total_episodes || 0), 1),
          _cache[15] || (_cache[15] = _createTextVNode$3(" 集", -1))
        ])
      ]),
      _createElementVNode$3("div", _hoisted_28$2, [
        _createElementVNode$3("div", _hoisted_29$2, [
          _cache[16] || (_cache[16] = _createTextVNode$3("缺中文字幕电影 ", -1)),
          _createElementVNode$3("span", _hoisted_30$2, _toDisplayString$3(overview.value.gap_movies || 0), 1),
          _cache[17] || (_cache[17] = _createTextVNode$3(" 部", -1))
        ]),
        _createElementVNode$3("div", _hoisted_31$2, [
          _cache[18] || (_cache[18] = _createTextVNode$3("缺中文字幕剧集 ", -1)),
          _createElementVNode$3("span", _hoisted_32$2, _toDisplayString$3(overview.value.gap_episodes || 0), 1),
          _cache[19] || (_cache[19] = _createTextVNode$3(" 集", -1))
        ])
      ]),
      _createElementVNode$3("div", _hoisted_33$2, [
        _createElementVNode$3("div", _hoisted_34$2, [
          _cache[20] || (_cache[20] = _createTextVNode$3("已满足电影 ", -1)),
          _createElementVNode$3("span", _hoisted_35$2, _toDisplayString$3(overview.value.ok_movies || 0), 1),
          _cache[21] || (_cache[21] = _createTextVNode$3(" 部", -1))
        ]),
        _createElementVNode$3("div", _hoisted_36$2, [
          _cache[22] || (_cache[22] = _createTextVNode$3("已满足剧集 ", -1)),
          _createElementVNode$3("span", _hoisted_37$2, _toDisplayString$3(overview.value.ok_episodes || 0), 1),
          _cache[23] || (_cache[23] = _createTextVNode$3(" 集", -1))
        ])
      ])
    ]),
    _createElementVNode$3("div", _hoisted_38$2, [
      _createVNode$3(_component_v_card, {
        variant: "flat",
        class: "block"
      }, {
        default: _withCtx$3(() => [
          _createVNode$3(_component_v_card_title, { class: "block-title" }, {
            default: _withCtx$3(() => [...(_cache[24] || (_cache[24] = [
              _createTextVNode$3("字幕来源用量（今日）", -1)
            ]))]),
            _: 1
          }),
          _createVNode$3(_component_v_card_text, null, {
            default: _withCtx$3(() => [
              (!(overview.value.providers || []).length)
                ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_39$2, "尚未配置"))
                : _createCommentVNode$3("", true),
              (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(overview.value.providers || [], (row) => {
                return (_openBlock$3(), _createElementBlock$3("div", {
                  key: row.id,
                  class: "source-row"
                }, [
                  _createElementVNode$3("span", _hoisted_40$2, _toDisplayString$3(row.id), 1),
                  (!row.enabled)
                    ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_41$2, "未启用"))
                    : (_openBlock$3(), _createElementBlock$3(_Fragment$3, { key: 1 }, [
                        _createElementVNode$3("span", _hoisted_42$2, _toDisplayString$3(row.used) + _toDisplayString$3(row.daily_limit >= 0 ? ' / ' + row.daily_limit : ' / 不限'), 1),
                        (row.over_limit)
                          ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_43$2, "已到上限"))
                          : _createCommentVNode$3("", true),
                        (row.failures)
                          ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_44$2, "失败 " + _toDisplayString$3(row.failures), 1))
                          : _createCommentVNode$3("", true)
                      ], 64))
                ]))
              }), 128))
            ]),
            _: 1
          })
        ]),
        _: 1
      })
    ]),
    _createVNode$3(_component_v_card, {
      variant: "flat",
      class: "block"
    }, {
      default: _withCtx$3(() => [
        _createVNode$3(_component_v_card_title, { class: "block-title" }, {
          default: _withCtx$3(() => [...(_cache[25] || (_cache[25] = [
            _createTextVNode$3("最近记录", -1)
          ]))]),
          _: 1
        }),
        _createVNode$3(_component_v_card_text, null, {
          default: _withCtx$3(() => [
            (!(overview.value.history || []).length)
              ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_45$2, "暂无记录"))
              : _createCommentVNode$3("", true),
            (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(overview.value.history || [], (item, index) => {
              return (_openBlock$3(), _createElementBlock$3("div", {
                key: index,
                class: "history-row"
              }, [
                _createElementVNode$3("span", _hoisted_46$2, _toDisplayString$3(fmtTime(item.at)), 1),
                _createElementVNode$3("span", _hoisted_47$2, _toDisplayString$3(item.title || item.video), 1),
                _createElementVNode$3("span", {
                  class: _normalizeClass$3(["tag", { ok: item.written, warn: !item.written }])
                }, _toDisplayString$3(item.status), 3),
                _createElementVNode$3("span", _hoisted_48$2, _toDisplayString$3(item.provider) + " " + _toDisplayString$3(item.reason), 1)
              ]))
            }), 128))
          ]),
          _: 1
        })
      ]),
      _: 1
    })
  ]))
}
}

};
const OverviewPane = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-e7339edb"]]);

const {createElementVNode:_createElementVNode$2,toDisplayString:_toDisplayString$2,createTextVNode:_createTextVNode$2,resolveComponent:_resolveComponent$2,withCtx:_withCtx$2,createVNode:_createVNode$2,openBlock:_openBlock$2,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,normalizeClass:_normalizeClass$2,withKeys:_withKeys,renderList:_renderList$2,Fragment:_Fragment$2,createElementBlock:_createElementBlock$2,withModifiers:_withModifiers} = await importShared('vue');


const _hoisted_1$2 = { class: "pane" };
const _hoisted_2$2 = { class: "pane-head" };
const _hoisted_3$2 = { class: "pane-actions" };
const _hoisted_4$2 = { class: "pane-actions__row" };
const _hoisted_5$2 = { class: "pane-actions__row" };
const _hoisted_6$2 = { class: "media-toolbar" };
const _hoisted_7$2 = { class: "segmented" };
const _hoisted_8$2 = { class: "seg-count" };
const _hoisted_9$2 = { class: "seg-count" };
const _hoisted_10$2 = { class: "pager" };
const _hoisted_11$2 = { class: "page-text" };
const _hoisted_12$2 = {
  key: 2,
  class: "skeleton-grid"
};
const _hoisted_13$2 = {
  key: 3,
  class: "empty-state"
};
const _hoisted_14$2 = {
  key: 4,
  class: "poster-grid"
};
const _hoisted_15$1 = ["onClick"];
const _hoisted_16$1 = ["src", "alt"];
const _hoisted_17$1 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_18$1 = ["title", "onClick"];
const _hoisted_19$1 = ["onClick"];
const _hoisted_20$1 = ["title", "onClick"];
const _hoisted_21$1 = ["onClick"];
const _hoisted_22$1 = { class: "poster-meta" };
const _hoisted_23$1 = ["title"];
const _hoisted_24$1 = { class: "poster-sub" };
const _hoisted_25$1 = { key: 0 };
const _hoisted_26$1 = { key: 1 };
const _hoisted_27$1 = { key: 2 };
const _hoisted_28$1 = { class: "poster-actions" };
const _hoisted_29$1 = { class: "cat-tag" };
const _hoisted_30$1 = {
  key: 0,
  class: "season-picker mb-2"
};
const _hoisted_31$1 = {
  key: 1,
  class: "search-start-row mb-2"
};
const _hoisted_32$1 = {
  key: 2,
  class: "empty"
};
const _hoisted_33$1 = {
  key: 3,
  class: "empty"
};
const _hoisted_34$1 = {
  key: 2,
  class: "search-providers mb-2"
};
const _hoisted_35$1 = {
  key: 3,
  class: "cell-hint mb-1"
};
const _hoisted_36$1 = {
  key: 4,
  class: "empty"
};
const _hoisted_37$1 = {
  key: 5,
  class: "search-table-wrap"
};
const _hoisted_38$1 = { class: "search-table" };
const _hoisted_39$1 = { class: "st-idx text-caption" };
const _hoisted_40$1 = { class: "st-title" };
const _hoisted_41$1 = ["title"];
const _hoisted_42$1 = ["title"];
const _hoisted_43$1 = {
  class: "st-provider text-caption",
  "data-label": "来源"
};
const _hoisted_44$1 = {
  class: "st-lang text-caption",
  "data-label": "语言"
};
const _hoisted_45$1 = {
  class: "st-format text-caption",
  "data-label": "格式"
};
const _hoisted_46$1 = { class: "st-ep" };
const _hoisted_47$1 = {
  key: 2,
  class: "text-caption text-medium-emphasis"
};
const _hoisted_48$1 = { class: "st-action" };
const _hoisted_49$1 = { class: "cell-hint" };
const _hoisted_50$1 = {
  key: 0,
  class: "loading"
};
const _hoisted_51$1 = { class: "tab-count" };
const _hoisted_52$1 = {
  key: 2,
  class: "detail-table"
};
const _hoisted_53$1 = { class: "cell-title" };
const _hoisted_54$1 = { class: "cell-sub" };
const _hoisted_55 = {
  key: 0,
  class: "tag"
};
const _hoisted_56 = {
  key: 1,
  class: "tag"
};
const _hoisted_57 = {
  key: 2,
  class: "tag"
};
const _hoisted_58 = {
  key: 3,
  class: "tag"
};
const _hoisted_59 = {
  key: 0,
  class: "cell-sub"
};

const {computed: computed$2,onMounted: onMounted$2,ref: ref$2,watch} = await importShared('vue');


const _sfc_main$2 = {
  __name: 'MediaPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
},
  setup(__props) {

const kind = ref$2('movie');
const category = ref$2('');
const keyword = ref$2('');
const onlyGaps = ref$2(false);
const page = ref$2(1);
const size = ref$2(48);
const loading = ref$2(true);
const error = ref$2('');
const message = ref$2('');
const items = ref$2([]);
const total = ref$2(0);
const counts = ref$2({ movie: 0, tv: 0 });
const categories = ref$2([]);
const selected = ref$2([]);
const detailKey = ref$2('');
const detail = ref$2({ items: [] });
const detailLoading = ref$2(false);
const fixing = ref$2('');
// 剧集详情按季切换：'all' 表示全部，数字表示指定季
const detailSeason = ref$2('all');
// AI 翻译开关：未开启时 AI 按钮不可用
const aiEnabled = ref$2(false);
const aiQueueing = ref$2('');
const dlBusy = ref$2('');
// 手动检索：弹窗状态、结果与下载进度
const searchBusy = ref$2('');
const searchDialog = ref$2(false);
const searchLoading = ref$2(false);
const searchError = ref$2('');
const searchTitle = ref$2('');
const searchItems = ref$2([]);
const searchProviders = ref$2([]);
const searchSession = ref$2('');
const searchPath = ref$2('');
const searchDownloading = ref$2(-1);
// 剧集：手动检索可指定季/集，默认填当前文件自身的季集
const searchSeason = ref$2(0);
const searchEpisode = ref$2(0);
const searchIsTv = ref$2(false);
// 打开弹窗时不自动检索：先让用户选季集，点「开始搜索」才真正去搜
const searchStarted = ref$2(false);
// 检索已等待秒数（轮询期间显示，避免用户以为卡死）
const searchElapsed = ref$2(0);
// 本剧在库里实际存在的季集，用于下拉框
const seasonOptions = ref$2([]);
const episodeOptions = ref$2([]);
const searchItem = ref$2(null);
// 需要用户确认「季集不一致仍要下载」的候选
const conflictDialog = ref$2(false);
const conflictRow = ref$2(null);
const conflictMessage = ref$2('');
// 检索是否只拿到部分来源的结果（后端兜底超时）
const searchPartial = ref$2(false);
// 已被过滤掉的无关候选数（站点模糊搜索常带回别的片子）
const searchDropped = ref$2(0);

/**
 * 打开手动检索弹窗：只准备季集选项，不自动检索。
 *
 * 用户先选好季/集，再点「开始搜索」，避免一点就跑去搜错的那一集。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function openManualSearch(item) {
  if (!item || searchBusy.value) return
  searchDialog.value = true;
  searchTitle.value = item.title || '';
  searchItem.value = item;
  searchItems.value = [];
  searchProviders.value = [];
  searchError.value = '';
  searchSession.value = '';
  searchPartial.value = false;
  searchDropped.value = 0;
  searchStarted.value = false;
  searchLoading.value = false;
  seasonOptions.value = [];
  episodeOptions.value = [];
  searchPath.value = (item.paths || [])[0] || '';
  // 剧集从文件名里取季集作为默认值（如 S02E03）
  const stem = String(searchPath.value).split('/').pop() || '';
  const matched = stem.match(/[Ss](\d{1,2})[Ee](\d{1,3})/);
  searchIsTv.value = Boolean(matched);
  searchSeason.value = matched ? Number(matched[1]) : 0;
  searchEpisode.value = matched ? Number(matched[2]) : 0;
  await loadSeasonOptions(item.key);
}

/**
 * 读取本剧在库里实际拥有的季与集，生成下拉选项。
 *
 * @param {string} key 作品目录
 */
async function loadSeasonOptions(key) {
  try {
    const data = await callPlugin('media_seasons?key=' + encodeURIComponent(key));
    seasonOptions.value = (data && data.seasons) || [];
    searchIsTv.value = Boolean(data && data.is_tv);
    // 默认值必须落在真实存在的季里，否则下拉框会显示空白
    if (searchIsTv.value && seasonOptions.value.length) {
      const exists = seasonOptions.value.some((s) => Number(s.season) === Number(searchSeason.value));
      if (!exists) searchSeason.value = Number(seasonOptions.value[0].season);
    }
    syncEpisodeOptions();
  } catch (err) {
    seasonOptions.value = [];
  }
}

/**
 * 用户切换季：更新集选项并同步检索路径。
 *
 * @param {number} value 季号，-1 表示全部季
 */
function onSeasonChange(value) {
  searchSeason.value = Number(value);
  if (searchSeason.value === -1) {
    // 全部季：集下拉只保留「全部集」，路径取第一季第一个文件作为检索样本
    episodeOptions.value = [{ title: '全部集', value: 0 }];
    searchEpisode.value = 0;
    const first = seasonOptions.value[0];
    const firstEp = first && (first.episodes || [])[0];
    if (firstEp && firstEp.path) searchPath.value = firstEp.path;
    return
  }
  syncEpisodeOptions();
}

/**
 * 用户切换集：同步检索路径。
 *
 * @param {number} value 集号，0 表示全部集
 */
function onEpisodeChange(value) {
  searchEpisode.value = Number(value);
  applySeasonPath();
}

/**
 * 季变化时刷新集下拉选项，并把路径同步成该集对应的文件。
 */
function syncEpisodeOptions() {
  const all = [{ title: '全部集', value: 0 }];
  const season = seasonOptions.value.find((x) => Number(x.season) === Number(searchSeason.value));
  const episodes = season ? season.episodes || [] : [];
  for (const ep of episodes) {
    all.push({ title: `第 ${ep.episode} 集`, value: Number(ep.episode) });
  }
  episodeOptions.value = all;
  if (!episodes.some((ep) => Number(ep.episode) === Number(searchEpisode.value))) {
    searchEpisode.value = 0;
  }
  applySeasonPath();
}

/**
 * 按当前季/集把检索目标路径指向对应文件。
 */
function applySeasonPath() {
  const season = seasonOptions.value.find((x) => Number(x.season) === Number(searchSeason.value));
  if (!season) return
  const episodes = season.episodes || [];
  if (searchEpisode.value) {
    const hit = episodes.find((ep) => Number(ep.episode) === Number(searchEpisode.value));
    if (hit && hit.path) searchPath.value = hit.path;
  } else if (episodes.length && episodes[0].path) {
    // 选「全部集」时用该季第一个文件作为检索样本（搜索词仍带季号）
    searchPath.value = episodes[0].path;
  }
}

/**
 * 按用户选定的季/集开始检索。
 */
async function researchWithSeason() {
  if (searchLoading.value) return
  if (!searchPath.value) {
    searchError.value = searchIsTv.value ? '请先选择要检索的季/集' : '没有找到可检索的文件';
    return
  }
  // 只有剧集需要按季集校正路径；电影固定用自己那一个文件
  if (searchIsTv.value) {
    applySeasonPath();
  }
  if (!searchPath.value) {
    searchError.value = '该季下没有找到可用文件，请换个季再试';
    return
  }
  searchLoading.value = true;
  searchError.value = '';
  searchStarted.value = true;
  searchElapsed.value = 0;
  try {
    // 检索要走几十秒，同步等待会被反代判成 504：先提交任务，再轮询结果
    const submitted = await callPlugin(
      'manual_search?path=' + encodeURIComponent(searchPath.value) +
      (searchIsTv.value
        ? '&season=' + encodeURIComponent(searchSeason.value > 0 ? searchSeason.value : 0) +
          '&episode=' + encodeURIComponent(searchEpisode.value || 0)
        : '')
    );
    if (!submitted || submitted.ok === false || !submitted.task) {
      searchError.value = (submitted && submitted.reason) || '检索任务提交失败';
      searchItems.value = [];
      searchLoading.value = false;
      return
    }
    const data = await pollManualSearch(submitted.task);
    if (data && data.ok === false) {
      searchError.value = data.reason || '检索失败';
      searchItems.value = [];
    } else if (data) {
      searchItems.value = data.items || [];
      searchProviders.value = data.providers || [];
      searchSession.value = data.session || '';
      searchPartial.value = Boolean(data.partial);
      searchDropped.value = Number(data.unrelated_dropped || 0);
    }
  } catch (err) {
    searchError.value = '检索失败：' + (err && err.message ? err.message : err);
  } finally {
    searchLoading.value = false;
  }
}

/**
 * 轮询手动检索任务，直到完成或超过上限（约 3 分钟）。
 *
 * @param {string} task 任务号
 * @returns {Promise<object>} 检索结果
 */
async function pollManualSearch(task) {
  const deadline = Date.now() + 180000;
  let waited = 0;
  while (Date.now() < deadline) {
    await new Promise((resolve) => window.setTimeout(resolve, 2000));
    waited += 2;
    const data = await callPlugin('manual_search_status?task=' + encodeURIComponent(task));
    if (!data) continue
    if (data.state === 'running') {
      // 把已等待秒数显示出来，避免用户以为卡住
      searchElapsed.value = waited;
      continue
    }
    return data
  }
  return { ok: false, reason: '检索超时（超过 3 分钟），请稍后重试' }
}

/**
 * 下载用户选中的那条候选字幕。
 *
 * @param {object} row 检索结果行
 */
async function downloadManual(row) {
  if (searchDownloading.value >= 0) return
  searchDownloading.value = row.index;
  searchError.value = '';
  try {
    const data = await callPlugin('manual_download', 'POST', {
      session: searchSession.value,
      index: row.index,
      path: searchPath.value,
      season: searchIsTv.value ? searchSeason.value : 0,
      episode: searchIsTv.value ? searchEpisode.value : 0,
    });
    if (data && data.success === false) {
      // 季集不一致：后端会拒绝，转为二次确认
      if (row.episode_conflict || /别的季|不一致/.test(String(data.message || ''))) {
        conflictRow.value = row;
        conflictMessage.value = data.message || '该候选与目标的季/集不一致';
        conflictDialog.value = true;
      } else {
        searchError.value = data.message || '下载失败';
      }
    } else {
      message.value = (data && data.message) || '已写入字幕';
      searchDialog.value = false;
      await load();
    }
  } catch (err) {
    searchError.value = '下载失败：' + (err && err.message ? err.message : err);
  } finally {
    searchDownloading.value = -1;
  }
}

/**
 * 用户确认「季集不一致仍要下载」后强制下载。
 */
async function forceDownloadManual() {
  const row = conflictRow.value;
  conflictDialog.value = false;
  if (!row) return
  searchDownloading.value = row.index;
  try {
    const data = await callPlugin('manual_download', 'POST', {
      session: searchSession.value,
      index: row.index,
      path: searchPath.value,
      season: searchIsTv.value ? searchSeason.value : 0,
      episode: searchIsTv.value ? searchEpisode.value : 0,
      force: true,
    });
    if (data && data.success === false) {
      searchError.value = data.message || '下载失败';
    } else {
      message.value = (data && data.message) || '已写入字幕';
      searchDialog.value = false;
      await load();
    }
  } catch (err) {
    searchError.value = '下载失败：' + (err && err.message ? err.message : err);
  } finally {
    searchDownloading.value = -1;
  }
}

/**
 * 读取 AI 翻译开关，决定 AI 按钮是否可用。
 */
async function loadAiFlag() {
  try {
    const data = await callPlugin('ai_status');
    aiEnabled.value = Boolean(data && data.enabled);
  } catch (err) {
    aiEnabled.value = false;
  }
}

/**
 * 把某部影片加入下载队列并置顶（点左下 DL 触发）。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function prioritizeDownload(item) {
  if (!item || dlBusy.value) return
  dlBusy.value = item.key;
  message.value = '';
  error.value = '';
  try {
    const data = await callPlugin('download_priority', 'POST', { key: item.key });
    message.value = (data && data.message) || '已加入下载队列并置顶';
    await load();
  } catch (err) {
    error.value = '加入下载队列失败：' + (err && err.message ? err.message : err);
  } finally {
    dlBusy.value = '';
  }
}

/**
 * 把某部影片加入 AI 翻译优先队列（点右下 AI 触发）。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function prioritizeAi(item) {
  if (!item || aiQueueing.value) return
  aiQueueing.value = item.key;
  message.value = '';
  error.value = '';
  try {
    const data = await callPlugin('ai_priority', 'POST', { key: item.key });
    message.value = (data && data.message) || '已加入 AI 翻译优先队列';
    await load();
  } catch (err) {
    error.value = '加入优先队列失败：' + (err && err.message ? err.message : err);
  } finally {
    aiQueueing.value = '';
  }
}

// 详情里的季次列表（升序；电影无季次时为空）
const detailSeasons = computed$2(() => {
  const set = new Set();
  const rows = (detail.value && detail.value.items) || [];
  // 电影与剧集的 season 都是 0（电影固定 0、Specials 也是 0），
  // 所以先按记录里的 kind 判断：只有剧集才生成季标签，电影保持平铺
  const isTv = rows.some(row => row.kind === 'tv');
  if (!isTv) return []
  for (const row of rows) {
    const season = Number(row.season || 0);
    if (Number.isFinite(season) && season >= 0) set.add(season);
  }
  return Array.from(set).sort((a, b) => a - b)
});

// 按当前选定季过滤后的明细行
const detailRows = computed$2(() => {
  const rows = (detail.value && detail.value.items) || [];
  if (detailSeason.value === 'all') return rows
  return rows.filter(row => Number(row.season || 0) === Number(detailSeason.value))
});

// 每季的集数，用于标签后缀展示
function seasonCount(season) {
  const rows = (detail.value && detail.value.items) || [];
  return rows.filter(row => Number(row.season || 0) === Number(season)).length
}

// 是否显示分季标签：剧集（有季次）即使只有一季也显示「第 1 季 / 全部」；
// 电影没有季次，直接平铺文件列表
const showSeasonTabs = computed$2(() => detailSeasons.value.length > 0);

/**
 * 详情里「字幕来源」标签的文案。
 *
 * 「文件名」「内容检测」只是判定方式（外挂字幕靠文件名或读内容认出来的），
 * 不是用户关心的来源，直接隐藏；外挂数量另有「外挂 N」标签负责说明。
 *
 * @param {object} row 文件记录
 * @returns {string} 标签文案，空串表示不显示
 */
function sourceLabel(row) {
  const source = String((row && row.chinese_source) || '');
  if (!source) return ''
  if (source === '文件名' || source === '内容检测') return ''
  return source
}

// 「更新所选 / 更新本库」的进行状态
const rechecking = ref$2(false);

/**
 * 重查字幕：选中了影片就查所选，否则查当前媒体库范围内的作品。
 *
 * 会重新判定外挂、内封与硬字幕（硬字幕按设置里的「只扫描新入库」策略：
 * 已有结论且文件未变时复用，不会每次重抽帧）。
 *
 * @returns {Promise<void>}
 */
async function recheck() {
  if (rechecking.value) return
  const targets = selectedCount.value ? selectedItems.value : (items.value || []);
  if (!targets.length) {
    message.value = '当前范围内没有可重查的影片';
    return
  }
  const folders = targets.map((item) => item.key).filter(Boolean);
  if (!folders.length) {
    message.value = '这些影片没有可用的目录路径，无法重查';
    return
  }
  rechecking.value = true;
  error.value = '';
  message.value = '';
  try {
    const data = await callPlugin('recheck', 'POST', { folders });
    const checked = (data && data.checked) || 0;
    const missing = (data && data.missing) || 0;
    message.value = data && data.message
      ? data.message
      : `已重查 ${checked} 个文件${missing ? `，仍有 ${missing} 个缺中字` : '，全部有中文字幕'}`;
    await load();
  } catch (err) {
    error.value = '重查字幕失败：' + (err && err.message ? err.message : err);
  } finally {
    rechecking.value = false;
  }
}

const pageCount = computed$2(() => Math.max(1, Math.ceil(total.value / size.value)));
// 连续切换分类/翻页时只认最后一次请求的返回
let loadToken = 0;
const selectedCount = computed$2(() => selected.value.length);
// 已勾选的作品（用于批量操作用判断各自按钮是否可用）
const selectedItems = computed$2(() => (items.value || []).filter((item) => selected.value.includes(item.key)));

async function load() {
  const token = ++loadToken;
  loading.value = true;
  error.value = '';
  try {
    const data = await getMedia({
      kind: kind.value,
      category: category.value || '',
      keyword: keyword.value || '',
      only_gaps: String(onlyGaps.value),
      page: String(page.value),
      size: String(size.value),
    });
    if (token !== loadToken) return
    items.value = (data && data.items) || [];
    total.value = (data && data.total) || 0;
    counts.value = (data && data.counts) || { movie: 0, tv: 0 };
    categories.value = (data && data.categories) || [];
    const valid = new Set(items.value.map((item) => item.key));
    selected.value = selected.value.filter((key) => valid.has(key));
  } catch (err) {
    if (token !== loadToken) return
    error.value = '读取媒体库失败：' + (err && err.message ? err.message : err);
  } finally {
    if (token === loadToken) loading.value = false;
  }
}

function switchKind(value) {
  if (kind.value === value) return
  kind.value = value;
  category.value = '';
  page.value = 1;
  detailKey.value = '';
  load();
}

function search() {
  page.value = 1;
  load();
}

function changePage(next) {
  page.value = next;
  load();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function toggle(item) {
  const index = selected.value.indexOf(item.key);
  if (index >= 0) selected.value.splice(index, 1);
  else selected.value.push(item.key);
}

function isSelected(item) {
  return selected.value.includes(item.key)
}

async function openDetail(item) {
  detailKey.value = item.key;
  detailLoading.value = true;
  detail.value = { items: [] };
  // 打开新作品时重置季次筛选，避免沿用上一部剧的季号
  detailSeason.value = 'all';
  try {
    const data = await getMediaDetail(item.key);
    detail.value = data || { items: [] };
  } catch (err) {
    message.value = '读取明细失败：' + (err && err.message ? err.message : err);
  } finally {
    detailLoading.value = false;
  }
}

/**
 * 判断该文件是否存在可调轴的外挂字幕。
 *
 * 调轴只处理同目录的外挂字幕文件；只有内封字幕（或完全没有外挂字幕）时
 * 没有可改写的目标，按钮置灰并给出说明。
 *
 * @param {object} row 明细行
 * @returns {boolean} 存在外挂字幕时返回 true
 */
function hasExternalSubs(row) {
  return Boolean(row && Number(row.ext_subs) > 0)
}

/**
 * 对单个视频的外挂字幕做时间轴校正。
 *
 * @param {string} path 视频路径
 */
async function fixTimeline$1(path) {
  fixing.value = path;
  try {
    const data = await fixTimeline({ paths: [path] });
    const items = (data && data.items) || [];
    if (!items.length) {
      message.value = '没有可调整的字幕';
    } else {
      const first = items[0];
      const detail = first.alignment || {};
      message.value = `${first.status}：${first.reason || ''}` +
        (detail.offset_seconds !== undefined ? `（偏移 ${detail.offset_seconds}s，置信度 ${detail.confidence}）` : '');
    }
  } catch (err) {
    message.value = '调轴失败：' + (err && err.message ? err.message : err);
  } finally {
    fixing.value = '';
  }
}

function closeDetail() {
  detailKey.value = '';
  detail.value = { items: [] };
}

async function fillSelected() {
  // 与海报上 DL 按钮语义一致：只处理「DL 可用」的作品（完整中字的自动跳过）
  const targets = selectedItems.value.filter((item) => item.dl_clickable);
  const skipped = selectedItems.value.length - targets.length;
  if (!targets.length) {
    message.value = selectedItems.value.length
      ? '所选作品都已有中文字幕，无需下载（灰色 DL 已忽略）'
      : '请先勾选要补字幕的作品';
    return
  }
  dlBusy.value = '__batch__';
  message.value = '';
  error.value = '';
  try {
    // 逐部调用与 DL 按钮相同的接口，保证优先级、重试计数与单部点按完全一致
    let queued = 0;
    let failed = 0;
    for (const item of targets) {
      try {
        const data = await callPlugin('download_priority', 'POST', { key: item.key });
        if (data && data.success !== false) queued += 1;
        else failed += 1;
      } catch (err) {
        failed += 1;
      }
    }
    message.value = `已加入下载队列并置顶 ${queued} 部`
      + (skipped ? `，忽略 ${skipped} 部已有字幕的` : '')
      + (failed ? `，${failed} 部提交失败` : '');
    await load();
  } catch (err) {
    error.value = '批量加入下载队列失败：' + (err && err.message ? err.message : err);
  } finally {
    dlBusy.value = '';
  }
}

async function aiSelected() {
  // 与海报上 AI 按钮语义一致：只处理「AI 可用」的作品（非中缺才可按）
  const targets = selectedItems.value.filter((item) => item.ai_clickable);
  const skipped = selectedItems.value.length - targets.length;
  if (!targets.length) {
    message.value = selectedItems.value.length
      ? '所选作品都没有可翻译的非中文字幕（灰色 AI 已忽略）'
      : '请先勾选要处理的影片';
    return
  }
  aiQueueing.value = '__batch__';
  message.value = '';
  error.value = '';
  try {
    let queued = 0;
    let failed = 0;
    for (const item of targets) {
      try {
        const data = await callPlugin('ai_priority', 'POST', { key: item.key });
        if (data && data.success !== false) queued += 1;
        else failed += 1;
      } catch (err) {
        failed += 1;
      }
    }
    message.value = `已加入 AI 翻译优先队列 ${queued} 部`
      + (skipped ? `，忽略 ${skipped} 部无可翻译字幕的` : '')
      + (failed ? `，${failed} 部提交失败` : '');
    await load();
  } catch (err) {
    error.value = '批量加入 AI 队列失败：' + (err && err.message ? err.message : err);
  } finally {
    aiQueueing.value = '';
  }
}

function fmtSize(bytes) {
  const value = Number(bytes || 0);
  return value ? (value / 1024 ** 3).toFixed(1) + ' GB' : ''
}

/**
 * 首次打开时让后端确认是否已有扫描数据，没有就后台补扫，并轮询到扫完为止。
 */
async function bootstrap() {
  try {
    await getBootstrap();
    for (let i = 0; i < 180; i += 1) {
      const overview = await getOverview();
      const running = Boolean((overview && overview.progress || {}).running);
      if (!running) break
      await new Promise((resolve) => window.setTimeout(resolve, 3000));
    }
    await load();
  } catch (err) {
    // 引导失败不影响页面主流程，错误在 load() 中呈现
  }
}

onMounted$2(async () => {
  await loadAiFlag();
  await load();
  // 只有整库确实没有数据时才触发引导扫描；此前用筛选后的 total 判断，
  // 翻到空页或筛选无结果时会误触发一次，白白多等十几秒
  const empty = !(counts.value.movie + counts.value.tv);
  if (empty && !error.value) await bootstrap();
});

watch(onlyGaps, () => {
  page.value = 1;
  load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$2("v-btn");
  const _component_v_alert = _resolveComponent$2("v-alert");
  const _component_v_icon = _resolveComponent$2("v-icon");
  const _component_v_select = _resolveComponent$2("v-select");
  const _component_v_text_field = _resolveComponent$2("v-text-field");
  const _component_v_checkbox = _resolveComponent$2("v-checkbox");
  const _component_v_spacer = _resolveComponent$2("v-spacer");
  const _component_v_card_title = _resolveComponent$2("v-card-title");
  const _component_v_chip = _resolveComponent$2("v-chip");
  const _component_v_card_text = _resolveComponent$2("v-card-text");
  const _component_v_card_actions = _resolveComponent$2("v-card-actions");
  const _component_v_card = _resolveComponent$2("v-card");
  const _component_v_dialog = _resolveComponent$2("v-dialog");
  const _component_VTab = _resolveComponent$2("VTab");
  const _component_VTabs = _resolveComponent$2("VTabs");

  return (_openBlock$2(), _createElementBlock$2("section", _hoisted_1$2, [
    _createElementVNode$2("div", _hoisted_2$2, [
      _createElementVNode$2("div", null, [
        _cache[17] || (_cache[17] = _createElementVNode$2("h2", null, "媒体库", -1)),
        _createElementVNode$2("p", null, "电影 " + _toDisplayString$2(counts.value.movie) + " 部 · 剧集 " + _toDisplayString$2(counts.value.tv) + " 部 · 当前 " + _toDisplayString$2(total.value) + " 项", 1)
      ]),
      _createElementVNode$2("div", _hoisted_3$2, [
        _createElementVNode$2("div", _hoisted_4$2, [
          _createVNode$2(_component_v_btn, {
            variant: "text",
            "prepend-icon": "mdi-refresh",
            onClick: load
          }, {
            default: _withCtx$2(() => [...(_cache[18] || (_cache[18] = [
              _createTextVNode$2("刷新", -1)
            ]))]),
            _: 1
          }),
          _createVNode$2(_component_v_btn, {
            variant: "tonal",
            color: "primary",
            "prepend-icon": "mdi-sync",
            loading: rechecking.value,
            title: selectedCount.value
                 ? '重查所选影片的字幕：外挂、内封、硬字幕全部重新判定，结果直接写回媒体库'
                 : '重查当前媒体库范围（按当前电影/剧集、分类、搜索与「只看缺中字」筛选）的字幕：外挂、内封、硬字幕全部重新判定',
            onClick: recheck
          }, {
            default: _withCtx$2(() => [
              _createTextVNode$2(_toDisplayString$2(selectedCount.value ? `更新所选` : '更新本库'), 1)
            ]),
            _: 1
          }, 8, ["loading", "title"])
        ]),
        _createElementVNode$2("div", _hoisted_5$2, [
          _createVNode$2(_component_v_btn, {
            color: "success",
            variant: "tonal",
            "prepend-icon": "mdi-download",
            disabled: !selectedCount.value,
            loading: dlBusy.value === '__batch__',
            title: '批量加入下载队列并置顶（与海报左下角 DL 按钮一致）；已勾选中灰色 DL 的作品会自动忽略',
            onClick: fillSelected
          }, {
            default: _withCtx$2(() => [
              _createTextVNode$2(" 补齐" + _toDisplayString$2(selectedCount.value ? `(${selectedCount.value})` : ''), 1)
            ]),
            _: 1
          }, 8, ["disabled", "loading"]),
          _createVNode$2(_component_v_btn, {
            color: "primary",
            variant: "tonal",
            "prepend-icon": "mdi-robot-outline",
            disabled: !selectedCount.value || !aiEnabled.value,
            loading: aiQueueing.value === '__batch__',
            title: !aiEnabled.value
                 ? '未启用 AI 翻译'
                 : '批量加入 AI 翻译优先队列（与海报右下角 AI 按钮一致）；已勾选中灰色 AI 的作品会自动忽略',
            onClick: aiSelected
          }, {
            default: _withCtx$2(() => [
              _createTextVNode$2(" AI 翻译" + _toDisplayString$2(selectedCount.value ? `(${selectedCount.value})` : ''), 1)
            ]),
            _: 1
          }, 8, ["disabled", "loading", "title"])
        ])
      ])
    ]),
    (error.value)
      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$2(() => [
            _createTextVNode$2(_toDisplayString$2(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$2("", true),
    (message.value)
      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
          key: 1,
          type: "info",
          variant: "tonal",
          density: "compact",
          closable: "",
          "onClick:close": _cache[0] || (_cache[0] = $event => (message.value = ''))
        }, {
          default: _withCtx$2(() => [
            _createTextVNode$2(_toDisplayString$2(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$2("", true),
    _createElementVNode$2("div", _hoisted_6$2, [
      _createElementVNode$2("div", _hoisted_7$2, [
        _createElementVNode$2("button", {
          type: "button",
          class: _normalizeClass$2({ active: kind.value === 'movie' }),
          onClick: _cache[1] || (_cache[1] = $event => (switchKind('movie')))
        }, [
          _createVNode$2(_component_v_icon, {
            icon: "mdi-movie-open-outline",
            size: "18"
          }),
          _cache[19] || (_cache[19] = _createTextVNode$2(" 电影 ", -1)),
          _createElementVNode$2("span", _hoisted_8$2, _toDisplayString$2(counts.value.movie), 1)
        ], 2),
        _createElementVNode$2("button", {
          type: "button",
          class: _normalizeClass$2({ active: kind.value === 'tv' }),
          onClick: _cache[2] || (_cache[2] = $event => (switchKind('tv')))
        }, [
          _createVNode$2(_component_v_icon, {
            icon: "mdi-television-classic",
            size: "18"
          }),
          _cache[20] || (_cache[20] = _createTextVNode$2(" 剧集 ", -1)),
          _createElementVNode$2("span", _hoisted_9$2, _toDisplayString$2(counts.value.tv), 1)
        ], 2)
      ]),
      _createVNode$2(_component_v_select, {
        modelValue: category.value,
        "onUpdate:modelValue": [
          _cache[3] || (_cache[3] = $event => ((category).value = $event)),
          _cache[4] || (_cache[4] = (value) => { category.value = value === '全部分类' ? '' : value; search(); })
        ],
        items: [{ name: '全部分类', count: '' }, ...categories.value],
        "item-title": "name",
        "item-value": "name",
        density: "compact",
        variant: "outlined",
        "hide-details": "",
        class: "cat-select"
      }, null, 8, ["modelValue", "items"]),
      _createVNode$2(_component_v_text_field, {
        modelValue: keyword.value,
        "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((keyword).value = $event)),
        density: "compact",
        variant: "outlined",
        "hide-details": "",
        placeholder: "搜索标题",
        "prepend-inner-icon": "mdi-magnify",
        class: "search-field",
        onKeyup: _withKeys(search, ["enter"])
      }, null, 8, ["modelValue"]),
      _createVNode$2(_component_v_checkbox, {
        modelValue: onlyGaps.value,
        "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((onlyGaps).value = $event)),
        label: "只看缺中字",
        density: "compact",
        "hide-details": ""
      }, null, 8, ["modelValue"]),
      _cache[21] || (_cache[21] = _createElementVNode$2("div", { class: "spacer" }, null, -1)),
      _createElementVNode$2("div", _hoisted_10$2, [
        _createVNode$2(_component_v_btn, {
          icon: "mdi-chevron-left",
          size: "small",
          variant: "text",
          disabled: page.value <= 1,
          onClick: _cache[7] || (_cache[7] = $event => (changePage(page.value - 1)))
        }, null, 8, ["disabled"]),
        _createElementVNode$2("span", _hoisted_11$2, _toDisplayString$2(page.value) + " / " + _toDisplayString$2(pageCount.value), 1),
        _createVNode$2(_component_v_btn, {
          icon: "mdi-chevron-right",
          size: "small",
          variant: "text",
          disabled: page.value >= pageCount.value,
          onClick: _cache[8] || (_cache[8] = $event => (changePage(page.value + 1)))
        }, null, 8, ["disabled"])
      ])
    ]),
    (loading.value)
      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_12$2, [
          (_openBlock$2(), _createElementBlock$2(_Fragment$2, null, _renderList$2(12, (n) => {
            return _createElementVNode$2("div", {
              key: n,
              class: "poster-skeleton"
            })
          }), 64))
        ]))
      : (!items.value.length)
        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_13$2, [
            _createVNode$2(_component_v_icon, {
              icon: "mdi-movie-off-outline",
              size: "48"
            }),
            _createElementVNode$2("div", null, "没有数据" + _toDisplayString$2(onlyGaps.value ? '（当前筛选下没有缺中文字幕的条目）' : '（先在「总览」执行一次扫描）'), 1)
          ]))
        : (_openBlock$2(), _createElementBlock$2("div", _hoisted_14$2, [
            (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(items.value, (item) => {
              return (_openBlock$2(), _createElementBlock$2("article", {
                key: item.key,
                class: _normalizeClass$2(["poster-card", { selected: isSelected(item), gap: item.gaps > 0 }])
              }, [
                _createElementVNode$2("button", {
                  type: "button",
                  class: "poster-frame",
                  onClick: $event => (openDetail(item))
                }, [
                  (item.poster_url)
                    ? (_openBlock$2(), _createElementBlock$2("img", {
                        key: 0,
                        src: item.poster_url,
                        alt: item.title,
                        loading: "lazy"
                      }, null, 8, _hoisted_16$1))
                    : (_openBlock$2(), _createElementBlock$2("div", _hoisted_17$1, [
                        _createVNode$2(_component_v_icon, {
                          icon: "mdi-movie-open",
                          size: "34"
                        }),
                        _createElementVNode$2("span", null, _toDisplayString$2(item.title), 1)
                      ])),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-badge state", 'state-' + (item.sub_state || 'mixed')])
                  }, _toDisplayString$2(item.sub_label || ('缺 ' + (item.gaps || 0))), 3),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-corner dl", { on: item.dl_clickable, busy: dlBusy.value === item.key }]),
                    title: item.dl_clickable ? '立即加入下载队列并置顶（达到单条重试上限后停止）' : '已有中文字幕，无需下载',
                    onClick: _withModifiers($event => (item.dl_clickable ? prioritizeDownload(item) : null), ["stop"])
                  }, " DL ", 10, _hoisted_18$1),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-corner search on", { busy: searchBusy.value === item.key }]),
                    title: "手动检索字幕：在全部启用的来源里搜索，列出结果由你选择下载（不消耗每日下载额度）",
                    onClick: _withModifiers($event => (openManualSearch(item)), ["stop"])
                  }, [
                    _createVNode$2(_component_v_icon, { size: "14" }, {
                      default: _withCtx$2(() => [...(_cache[22] || (_cache[22] = [
                        _createTextVNode$2("mdi-magnify", -1)
                      ]))]),
                      _: 1
                    })
                  ], 10, _hoisted_19$1),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-corner ai", { on: item.ai_clickable && aiEnabled.value, busy: aiQueueing.value === item.key }]),
                    title: !aiEnabled.value
                  ? '未启用 AI 翻译'
                  : (item.ai_clickable ? '把该影片的非中文字幕交给 AI 翻译，并置顶处理' : '没有可翻译的非中文字幕'),
                    onClick: _withModifiers($event => (item.ai_clickable && aiEnabled.value ? prioritizeAi(item) : null), ["stop"])
                  }, " AI ", 10, _hoisted_20$1),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-check", { on: isSelected(item) }]),
                    onClick: _withModifiers($event => (toggle(item)), ["stop"])
                  }, [
                    _createVNode$2(_component_v_icon, { size: "16" }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$2(_toDisplayString$2(isSelected(item) ? 'mdi-check' : ''), 1)
                      ]),
                      _: 2
                    }, 1024)
                  ], 10, _hoisted_21$1)
                ], 8, _hoisted_15$1),
                _createElementVNode$2("div", _hoisted_22$1, [
                  _createElementVNode$2("div", {
                    class: "poster-title",
                    title: item.title
                  }, _toDisplayString$2(item.title), 9, _hoisted_23$1),
                  _createElementVNode$2("div", _hoisted_24$1, [
                    _createElementVNode$2("span", null, _toDisplayString$2(item.year || '—'), 1),
                    (kind.value === 'tv')
                      ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_25$1, "· " + _toDisplayString$2(item.episode_count) + " 集", 1))
                      : _createCommentVNode$2("", true),
                    (kind.value === 'tv' && item.specials_count)
                      ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_26$1, "· 特典 " + _toDisplayString$2(item.specials_count), 1))
                      : (kind.value !== 'tv')
                        ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_27$1, "· " + _toDisplayString$2(item.count) + " 个文件", 1))
                        : _createCommentVNode$2("", true)
                  ]),
                  _createElementVNode$2("div", _hoisted_28$1, [
                    _createElementVNode$2("span", _hoisted_29$1, _toDisplayString$2(item.category), 1)
                  ])
                ])
              ], 2))
            }), 128))
          ])),
    _createVNode$2(_component_v_dialog, {
      modelValue: searchDialog.value,
      "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((searchDialog).value = $event)),
      "max-width": "900",
      scrollable: ""
    }, {
      default: _withCtx$2(() => [
        _createVNode$2(_component_v_card, null, {
          default: _withCtx$2(() => [
            _createVNode$2(_component_v_card_title, { class: "detail-title" }, {
              default: _withCtx$2(() => [
                _createTextVNode$2(" 检索字幕 · " + _toDisplayString$2(searchTitle.value) + " ", 1),
                _createVNode$2(_component_v_spacer),
                _createVNode$2(_component_v_btn, {
                  icon: "mdi-close",
                  variant: "text",
                  onClick: _cache[9] || (_cache[9] = $event => (searchDialog.value = false))
                })
              ]),
              _: 1
            }),
            _createVNode$2(_component_v_card_text, null, {
              default: _withCtx$2(() => [
                _cache[32] || (_cache[32] = _createElementVNode$2("div", { class: "cell-hint mb-2" }, " 在全部已启用来源中检索，不消耗每日下载额度；选定后下载会正常计入该来源手动下载额度。 ", -1)),
                (searchIsTv.value)
                  ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_30$1, [
                      _cache[24] || (_cache[24] = _createElementVNode$2("span", { class: "season-picker__label" }, "检索目标", -1)),
                      _createVNode$2(_component_v_select, {
                        "model-value": searchSeason.value,
                        items: [{ title: '全部季', value: -1 }].concat(seasonOptions.value.map(s => ({ title: s.label, value: Number(s.season) }))),
                        "item-title": "title",
                        "item-value": "value",
                        density: "compact",
                        variant: "outlined",
                        "hide-details": "",
                        class: "season-input",
                        "onUpdate:modelValue": onSeasonChange
                      }, null, 8, ["model-value", "items"]),
                      _createVNode$2(_component_v_select, {
                        "model-value": searchEpisode.value,
                        items: episodeOptions.value,
                        "item-title": "title",
                        "item-value": "value",
                        density: "compact",
                        variant: "outlined",
                        "hide-details": "",
                        class: "season-input",
                        "onUpdate:modelValue": onEpisodeChange
                      }, null, 8, ["model-value", "items"]),
                      _createVNode$2(_component_v_btn, {
                        size: "small",
                        color: "primary",
                        variant: "flat",
                        "prepend-icon": "mdi-magnify",
                        loading: searchLoading.value,
                        onClick: researchWithSeason
                      }, {
                        default: _withCtx$2(() => [...(_cache[23] || (_cache[23] = [
                          _createTextVNode$2("开始搜索", -1)
                        ]))]),
                        _: 1
                      }, 8, ["loading"])
                    ]))
                  : (_openBlock$2(), _createElementBlock$2("div", _hoisted_31$1, [
                      _createVNode$2(_component_v_btn, {
                        color: "primary",
                        variant: "flat",
                        "prepend-icon": "mdi-magnify",
                        loading: searchLoading.value,
                        onClick: researchWithSeason
                      }, {
                        default: _withCtx$2(() => [...(_cache[25] || (_cache[25] = [
                          _createTextVNode$2("开始搜索", -1)
                        ]))]),
                        _: 1
                      }, 8, ["loading"]),
                      _cache[26] || (_cache[26] = _createElementVNode$2("span", { class: "cell-hint" }, "按片名在全部已启用来源中检索", -1))
                    ])),
                (searchLoading.value)
                  ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_32$1, " 正在检索全部来源…已等待 " + _toDisplayString$2(searchElapsed.value) + " 秒（通常 20–60 秒） ", 1))
                  : (!searchStarted.value)
                    ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_33$1, _toDisplayString$2(searchIsTv.value
              ? '选择季/集后点「开始搜索」；选「全部季 / 全部集」则按整部剧检索。'
              : '点「开始搜索」按片名检索该电影的字幕。'), 1))
                    : (_openBlock$2(), _createElementBlock$2(_Fragment$2, { key: 4 }, [
                        (searchPartial.value)
                          ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
                              key: 0,
                              type: "warning",
                              variant: "tonal",
                              density: "compact",
                              class: "mb-2"
                            }, {
                              default: _withCtx$2(() => [...(_cache[27] || (_cache[27] = [
                                _createTextVNode$2(" 检索未在时限内全部返回，下面是已完成来源的结果；可以再点一次放大镜重试。 ", -1)
                              ]))]),
                              _: 1
                            }))
                          : _createCommentVNode$2("", true),
                        (searchError.value)
                          ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
                              key: 1,
                              type: "error",
                              variant: "tonal",
                              density: "compact",
                              class: "mb-2"
                            }, {
                              default: _withCtx$2(() => [
                                _createTextVNode$2(_toDisplayString$2(searchError.value), 1)
                              ]),
                              _: 1
                            }))
                          : _createCommentVNode$2("", true),
                        (searchProviders.value.length)
                          ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_34$1, [
                              (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(searchProviders.value, (p) => {
                                return (_openBlock$2(), _createElementBlock$2("span", {
                                  key: p.provider,
                                  class: _normalizeClass$2(["provider-chip", { bad: !p.ok }])
                                }, _toDisplayString$2(p.provider) + "：" + _toDisplayString$2(p.ok ? (p.count + ' 条') : (p.reason || '失败')), 3))
                              }), 128))
                            ]))
                          : _createCommentVNode$2("", true),
                        (searchDropped.value)
                          ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_35$1, " 已自动过滤 " + _toDisplayString$2(searchDropped.value) + " 条与《" + _toDisplayString$2(searchTitle.value) + "》无关的候选 ", 1))
                          : _createCommentVNode$2("", true),
                        (!searchItems.value.length)
                          ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_36$1, "没有检索到任何字幕"))
                          : (_openBlock$2(), _createElementBlock$2("div", _hoisted_37$1, [
                              _createElementVNode$2("table", _hoisted_38$1, [
                                _cache[31] || (_cache[31] = _createElementVNode$2("thead", null, [
                                  _createElementVNode$2("tr", null, [
                                    _createElementVNode$2("th", { class: "st-idx" }, "＃"),
                                    _createElementVNode$2("th", { class: "st-title" }, "字幕名"),
                                    _createElementVNode$2("th", { class: "st-provider" }, "来源"),
                                    _createElementVNode$2("th", { class: "st-lang" }, "语言"),
                                    _createElementVNode$2("th", { class: "st-format" }, "格式"),
                                    _createElementVNode$2("th", { class: "st-ep" }, "季集"),
                                    _createElementVNode$2("th", { class: "st-action" }, "操作")
                                  ])
                                ], -1)),
                                _createElementVNode$2("tbody", null, [
                                  (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(searchItems.value, (row) => {
                                    return (_openBlock$2(), _createElementBlock$2("tr", {
                                      key: row.index
                                    }, [
                                      _createElementVNode$2("td", _hoisted_39$1, _toDisplayString$2(row.index + 1), 1),
                                      _createElementVNode$2("td", _hoisted_40$1, [
                                        _createElementVNode$2("div", {
                                          class: "st-title__name",
                                          title: row.title
                                        }, _toDisplayString$2(row.title), 9, _hoisted_41$1),
                                        _createElementVNode$2("div", {
                                          class: "text-caption text-medium-emphasis",
                                          title: row.file_name
                                        }, _toDisplayString$2(row.file_name || row.site_name || '—'), 9, _hoisted_42$1)
                                      ]),
                                      _createElementVNode$2("td", _hoisted_43$1, _toDisplayString$2(row.provider), 1),
                                      _createElementVNode$2("td", _hoisted_44$1, _toDisplayString$2(row.language || row.bucket || '—'), 1),
                                      _createElementVNode$2("td", _hoisted_45$1, _toDisplayString$2(row.format), 1),
                                      _createElementVNode$2("td", _hoisted_46$1, [
                                        (row.episode_match)
                                          ? (_openBlock$2(), _createBlock$2(_component_v_chip, {
                                              key: 0,
                                              size: "x-small",
                                              color: "success",
                                              variant: "flat"
                                            }, {
                                              default: _withCtx$2(() => [...(_cache[28] || (_cache[28] = [
                                                _createTextVNode$2("本集", -1)
                                              ]))]),
                                              _: 1
                                            }))
                                          : (row.episode_conflict)
                                            ? (_openBlock$2(), _createBlock$2(_component_v_chip, {
                                                key: 1,
                                                size: "x-small",
                                                color: "warning",
                                                variant: "flat"
                                              }, {
                                                default: _withCtx$2(() => [...(_cache[29] || (_cache[29] = [
                                                  _createTextVNode$2("别的季集", -1)
                                                ]))]),
                                                _: 1
                                              }))
                                            : (_openBlock$2(), _createElementBlock$2("span", _hoisted_47$1, "—"))
                                      ]),
                                      _createElementVNode$2("td", _hoisted_48$1, [
                                        _createVNode$2(_component_v_btn, {
                                          size: "x-small",
                                          variant: "tonal",
                                          color: "primary",
                                          loading: searchDownloading.value === row.index,
                                          onClick: $event => (downloadManual(row))
                                        }, {
                                          default: _withCtx$2(() => [...(_cache[30] || (_cache[30] = [
                                            _createTextVNode$2("下载", -1)
                                          ]))]),
                                          _: 1
                                        }, 8, ["loading", "onClick"])
                                      ])
                                    ]))
                                  }), 128))
                                ])
                              ])
                            ]))
                      ], 64))
              ]),
              _: 1
            }),
            _createVNode$2(_component_v_card_actions, null, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_spacer),
                _createVNode$2(_component_v_btn, {
                  variant: "text",
                  onClick: _cache[10] || (_cache[10] = $event => (searchDialog.value = false))
                }, {
                  default: _withCtx$2(() => [...(_cache[33] || (_cache[33] = [
                    _createTextVNode$2("关闭", -1)
                  ]))]),
                  _: 1
                })
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode$2(_component_v_dialog, {
      modelValue: conflictDialog.value,
      "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((conflictDialog).value = $event)),
      "max-width": "480"
    }, {
      default: _withCtx$2(() => [
        _createVNode$2(_component_v_card, null, {
          default: _withCtx$2(() => [
            _createVNode$2(_component_v_card_title, { class: "detail-title" }, {
              default: _withCtx$2(() => [
                _cache[34] || (_cache[34] = _createTextVNode$2(" 该字幕可能属于别的季/集 ", -1)),
                _createVNode$2(_component_v_spacer),
                _createVNode$2(_component_v_btn, {
                  icon: "mdi-close",
                  variant: "text",
                  onClick: _cache[12] || (_cache[12] = $event => (conflictDialog.value = false))
                })
              ]),
              _: 1
            }),
            _createVNode$2(_component_v_card_text, null, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_alert, {
                  type: "warning",
                  variant: "tonal",
                  density: "compact",
                  class: "mb-2"
                }, {
                  default: _withCtx$2(() => [
                    _createTextVNode$2(_toDisplayString$2(conflictMessage.value), 1)
                  ]),
                  _: 1
                }),
                _createElementVNode$2("div", _hoisted_49$1, [
                  _createTextVNode$2(" 目标：S" + _toDisplayString$2(String(searchSeason.value).padStart(2, '0')) + "E" + _toDisplayString$2(String(searchEpisode.value).padStart(2, '0')), 1),
                  _cache[35] || (_cache[35] = _createElementVNode$2("br", null, null, -1)),
                  _createTextVNode$2(" 候选：" + _toDisplayString$2(conflictRow.value && conflictRow.value.title), 1)
                ]),
                _cache[36] || (_cache[36] = _createElementVNode$2("div", { class: "cell-hint mt-2" }, " 继续下载会用这份字幕命名成当前集，可能导致内容与画面不对应。确认无误后再继续。 ", -1))
              ]),
              _: 1
            }),
            _createVNode$2(_component_v_card_actions, null, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_spacer),
                _createVNode$2(_component_v_btn, {
                  variant: "text",
                  onClick: _cache[13] || (_cache[13] = $event => (conflictDialog.value = false))
                }, {
                  default: _withCtx$2(() => [...(_cache[37] || (_cache[37] = [
                    _createTextVNode$2("取消", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode$2(_component_v_btn, {
                  color: "warning",
                  variant: "flat",
                  onClick: forceDownloadManual
                }, {
                  default: _withCtx$2(() => [...(_cache[38] || (_cache[38] = [
                    _createTextVNode$2("仍然下载", -1)
                  ]))]),
                  _: 1
                })
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode$2(_component_v_dialog, {
      "model-value": Boolean(detailKey.value),
      "max-width": "720",
      scrollable: "",
      "onUpdate:modelValue": _cache[16] || (_cache[16] = (v) => !v && closeDetail())
    }, {
      default: _withCtx$2(() => [
        _createVNode$2(_component_v_card, null, {
          default: _withCtx$2(() => [
            _createVNode$2(_component_v_card_title, { class: "detail-title" }, {
              default: _withCtx$2(() => [
                _cache[39] || (_cache[39] = _createTextVNode$2(" 文件明细 ", -1)),
                _createVNode$2(_component_v_spacer),
                _createVNode$2(_component_v_btn, {
                  icon: "mdi-close",
                  variant: "text",
                  onClick: closeDetail
                })
              ]),
              _: 1
            }),
            _createVNode$2(_component_v_card_text, { class: "detail-body" }, {
              default: _withCtx$2(() => [
                (detailLoading.value)
                  ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_50$1, "加载中…"))
                  : _createCommentVNode$2("", true),
                (!detailLoading.value && showSeasonTabs.value)
                  ? (_openBlock$2(), _createBlock$2(_component_VTabs, {
                      key: 1,
                      modelValue: detailSeason.value,
                      "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((detailSeason).value = $event)),
                      density: "compact",
                      class: "detail-season-tabs"
                    }, {
                      default: _withCtx$2(() => [
                        (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(detailSeasons.value, (season) => {
                          return (_openBlock$2(), _createBlock$2(_component_VTab, {
                            key: season,
                            value: season
                          }, {
                            default: _withCtx$2(() => [
                              _createTextVNode$2(_toDisplayString$2(season === 0 ? '第 0 季（特别篇）' : `第 ${season} 季`) + " ", 1),
                              _createElementVNode$2("span", _hoisted_51$1, _toDisplayString$2(seasonCount(season)), 1)
                            ]),
                            _: 2
                          }, 1032, ["value"]))
                        }), 128)),
                        _createVNode$2(_component_VTab, { value: "all" }, {
                          default: _withCtx$2(() => [
                            _createTextVNode$2("全部（" + _toDisplayString$2((detail.value.items || []).length) + "）", 1)
                          ]),
                          _: 1
                        })
                      ]),
                      _: 1
                    }, 8, ["modelValue"]))
                  : _createCommentVNode$2("", true),
                (!detailLoading.value)
                  ? (_openBlock$2(), _createElementBlock$2("table", _hoisted_52$1, [
                      _cache[41] || (_cache[41] = _createElementVNode$2("thead", null, [
                        _createElementVNode$2("tr", null, [
                          _createElementVNode$2("th", null, "文件"),
                          _createElementVNode$2("th", null, "季集"),
                          _createElementVNode$2("th", null, "字幕"),
                          _createElementVNode$2("th", null, "尝试"),
                          _createElementVNode$2("th", null, "操作")
                        ])
                      ], -1)),
                      _createElementVNode$2("tbody", null, [
                        (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(detailRows.value, (row) => {
                          return (_openBlock$2(), _createElementBlock$2("tr", {
                            key: row.path
                          }, [
                            _createElementVNode$2("td", null, [
                              _createElementVNode$2("div", _hoisted_53$1, _toDisplayString$2(row.name), 1),
                              _createElementVNode$2("div", _hoisted_54$1, _toDisplayString$2(fmtSize(row.size)), 1)
                            ]),
                            _createElementVNode$2("td", null, _toDisplayString$2(row.kind === 'tv'
                  ? 'S' + String(row.season || 0).padStart(2, '0') + (row.episode ? 'E' + String(row.episode).padStart(2, '0') : '')
                  : '—'), 1),
                            _createElementVNode$2("td", null, [
                              _createElementVNode$2("span", {
                                class: _normalizeClass$2(["tag", row.has_chinese ? 'ok' : 'warn'])
                              }, _toDisplayString$2(row.has_chinese ? '有中字' : '缺中字'), 3),
                              (row.embedded_chinese && !row.chinese_source)
                                ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_55, " 内封字幕"))
                                : (sourceLabel(row))
                                  ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_56, _toDisplayString$2(sourceLabel(row)), 1))
                                  : _createCommentVNode$2("", true),
                              (row.has_hardsub && row.chinese_source !== '硬字幕')
                                ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_57, " 硬字幕"))
                                : _createCommentVNode$2("", true),
                              (Number(row.ext_subs) > 0)
                                ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_58, " 外挂 " + _toDisplayString$2(row.ext_subs), 1))
                                : _createCommentVNode$2("", true)
                            ]),
                            _createElementVNode$2("td", null, _toDisplayString$2(row.attempts || 0), 1),
                            _createElementVNode$2("td", null, [
                              _createVNode$2(_component_v_btn, {
                                size: "x-small",
                                variant: "tonal",
                                loading: fixing.value === row.path,
                                disabled: !hasExternalSubs(row),
                                onClick: $event => (fixTimeline$1(row.path))
                              }, {
                                default: _withCtx$2(() => [...(_cache[40] || (_cache[40] = [
                                  _createTextVNode$2(" 调轴 ", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled", "onClick"]),
                              (!hasExternalSubs(row))
                                ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_59, _toDisplayString$2(row.has_hardsub ? '仅硬封字幕，调轴不适用' : '仅内封字幕，调轴不适用'), 1))
                                : _createCommentVNode$2("", true)
                            ])
                          ]))
                        }), 128))
                      ])
                    ]))
                  : _createCommentVNode$2("", true)
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["model-value"])
  ]))
}
}

};
const MediaPane = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-ed8c8755"]]);

const {createElementVNode:_createElementVNode$1,toDisplayString:_toDisplayString$1,createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,openBlock:_openBlock$1,createElementBlock:_createElementBlock$1,createCommentVNode:_createCommentVNode$1,createBlock:_createBlock$1,renderList:_renderList$1,Fragment:_Fragment$1,normalizeClass:_normalizeClass$1} = await importShared('vue');


const _hoisted_1$1 = { class: "pane" };
const _hoisted_2$1 = { class: "pane-head" };
const _hoisted_3$1 = {
  key: 0,
  class: "mode-hint"
};
const _hoisted_4$1 = { class: "pane-actions" };
const _hoisted_5$1 = { class: "progress-text" };
const _hoisted_6$1 = { class: "queue-actions" };
const _hoisted_7$1 = { class: "queue-filters" };
const _hoisted_8$1 = {
  key: 2,
  class: "queue-table-wrap"
};
const _hoisted_9$1 = { class: "col-check" };
const _hoisted_10$1 = { class: "col-check" };
const _hoisted_11$1 = { class: "col-shrink" };
const _hoisted_12$1 = { class: "col-shrink text-caption" };
const _hoisted_13$1 = { class: "col-name" };
const _hoisted_14$1 = { class: "text-caption text-medium-emphasis" };
const _hoisted_15 = { class: "col-shrink text-caption" };
const _hoisted_16 = { class: "col-shrink text-caption" };
const _hoisted_17 = { class: "col-shrink text-caption" };
const _hoisted_18 = { class: "col-error text-caption text-error" };
const _hoisted_19 = { class: "col-shrink text-caption" };
const _hoisted_20 = { class: "col-shrink text-caption" };
const _hoisted_21 = { class: "col-shrink" };
const _hoisted_22 = {
  key: 2,
  class: "queue-table-wrap"
};
const _hoisted_23 = { class: "col-shrink text-caption" };
const _hoisted_24 = { class: "col-name" };
const _hoisted_25 = { class: "text-caption text-medium-emphasis" };
const _hoisted_26 = { class: "col-shrink text-caption" };
const _hoisted_27 = { class: "col-shrink text-caption" };
const _hoisted_28 = { class: "col-shrink text-caption" };
const _hoisted_29 = { class: "col-shrink text-caption" };
const _hoisted_30 = { class: "col-shrink text-caption" };
const _hoisted_31 = { class: "col-shrink text-caption" };
const _hoisted_32 = { key: 1 };
const _hoisted_33 = { class: "col-shrink" };
const _hoisted_34 = {
  key: 0,
  class: "empty"
};
const _hoisted_35 = { class: "detail-grid" };
const _hoisted_36 = { class: "detail-row" };
const _hoisted_37 = { class: "detail-row" };
const _hoisted_38 = { class: "detail-row" };
const _hoisted_39 = { class: "detail-row" };
const _hoisted_40 = { class: "detail-path" };
const _hoisted_41 = { class: "detail-row" };
const _hoisted_42 = { class: "detail-row" };
const _hoisted_43 = { class: "detail-row" };
const _hoisted_44 = { class: "detail-row" };
const _hoisted_45 = { class: "detail-row" };
const _hoisted_46 = { class: "detail-row" };
const _hoisted_47 = { class: "detail-row" };
const _hoisted_48 = { class: "detail-row" };
const _hoisted_49 = { class: "detail-row" };
const _hoisted_50 = { class: "detail-logs" };
const _hoisted_51 = {
  key: 0,
  class: "empty"
};
const _hoisted_52 = { class: "log-time" };
const _hoisted_53 = { class: "log-level" };
const _hoisted_54 = { class: "log-text" };

const {computed: computed$1,onMounted: onMounted$1,onUnmounted: onUnmounted$1,ref: ref$1} = await importShared('vue');


const _sfc_main$1 = {
  __name: 'QueuePane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
},
  setup(__props) {

const loading = ref$1(true);
const error = ref$1('');
const message = ref$1('');
const queue = ref$1([]);


const progress = ref$1({});
const config = ref$1({});

let timer = null;

// ---- 队列筛选、勾选与任务详情 ----
const filterStatus = ref$1('all');
// 「队列 / 已完成」两栏切换
const activeTab = ref$1('queue');
const filterKind = ref$1('all');
const filterPriority = ref$1('all');
const filterKeyword = ref$1('');
// 「修改状态」下拉的当前选择
const filterStatusAction = ref$1('ignored');
const selectedPaths = ref$1([]);
const taskDialog = ref$1(false);
const taskDetail = ref$1(null);
const taskLoading = ref$1(false);
const acting = ref$1(false);

const STATUS_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '等待下载', value: 'waiting' },
  { title: '下载中', value: 'running' },
  { title: '待重试', value: 'retry' },
  { title: '失败', value: 'failed' },
  { title: '忽略', value: 'ignored' },
];

// 「修改状态」是人工干预入口：只允许在「等待下载」和「忽略」之间切换，
// 已完成 / 待重试 / 下载中 都由插件自己维护，手动改成这些状态没有意义
const STATUS_ACTION_OPTIONS = [
  { title: '等待下载', value: 'waiting' },
  { title: '忽略', value: 'ignored' },
];
const KIND_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '电影', value: 'movie' },
  { title: '电视剧', value: 'tv' },
];
const PRIORITY_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '低（7-9）', value: 'low' },
  { title: '中（4-6）', value: 'mid' },
  { title: '高（0-3）', value: 'high' },
];

// 状态标签配色
const STATUS_COLOR = {
  waiting: 'default',
  running: 'info',
  done: 'success',
  // 待重试是「这次没成功、还会再来」，用琥珀色与真正的失败区分
  retry: 'deep-orange-lighten-1',
  failed: 'error',
  ignored: 'warning',
};

// 各状态的任务数，用于队列标题行
const counts = computed$1(() => {
  const result = { waiting: 0, running: 0, done: 0, retry: 0, failed: 0, ignored: 0 };
  for (const item of queue.value || []) {
    const key = item.status || 'waiting';
    if (key in result) result[key] += 1;
  }
  return result
});

// 已完成的任务单独一栏，不再混在主队列里
const doneQueue = computed$1(() => (queue.value || []).filter(i => i.status === 'done'));
// 主队列：排除已完成
const pendingQueue = computed$1(() => (queue.value || []).filter(i => i.status !== 'done'));

// 按状态 / 类型 / 优先级 / 关键字过滤后的队列（主队列，不含已完成）
const visibleQueue = computed$1(() => {
  // v-text-field 的 clearable 在清空时会写回 null/undefined，这里统一兜底成字符串
  const keyword = String(filterKeyword.value ?? '').trim().toLowerCase();
  return pendingQueue.value.filter((item) => {
    if (filterStatus.value !== 'all' && item.status !== filterStatus.value) return false
    if (filterKind.value !== 'all') {
      const isTv = Number(item.season || 0) > 0;
      if ((filterKind.value === 'tv') !== isTv) return false
    }
    const priority = Number(item.priority ?? 5);
    if (filterPriority.value === 'high' && priority > 3) return false
    if (filterPriority.value === 'mid' && (priority < 4 || priority > 6)) return false
    if (filterPriority.value === 'low' && priority < 7) return false
    if (keyword) {
      const text = `${item.title || ''} ${item.name || ''} ${item.category || ''}`.toLowerCase();
      if (!text.includes(keyword)) return false
    }
    return true
  })
});

// 已完成栏同样支持关键字搜索，便于在大量完成记录里定位
const visibleDone = computed$1(() => {
  const keyword = String(filterKeyword.value ?? '').trim().toLowerCase();
  if (!keyword) return doneQueue.value
  return doneQueue.value.filter((item) => {
    const text = `${item.title || ''} ${item.name || ''} ${item.category || ''}`.toLowerCase();
    return text.includes(keyword)
  })
});

const allVisibleSelected = computed$1(() => {
  const paths = visibleQueue.value.map(item => item.path);
  return paths.length > 0 && paths.every(path => selectedPaths.value.includes(path))
});

const someVisibleSelected = computed$1(() => {
  const paths = visibleQueue.value.map(item => item.path);
  return selectedPaths.value.length > 0 && !allVisibleSelected.value && paths.some(p => selectedPaths.value.includes(p))
});

function toggleRow(item) {
  const path = item && item.path;
  if (!path) return
  const index = selectedPaths.value.indexOf(path);
  if (index >= 0) selectedPaths.value.splice(index, 1);
  else selectedPaths.value.push(path);
}

function toggleAll(value) {
  const paths = visibleQueue.value.map(item => item.path);
  if (value) {
    const merged = new Set([...selectedPaths.value, ...paths]);
    selectedPaths.value = Array.from(merged);
  } else {
    selectedPaths.value = selectedPaths.value.filter(path => !paths.includes(path));
  }
}

// 批量操作：状态或优先级
async function doAction(action, status) {
  if (!selectedPaths.value.length) {
    message.value = '请先勾选任务';
    return
  }
  acting.value = true;
  try {
    const payload = { action, paths: [...selectedPaths.value] };
    if (status) payload.status = status;
    const data = await queueAction(payload);
    message.value = (data && data.message) || '已提交';
    await load();
  } catch (err) {
    message.value = '操作失败：' + (err && err.message ? err.message : err);
  } finally {
    acting.value = false;
  }
}

// 打开任务详情（含逐条日志）
async function openTask(item) {
  if (!item || !item.path) return
  taskDialog.value = true;
  taskLoading.value = true;
  taskDetail.value = null;
  try {
    const data = await queueTask(item.path);
    taskDetail.value = (data && data.task) || null;
  } catch (err) {
    message.value = '读取任务详情失败：' + (err && err.message ? err.message : err);
    taskDialog.value = false;
  } finally {
    taskLoading.value = false;
  }
}

function fmtTime(value) {
  return value ? String(value).replace('T', ' ') : '—'
}

const running = computed$1(() => Boolean(progress.value.running));
// 是否开启「扫描时边扫边补」：开启后补齐全由插件自动完成，手动补齐按钮置灰
const autoFillAfterScan = computed$1(() => Boolean((config.value && (config.value.model || config.value) || {}).auto_fill_after_scan));
const percent = computed$1(() => {
  const p = progress.value || {};
  if (!p.total) return running.value ? 5 : 0
  return Math.min(100, Math.round(((p.done || 0) / p.total) * 100))
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [queueData, configData] = await Promise.all([getQueue(), getConfig()]);
    queue.value = (queueData && queueData.queue) || [];


    progress.value = (queueData && queueData.progress) || {};
    config.value = configData || {};
  } catch (err) {
    error.value = '读取队列失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
    if (running.value && !timer) {
      timer = window.setInterval(async () => {
        await load();
        if (!running.value && timer) {
          window.clearInterval(timer);
          timer = null;
        }
      }, 4000);
    }
  }
}

async function fillNow() {
  try {
    const data = await startFill({ limit: 0 });
    message.value = (data && data.message) || '已提交';
    await load();
  } catch (err) {
    message.value = '提交失败：' + (err && err.message ? err.message : err);
  }
}

onMounted$1(load);
onUnmounted$1(() => {
  if (timer) window.clearInterval(timer);
});

return (_ctx, _cache) => {
  const _component_v_chip = _resolveComponent$1("v-chip");
  const _component_v_btn = _resolveComponent$1("v-btn");
  const _component_v_alert = _resolveComponent$1("v-alert");
  const _component_v_progress_linear = _resolveComponent$1("v-progress-linear");
  const _component_v_card_text = _resolveComponent$1("v-card-text");
  const _component_v_card = _resolveComponent$1("v-card");
  const _component_v_tab = _resolveComponent$1("v-tab");
  const _component_v_tabs = _resolveComponent$1("v-tabs");
  const _component_v_divider = _resolveComponent$1("v-divider");
  const _component_v_select = _resolveComponent$1("v-select");
  const _component_v_text_field = _resolveComponent$1("v-text-field");
  const _component_v_checkbox_btn = _resolveComponent$1("v-checkbox-btn");
  const _component_v_table = _resolveComponent$1("v-table");
  const _component_v_window_item = _resolveComponent$1("v-window-item");
  const _component_v_window = _resolveComponent$1("v-window");
  const _component_v_spacer = _resolveComponent$1("v-spacer");
  const _component_v_card_title = _resolveComponent$1("v-card-title");
  const _component_v_dialog = _resolveComponent$1("v-dialog");

  return (_openBlock$1(), _createElementBlock$1("section", _hoisted_1$1, [
    _createElementVNode$1("div", _hoisted_2$1, [
      _createElementVNode$1("div", null, [
        _cache[15] || (_cache[15] = _createElementVNode$1("h2", null, "下载队列", -1)),
        _createElementVNode$1("p", null, " 间隔 " + _toDisplayString$1(config.value.interval_seconds || 10) + "s · 单条重试间隔 " + _toDisplayString$1(config.value.one_sub_download_interval_hours || 12) + "h · 重试上限 " + _toDisplayString$1(config.value.max_retry_times || 3) + " 次 ", 1),
        (config.value.dry_run)
          ? (_openBlock$1(), _createElementBlock$1("p", _hoisted_3$1, [
              _createVNode$1(_component_v_chip, {
                size: "x-small",
                color: "warning",
                variant: "tonal",
                label: ""
              }, {
                default: _withCtx$1(() => [...(_cache[13] || (_cache[13] = [
                  _createTextVNode$1("预演", -1)
                ]))]),
                _: 1
              }),
              _cache[14] || (_cache[14] = _createElementVNode$1("span", null, "只搜索不落盘，历史里记录首选来源", -1))
            ]))
          : _createCommentVNode$1("", true)
      ]),
      _createElementVNode$1("div", _hoisted_4$1, [
        _createVNode$1(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          onClick: load
        }, {
          default: _withCtx$1(() => [...(_cache[16] || (_cache[16] = [
            _createTextVNode$1("刷新", -1)
          ]))]),
          _: 1
        }),
        _createVNode$1(_component_v_btn, {
          color: "success",
          variant: "tonal",
          "prepend-icon": "mdi-play",
          disabled: running.value || autoFillAfterScan.value,
          title: autoFillAfterScan.value ? '已开启「扫描时边扫边补」，补齐全由插件自动完成' : '',
          onClick: fillNow
        }, {
          default: _withCtx$1(() => [...(_cache[17] || (_cache[17] = [
            _createTextVNode$1("执行补齐", -1)
          ]))]),
          _: 1
        }, 8, ["disabled", "title"])
      ])
    ]),
    (error.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$1(() => [
            _createTextVNode$1(_toDisplayString$1(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    (message.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
          key: 1,
          type: "info",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$1(() => [
            _createTextVNode$1(_toDisplayString$1(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    (running.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_card, {
          key: 2,
          variant: "flat",
          class: "block"
        }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_v_card_text, null, {
              default: _withCtx$1(() => [
                _createVNode$1(_component_v_progress_linear, {
                  "model-value": percent.value,
                  height: "10",
                  rounded: "",
                  color: "primary"
                }, null, 8, ["model-value"]),
                _createElementVNode$1("div", _hoisted_5$1, _toDisplayString$1(progress.value.current || '') + "（" + _toDisplayString$1(progress.value.done || 0) + " / " + _toDisplayString$1(progress.value.total || 0) + "）", 1)
              ]),
              _: 1
            })
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    _createVNode$1(_component_v_tabs, {
      modelValue: activeTab.value,
      "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((activeTab).value = $event)),
      density: "compact",
      "show-arrows": ""
    }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_v_tab, { value: "queue" }, {
          default: _withCtx$1(() => [
            _createTextVNode$1("队列（" + _toDisplayString$1(pendingQueue.value.length) + "）", 1)
          ]),
          _: 1
        }),
        _createVNode$1(_component_v_tab, { value: "done" }, {
          default: _withCtx$1(() => [
            _createTextVNode$1("已完成（" + _toDisplayString$1(doneQueue.value.length) + "）", 1)
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode$1(_component_v_divider),
    _createVNode$1(_component_v_window, {
      modelValue: activeTab.value,
      "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((activeTab).value = $event)),
      touch: false,
      class: "mt-2"
    }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_v_window_item, { value: "queue" }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_v_alert, {
              type: "info",
              variant: "tonal",
              density: "compact",
              class: "mb-2"
            }, {
              default: _withCtx$1(() => [
                _createTextVNode$1(" 共 " + _toDisplayString$1(pendingQueue.value.length) + " 项 · 等待 " + _toDisplayString$1(counts.value.waiting) + " · 下载中 " + _toDisplayString$1(counts.value.running) + " · 待重试 " + _toDisplayString$1(counts.value.retry) + " · 失败 " + _toDisplayString$1(counts.value.failed) + " · 忽略 " + _toDisplayString$1(counts.value.ignored), 1)
              ]),
              _: 1
            }),
            _createElementVNode$1("div", _hoisted_6$1, [
              _createVNode$1(_component_v_btn, {
                variant: "tonal",
                density: "comfortable",
                "prepend-icon": "mdi-arrow-up-bold",
                loading: acting.value,
                class: "action-btn",
                onClick: _cache[1] || (_cache[1] = $event => (doAction('up')))
              }, {
                default: _withCtx$1(() => [...(_cache[18] || (_cache[18] = [
                  _createTextVNode$1("升级", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode$1(_component_v_btn, {
                variant: "tonal",
                density: "comfortable",
                "prepend-icon": "mdi-arrow-down-bold",
                loading: acting.value,
                class: "action-btn",
                onClick: _cache[2] || (_cache[2] = $event => (doAction('down')))
              }, {
                default: _withCtx$1(() => [...(_cache[19] || (_cache[19] = [
                  _createTextVNode$1("降级", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode$1(_component_v_select, {
                modelValue: filterStatusAction.value,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((filterStatusAction).value = $event)),
                items: STATUS_ACTION_OPTIONS,
                "item-title": "title",
                "item-value": "value",
                density: "comfortable",
                variant: "outlined",
                "hide-details": "",
                placeholder: "选择状态",
                class: "action-select"
              }, null, 8, ["modelValue"]),
              _createVNode$1(_component_v_btn, {
                variant: "tonal",
                density: "comfortable",
                loading: acting.value,
                class: "action-btn",
                onClick: _cache[4] || (_cache[4] = $event => (doAction('status', filterStatusAction.value)))
              }, {
                default: _withCtx$1(() => [...(_cache[20] || (_cache[20] = [
                  _createTextVNode$1("修改状态", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ]),
            _createElementVNode$1("div", _hoisted_7$1, [
              _createVNode$1(_component_v_select, {
                modelValue: filterStatus.value,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((filterStatus).value = $event)),
                items: STATUS_OPTIONS,
                "item-title": "title",
                "item-value": "value",
                density: "comfortable",
                variant: "outlined",
                "hide-details": "",
                placeholder: "状态"
              }, null, 8, ["modelValue"]),
              _createVNode$1(_component_v_select, {
                modelValue: filterKind.value,
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((filterKind).value = $event)),
                items: KIND_OPTIONS,
                "item-title": "title",
                "item-value": "value",
                density: "comfortable",
                variant: "outlined",
                "hide-details": "",
                placeholder: "类型"
              }, null, 8, ["modelValue"]),
              _createVNode$1(_component_v_select, {
                modelValue: filterPriority.value,
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((filterPriority).value = $event)),
                items: PRIORITY_OPTIONS,
                "item-title": "title",
                "item-value": "value",
                density: "comfortable",
                variant: "outlined",
                "hide-details": "",
                placeholder: "优先级"
              }, null, 8, ["modelValue"]),
              _createVNode$1(_component_v_text_field, {
                modelValue: filterKeyword.value,
                "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((filterKeyword).value = $event)),
                density: "comfortable",
                variant: "outlined",
                "hide-details": "",
                placeholder: "输入关键字搜索",
                clearable: ""
              }, null, 8, ["modelValue"])
            ]),
            (loading.value)
              ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
                  key: 0,
                  type: "info",
                  variant: "tonal",
                  density: "compact"
                }, {
                  default: _withCtx$1(() => [...(_cache[21] || (_cache[21] = [
                    _createTextVNode$1("加载中…", -1)
                  ]))]),
                  _: 1
                }))
              : (!visibleQueue.value.length)
                ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
                    key: 1,
                    type: "info",
                    variant: "tonal",
                    density: "compact"
                  }, {
                    default: _withCtx$1(() => [...(_cache[22] || (_cache[22] = [
                      _createTextVNode$1("没有符合条件的条目。", -1)
                    ]))]),
                    _: 1
                  }))
                : (_openBlock$1(), _createElementBlock$1("div", _hoisted_8$1, [
                    _createVNode$1(_component_v_table, {
                      density: "compact",
                      class: "queue-table"
                    }, {
                      default: _withCtx$1(() => [
                        _createElementVNode$1("thead", null, [
                          _createElementVNode$1("tr", null, [
                            _createElementVNode$1("th", _hoisted_9$1, [
                              _createVNode$1(_component_v_checkbox_btn, {
                                "model-value": allVisibleSelected.value,
                                indeterminate: someVisibleSelected.value,
                                "hide-details": "",
                                density: "compact",
                                "onUpdate:modelValue": toggleAll
                              }, null, 8, ["model-value", "indeterminate"])
                            ]),
                            _cache[23] || (_cache[23] = _createElementVNode$1("th", { class: "col-shrink" }, "状态", -1)),
                            _cache[24] || (_cache[24] = _createElementVNode$1("th", { class: "col-shrink" }, "类型", -1)),
                            _cache[25] || (_cache[25] = _createElementVNode$1("th", { class: "col-name" }, "名称", -1)),
                            _cache[26] || (_cache[26] = _createElementVNode$1("th", { class: "col-shrink" }, "优先级", -1)),
                            _cache[27] || (_cache[27] = _createElementVNode$1("th", { class: "col-shrink" }, "创建时间", -1)),
                            _cache[28] || (_cache[28] = _createElementVNode$1("th", { class: "col-shrink" }, "更新时间", -1)),
                            _cache[29] || (_cache[29] = _createElementVNode$1("th", { class: "col-error" }, "错误信息", -1)),
                            _cache[30] || (_cache[30] = _createElementVNode$1("th", { class: "col-shrink" }, "下载次数", -1)),
                            _cache[31] || (_cache[31] = _createElementVNode$1("th", { class: "col-shrink" }, "重试次数", -1)),
                            _cache[32] || (_cache[32] = _createElementVNode$1("th", { class: "col-shrink" }, "操作", -1))
                          ])
                        ]),
                        _createElementVNode$1("tbody", null, [
                          (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(visibleQueue.value, (item) => {
                            return (_openBlock$1(), _createElementBlock$1("tr", {
                              key: item.path
                            }, [
                              _createElementVNode$1("td", _hoisted_10$1, [
                                _createVNode$1(_component_v_checkbox_btn, {
                                  "model-value": selectedPaths.value.includes(item.path),
                                  "hide-details": "",
                                  density: "compact",
                                  "onUpdate:modelValue": $event => (toggleRow(item))
                                }, null, 8, ["model-value", "onUpdate:modelValue"])
                              ]),
                              _createElementVNode$1("td", _hoisted_11$1, [
                                _createVNode$1(_component_v_chip, {
                                  size: "x-small",
                                  color: STATUS_COLOR[item.status] || 'default',
                                  variant: "flat"
                                }, {
                                  default: _withCtx$1(() => [
                                    _createTextVNode$1(_toDisplayString$1(item.status_text), 1)
                                  ]),
                                  _: 2
                                }, 1032, ["color"])
                              ]),
                              _createElementVNode$1("td", _hoisted_12$1, _toDisplayString$1(Number(item.season || 0) > 0 ? '电视剧' : '电影'), 1),
                              _createElementVNode$1("td", _hoisted_13$1, [
                                _createElementVNode$1("div", null, _toDisplayString$1(item.title), 1),
                                _createElementVNode$1("div", _hoisted_14$1, _toDisplayString$1(item.name), 1)
                              ]),
                              _createElementVNode$1("td", _hoisted_15, _toDisplayString$1(item.priority), 1),
                              _createElementVNode$1("td", _hoisted_16, _toDisplayString$1(fmtTime(item.created_at)), 1),
                              _createElementVNode$1("td", _hoisted_17, _toDisplayString$1(fmtTime(item.updated_at)), 1),
                              _createElementVNode$1("td", _hoisted_18, _toDisplayString$1(item.error || '—'), 1),
                              _createElementVNode$1("td", _hoisted_19, _toDisplayString$1(item.downloads || 0), 1),
                              _createElementVNode$1("td", _hoisted_20, _toDisplayString$1(item.retries || 0), 1),
                              _createElementVNode$1("td", _hoisted_21, [
                                _createVNode$1(_component_v_btn, {
                                  size: "x-small",
                                  variant: "text",
                                  onClick: $event => (openTask(item))
                                }, {
                                  default: _withCtx$1(() => [...(_cache[33] || (_cache[33] = [
                                    _createTextVNode$1("详情", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["onClick"])
                              ])
                            ]))
                          }), 128))
                        ])
                      ]),
                      _: 1
                    })
                  ]))
          ]),
          _: 1
        }),
        _createVNode$1(_component_v_window_item, { value: "done" }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_v_alert, {
              type: "info",
              variant: "tonal",
              density: "compact",
              class: "mb-2"
            }, {
              default: _withCtx$1(() => [
                _createTextVNode$1(" 共 " + _toDisplayString$1(doneQueue.value.length) + " 项 · 全部补齐成功，可在此查看结果与详情 ", 1)
              ]),
              _: 1
            }),
            _createVNode$1(_component_v_text_field, {
              modelValue: filterKeyword.value,
              "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((filterKeyword).value = $event)),
              density: "compact",
              variant: "outlined",
              "hide-details": "",
              placeholder: "输入关键字搜索",
              class: "mb-2",
              clearable: ""
            }, null, 8, ["modelValue"]),
            (loading.value)
              ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
                  key: 0,
                  type: "info",
                  variant: "tonal",
                  density: "compact"
                }, {
                  default: _withCtx$1(() => [...(_cache[34] || (_cache[34] = [
                    _createTextVNode$1("加载中…", -1)
                  ]))]),
                  _: 1
                }))
              : (!visibleDone.value.length)
                ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
                    key: 1,
                    type: "info",
                    variant: "tonal",
                    density: "compact"
                  }, {
                    default: _withCtx$1(() => [...(_cache[35] || (_cache[35] = [
                      _createTextVNode$1("暂无已完成的任务。", -1)
                    ]))]),
                    _: 1
                  }))
                : (_openBlock$1(), _createElementBlock$1("div", _hoisted_22, [
                    _createVNode$1(_component_v_table, {
                      density: "compact",
                      class: "queue-table"
                    }, {
                      default: _withCtx$1(() => [
                        _cache[38] || (_cache[38] = _createElementVNode$1("thead", null, [
                          _createElementVNode$1("tr", null, [
                            _createElementVNode$1("th", { class: "col-shrink" }, "类型"),
                            _createElementVNode$1("th", { class: "col-name" }, "名称"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "优先级"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "创建时间"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "完成时间"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "来源"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "下载次数"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "AI"),
                            _createElementVNode$1("th", { class: "col-shrink" }, "操作")
                          ])
                        ], -1)),
                        _createElementVNode$1("tbody", null, [
                          (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(visibleDone.value, (item) => {
                            return (_openBlock$1(), _createElementBlock$1("tr", {
                              key: 'd-' + item.path
                            }, [
                              _createElementVNode$1("td", _hoisted_23, _toDisplayString$1(Number(item.season || 0) > 0 ? '电视剧' : '电影'), 1),
                              _createElementVNode$1("td", _hoisted_24, [
                                _createElementVNode$1("div", null, _toDisplayString$1(item.title), 1),
                                _createElementVNode$1("div", _hoisted_25, _toDisplayString$1(item.name), 1)
                              ]),
                              _createElementVNode$1("td", _hoisted_26, _toDisplayString$1(item.priority), 1),
                              _createElementVNode$1("td", _hoisted_27, _toDisplayString$1(fmtTime(item.created_at)), 1),
                              _createElementVNode$1("td", _hoisted_28, _toDisplayString$1(fmtTime(item.updated_at)), 1),
                              _createElementVNode$1("td", _hoisted_29, _toDisplayString$1(item.provider || '—'), 1),
                              _createElementVNode$1("td", _hoisted_30, _toDisplayString$1(item.downloads || 0), 1),
                              _createElementVNode$1("td", _hoisted_31, [
                                (item.ai)
                                  ? (_openBlock$1(), _createBlock$1(_component_v_chip, {
                                      key: 0,
                                      size: "x-small",
                                      variant: "tonal",
                                      color: "success",
                                      "prepend-icon": "mdi-robot-outline"
                                    }, {
                                      default: _withCtx$1(() => [...(_cache[36] || (_cache[36] = [
                                        _createTextVNode$1("AI", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : (_openBlock$1(), _createElementBlock$1("span", _hoisted_32, "—"))
                              ]),
                              _createElementVNode$1("td", _hoisted_33, [
                                _createVNode$1(_component_v_btn, {
                                  size: "x-small",
                                  variant: "text",
                                  onClick: $event => (openTask(item))
                                }, {
                                  default: _withCtx$1(() => [...(_cache[37] || (_cache[37] = [
                                    _createTextVNode$1("详情", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["onClick"])
                              ])
                            ]))
                          }), 128))
                        ])
                      ]),
                      _: 1
                    })
                  ]))
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode$1(_component_v_dialog, {
      modelValue: taskDialog.value,
      "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((taskDialog).value = $event)),
      "max-width": "720",
      scrollable: ""
    }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_v_card, null, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_v_card_title, { class: "detail-title" }, {
              default: _withCtx$1(() => [
                _cache[39] || (_cache[39] = _createTextVNode$1(" 任务详情 ", -1)),
                _createVNode$1(_component_v_spacer),
                _createVNode$1(_component_v_btn, {
                  icon: "mdi-close",
                  variant: "text",
                  onClick: _cache[11] || (_cache[11] = $event => (taskDialog.value = false))
                })
              ]),
              _: 1
            }),
            _createVNode$1(_component_v_card_text, null, {
              default: _withCtx$1(() => [
                (taskLoading.value)
                  ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_34, "加载中…"))
                  : (taskDetail.value)
                    ? (_openBlock$1(), _createElementBlock$1(_Fragment$1, { key: 1 }, [
                        _createElementVNode$1("div", _hoisted_35, [
                          _createElementVNode$1("div", _hoisted_36, [
                            _cache[40] || (_cache[40] = _createElementVNode$1("span", null, "状态", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.status_text || '—'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_37, [
                            _cache[41] || (_cache[41] = _createElementVNode$1("span", null, "类型", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(Number(taskDetail.value.season || 0) > 0 ? '电视剧' : '电影'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_38, [
                            _cache[42] || (_cache[42] = _createElementVNode$1("span", null, "名称", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.name || '—'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_39, [
                            _cache[43] || (_cache[43] = _createElementVNode$1("span", null, "路径", -1)),
                            _createElementVNode$1("b", _hoisted_40, _toDisplayString$1(taskDetail.value.path || '—'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_41, [
                            _cache[44] || (_cache[44] = _createElementVNode$1("span", null, "分类", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.category || '—'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_42, [
                            _cache[45] || (_cache[45] = _createElementVNode$1("span", null, "优先级", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.priority), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_43, [
                            _cache[46] || (_cache[46] = _createElementVNode$1("span", null, "任务创建时间", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(fmtTime(taskDetail.value.created_at)), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_44, [
                            _cache[47] || (_cache[47] = _createElementVNode$1("span", null, "更新时间", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(fmtTime(taskDetail.value.updated_at)), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_45, [
                            _cache[48] || (_cache[48] = _createElementVNode$1("span", null, "最近尝试", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(fmtTime(taskDetail.value.last_attempt)), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_46, [
                            _cache[49] || (_cache[49] = _createElementVNode$1("span", null, "错误信息", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.error || '—'), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_47, [
                            _cache[50] || (_cache[50] = _createElementVNode$1("span", null, "下载次数", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.downloads || 0), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_48, [
                            _cache[51] || (_cache[51] = _createElementVNode$1("span", null, "重试次数", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.retries || 0), 1)
                          ]),
                          _createElementVNode$1("div", _hoisted_49, [
                            _cache[52] || (_cache[52] = _createElementVNode$1("span", null, "最近结果", -1)),
                            _createElementVNode$1("b", null, _toDisplayString$1(taskDetail.value.last_result || '—'), 1)
                          ])
                        ]),
                        _createElementVNode$1("div", _hoisted_50, [
                          _cache[53] || (_cache[53] = _createElementVNode$1("div", { class: "detail-logs__title" }, "任务日志", -1)),
                          (!(taskDetail.value.logs || []).length)
                            ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_51, "暂无日志"))
                            : _createCommentVNode$1("", true),
                          (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(taskDetail.value.logs, (log, index) => {
                            return (_openBlock$1(), _createElementBlock$1("div", {
                              key: index,
                              class: _normalizeClass$1(["log-line", { error: log.level === 'ERROR' }])
                            }, [
                              _createElementVNode$1("span", _hoisted_52, "[" + _toDisplayString$1(log.at) + "]", 1),
                              _createElementVNode$1("span", _hoisted_53, "[" + _toDisplayString$1(log.level) + "]", 1),
                              _createElementVNode$1("span", _hoisted_54, _toDisplayString$1(log.message), 1)
                            ], 2))
                          }), 128))
                        ])
                      ], 64))
                    : _createCommentVNode$1("", true)
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"])
  ]))
}
}

};
const QueuePane = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-af22259c"]]);

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,mergeProps:_mergeProps,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = { class: "sgf-page" };
const _hoisted_2 = { class: "sgf-header" };
const _hoisted_3 = { class: "sgf-identity" };
const _hoisted_4 = { class: "sgf-header-actions" };
const _hoisted_5 = { class: "sgf-mobile-selected" };
const _hoisted_6 = { class: "sgf-layout" };
const _hoisted_7 = { class: "sgf-rail" };
const _hoisted_8 = { class: "sgf-rail-list" };
const _hoisted_9 = ["aria-pressed", "onClick"];
const _hoisted_10 = {
  key: 0,
  class: "sgf-badge"
};
const _hoisted_11 = { class: "sgf-rail-foot" };
const _hoisted_12 = { class: "sgf-foot-value" };
const _hoisted_13 = { class: "sgf-foot-value" };
const _hoisted_14 = { class: "sgf-workspace" };

const {computed,onMounted,onUnmounted,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'AppPage',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
  navKey: { type: String, default: 'main' },
},
  setup(__props) {

/**
 * 插件侧栏入口：左侧为分区导航（桌面），移动端折叠为顶部下拉。
 */
const props = __props;

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'media', title: '媒体库', icon: 'mdi-movie-open-outline' },
  { key: 'queue', title: '下载队列', icon: 'mdi-download-network-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
];

const active = ref('overview');
const overview = ref({});
const loaded = ref(false);

const gaps = computed(() => overview.value.gaps || 0);
const total = computed(() => overview.value.total || 0);
const runningText = computed(() => {
  const progress = overview.value.progress || {};
  return progress.running ? (progress.kind === 'scan' ? '扫描中' : '补齐中') : '空闲'
});
// 最近检查时间：与「原盘封装」一致，取最近一次扫描完成时间
const lastCheck = computed(() => {
  const value = (overview.value.meta || {}).last_scan_at;
  if (!value) return '尚未扫描'
  return String(value).replace('T', ' ')
});

// 轮询定时器：运行中每 3 秒刷新一次总览，空闲时停掉
let timer = null;

async function loadOverview() {
  try {
    overview.value = (await getOverview()) || {};
  } catch (err) {
    // 读取失败时保留旧数据，避免侧栏状态闪烁
  } finally {
    loaded.value = true;
  }
  if (overview.value.progress && overview.value.progress.running) startPolling();
  else stopPolling();
}

// 启动轮询：任务在跑时持续刷新「运行状态」
function startPolling() {
  if (timer) return
  timer = window.setInterval(loadOverview, 3000);
}

// 停止轮询
function stopPolling() {
  if (timer) {
    window.clearInterval(timer);
    timer = null;
  }
}

onMounted(() => {
  // 在挂载后才接触宿主注入的客户端，避免 setup 阶段访问异常属性
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api);
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  loadOverview();
});

onUnmounted(stopPolling);

return (_ctx, _cache) => {
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_list_item = _resolveComponent("v-list-item");
  const _component_v_select = _resolveComponent("v-select");

  return (_openBlock(), _createBlock(PluginBoundary, null, {
    default: _withCtx(() => [
      _createElementVNode("div", _hoisted_1, [
        _createElementVNode("header", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _createVNode(_component_v_icon, {
              icon: "mdi-subtitles-outline",
              color: "primary",
              size: "28"
            }),
            _cache[1] || (_cache[1] = _createElementVNode("div", null, [
              _createElementVNode("h1", null, "字幕补齐"),
              _createElementVNode("p", null, "按目录扫描媒体库，判定缺中文字幕的视频，从MP站点与第三方字幕源补齐")
            ], -1))
          ]),
          _createElementVNode("div", _hoisted_4, [
            (loaded.value)
              ? (_openBlock(), _createBlock(_component_v_chip, {
                  key: 0,
                  size: "small",
                  variant: "tonal"
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(runningText.value), 1)
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true),
            (loaded.value)
              ? (_openBlock(), _createBlock(_component_v_chip, {
                  key: 1,
                  size: "small",
                  variant: "tonal"
                }, {
                  default: _withCtx(() => [
                    _createTextVNode("缺口 " + _toDisplayString(gaps.value) + " / " + _toDisplayString(total.value), 1)
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true)
          ])
        ]),
        _createVNode(_component_v_select, {
          class: "sgf-mobile-select",
          "model-value": active.value,
          items: SECTIONS,
          "item-title": "title",
          "item-value": "key",
          placeholder: "选择分区",
          "hide-details": "",
          "onUpdate:modelValue": _cache[0] || (_cache[0] = (value) => (active.value = value))
        }, {
          item: _withCtx(({ props: itemProps, item }) => [
            _createVNode(_component_v_list_item, _mergeProps(itemProps, {
              "prepend-icon": item.raw.icon
            }), null, 16, ["prepend-icon"])
          ]),
          selection: _withCtx(({ item }) => [
            _createElementVNode("span", _hoisted_5, _toDisplayString(item.raw.title), 1)
          ]),
          _: 1
        }, 8, ["model-value"]),
        _createElementVNode("div", _hoisted_6, [
          _createElementVNode("aside", _hoisted_7, [
            _cache[4] || (_cache[4] = _createElementVNode("div", { class: "sgf-rail-head" }, [
              _createElementVNode("span", { class: "text-subtitle-2" }, "分区")
            ], -1)),
            _createElementVNode("div", _hoisted_8, [
              (_openBlock(), _createElementBlock(_Fragment, null, _renderList(SECTIONS, (section) => {
                return _createElementVNode("button", {
                  key: section.key,
                  type: "button",
                  class: _normalizeClass(["sgf-rail-item", { 'sgf-rail-item--active': section.key === active.value }]),
                  "aria-pressed": section.key === active.value,
                  onClick: $event => (active.value = section.key)
                }, [
                  _createVNode(_component_v_icon, {
                    icon: section.icon,
                    size: "20"
                  }, null, 8, ["icon"]),
                  _createElementVNode("span", null, _toDisplayString(section.title), 1),
                  (section.key === 'media' && gaps.value)
                    ? (_openBlock(), _createElementBlock("span", _hoisted_10, _toDisplayString(gaps.value), 1))
                    : _createCommentVNode("", true)
                ], 10, _hoisted_9)
              }), 64))
            ]),
            _createElementVNode("div", _hoisted_11, [
              _cache[2] || (_cache[2] = _createElementVNode("div", { class: "sgf-foot-label" }, "最近检查", -1)),
              _createElementVNode("div", _hoisted_12, _toDisplayString(lastCheck.value), 1),
              _cache[3] || (_cache[3] = _createElementVNode("div", { class: "sgf-foot-label mt-1" }, "运行状态", -1)),
              _createElementVNode("div", _hoisted_13, _toDisplayString(runningText.value), 1)
            ])
          ]),
          _createElementVNode("main", _hoisted_14, [
            (active.value === 'overview')
              ? (_openBlock(), _createBlock(OverviewPane, {
                  key: 0,
                  api: __props.api,
                  "plugin-id": __props.pluginId,
                  onRefresh: loadOverview
                }, null, 8, ["api", "plugin-id"]))
              : (active.value === 'media')
                ? (_openBlock(), _createBlock(MediaPane, {
                    key: 1,
                    api: __props.api,
                    "plugin-id": __props.pluginId
                  }, null, 8, ["api", "plugin-id"]))
                : (active.value === 'queue')
                  ? (_openBlock(), _createBlock(QueuePane, {
                      key: 2,
                      api: __props.api,
                      "plugin-id": __props.pluginId
                    }, null, 8, ["api", "plugin-id"]))
                  : (_openBlock(), _createBlock(SettingsPane, {
                      key: 3,
                      api: __props.api,
                      "plugin-id": __props.pluginId
                    }, null, 8, ["api", "plugin-id"]))
          ])
        ])
      ])
    ]),
    _: 1
  }))
}
}

};
const AppPage = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-0cd7451a"]]);

export { AppPage as default };
