import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, b as loadPageData, r as rescan, c as clean, d as reviewConvert, e as reviewSkip, f as reviewChoose, s as setApi, g as loadConfig, l as loadOptions, a as loadMkvToolnix, i as installMkvToolnix, h as saveConfig } from './api-ZcQOWnDZ.js';

/**
 * 错误边界：插件内部渲染出错时只在自己区域内提示，绝不冒泡到宿主前端。
 *
 * 宿主前端把插件组件当作普通组件挂载，插件抛出未捕获异常时整个 Vue 应用会卸载，
 * 表现为页面跳回登录界面。这一层负责兜住，并把崩溃现场写进 sessionStorage，
 * 这样即使页面被踢走，下次打开也能看到上次崩溃的原因。
 */
const {defineComponent,onErrorCaptured,onMounted: onMounted$6,ref: ref$6} = await importShared('vue');


const STORAGE_KEY = 'mdl.lastError';
const failure = ref$6(null);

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

const _sfc_main$6 = defineComponent({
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

    onMounted$6(() => {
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

const {toDisplayString:_toDisplayString$6,createElementVNode:_createElementVNode$6,openBlock:_openBlock$6,createElementBlock:_createElementBlock$6,createCommentVNode:_createCommentVNode$6,createTextVNode:_createTextVNode$5,resolveComponent:_resolveComponent$6,withCtx:_withCtx$6,createVNode:_createVNode$6,renderSlot:_renderSlot} = await importShared('vue');


const _hoisted_1$6 = {
  key: 0,
  class: "mdl-fallback"
};
const _hoisted_2$6 = { class: "mdl-fallback__message" };
const _hoisted_3$6 = { class: "mdl-fallback__hint" };
const _hoisted_4$6 = {
  key: 0,
  class: "mdl-fallback__stack"
};
const _hoisted_5$6 = { class: "mdl-fallback__actions" };

function _sfc_render(_ctx, _cache, $props, $setup, $data, $options) {
  const _component_v_btn = _resolveComponent$6("v-btn");
  const _component_v_alert = _resolveComponent$6("v-alert");

  return (_ctx.failure)
    ? (_openBlock$6(), _createElementBlock$6("div", _hoisted_1$6, [
        _createVNode$6(_component_v_alert, {
          type: "error",
          variant: "tonal"
        }, {
          default: _withCtx$6(() => [
            _cache[2] || (_cache[2] = _createTextVNode$5(" 重复清理页面渲染出错，已隔离，不影响其它页面。 ", -1)),
            _createElementVNode$6("div", _hoisted_2$6, _toDisplayString$6(_ctx.failure.message), 1),
            _createElementVNode$6("div", _hoisted_3$6, _toDisplayString$6(_ctx.hintOf(_ctx.failure.message)), 1),
            (_ctx.failure.stack)
              ? (_openBlock$6(), _createElementBlock$6("pre", _hoisted_4$6, _toDisplayString$6(_ctx.failure.stack), 1))
              : _createCommentVNode$6("", true),
            _createElementVNode$6("div", _hoisted_5$6, [
              _createVNode$6(_component_v_btn, {
                size: "small",
                variant: "tonal",
                onClick: _ctx.reset
              }, {
                default: _withCtx$6(() => [...(_cache[0] || (_cache[0] = [
                  _createTextVNode$5("重试", -1)
                ]))]),
                _: 1
              }, 8, ["onClick"]),
              _createVNode$6(_component_v_btn, {
                size: "small",
                variant: "text",
                onClick: _ctx.reload
              }, {
                default: _withCtx$6(() => [...(_cache[1] || (_cache[1] = [
                  _createTextVNode$5("刷新页面", -1)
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
const PluginBoundary = /*#__PURE__*/_export_sfc(_sfc_main$6, [['render',_sfc_render],['__scopeId',"data-v-823097b1"]]);

const {createElementVNode:_createElementVNode$5,createTextVNode:_createTextVNode$4,resolveComponent:_resolveComponent$5,withCtx:_withCtx$5,createVNode:_createVNode$5,toDisplayString:_toDisplayString$5,openBlock:_openBlock$5,createBlock:_createBlock$5,createCommentVNode:_createCommentVNode$5,createElementBlock:_createElementBlock$5} = await importShared('vue');


const _hoisted_1$5 = { class: "pane" };
const _hoisted_2$5 = { class: "pane-head" };
const _hoisted_3$5 = { class: "pane-actions" };
const _hoisted_4$5 = { class: "progress-row" };
const _hoisted_5$5 = { class: "progress-head" };
const _hoisted_6$5 = { class: "progress-label" };
const _hoisted_7$5 = { class: "progress-percent" };
const _hoisted_8$5 = { class: "progress-text" };
const _hoisted_9$5 = { class: "stat-grid" };
const _hoisted_10$5 = { class: "stat-value" };
const _hoisted_11$4 = { class: "stat-value" };
const _hoisted_12$4 = { class: "stat-hint" };
const _hoisted_13$4 = { class: "stat-value stat-value--sm" };
const _hoisted_14$4 = { class: "stat-hint" };
const _hoisted_15$3 = { class: "stat-value" };
const _hoisted_16$3 = { class: "stat-hint" };
const _hoisted_17$3 = { class: "kv" };
const _hoisted_18$3 = { class: "kv" };
const _hoisted_19$3 = { class: "kv" };
const _hoisted_20$3 = { class: "kv" };
const _hoisted_21$3 = { class: "kv" };

const {computed: computed$5,onBeforeUnmount,onMounted: onMounted$5,ref: ref$5} = await importShared('vue');


const _sfc_main$5 = {
  __name: 'OverviewPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
},
  emits: ['refresh', 'goto'],
  setup(__props, { emit: __emit }) {

/**
 * 总览：最近检查、进度、清理概况与快捷入口。
 */
const props = __props;

const emit = __emit;

const localData = ref$5(props.data || {});
const loading = ref$5(false);
const scanning = ref$5(false);
const error = ref$5('');
const message = ref$5('');
let timer = null;

const report = computed$5(() => (localData.value && localData.value.report) || {});
const pending = computed$5(() => (localData.value && localData.value.pending) || []);
const review = computed$5(() => (localData.value && localData.value.review) || []);
const reviewExtra = computed$5(() => (localData.value && localData.value.review_extra) || []);
const progress = computed$5(() => (localData.value && localData.value.progress) || {});
const summary = computed$5(() => {
  const r = report.value || {};
  return {
    time: r.time || '暂无记录',
    mode: (localData.value && localData.value.clean_mode) === 'manual' ? '手动清理' : '自动清理',
    mappings: (localData.value && localData.value.mapping_count) || 0,
    checked: r.entry_count || 0,
    duplicates: r.duplicate_count || 0,
    cleaned: r.cleaned_count || 0,
    handled: r.handled_count || 0,
    pending: pending.value.length,
    review: review.value.length,
  }
});

const progressText = computed$5(() => {
  const p = progress.value || {};
  return p.current || (p.running ? '正在扫描…' : '空闲')
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    localData.value = (await loadPageData()) || {};
  } catch (err) {
    error.value = '读取检查结果失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

async function doScan() {
  scanning.value = true;
  error.value = '';
  message.value = '';
  try {
    const data = await rescan();
    message.value = (data && data.message) || '已提交扫描任务';
    startPolling();
  } catch (err) {
    error.value = '提交扫描失败：' + (err && err.message ? err.message : err);
  } finally {
    scanning.value = false;
  }
}

function startPolling() {
  stopPolling();
  timer = window.setInterval(async () => {
    try {
      const data = await loadPageData();
      localData.value = data || {};
      if (!(data && data.progress && data.progress.running)) {
        stopPolling();
      }
    } catch (err) {
      stopPolling();
    }
  }, 3000);
}

function stopPolling() {
  if (timer) {
    window.clearInterval(timer);
    timer = null;
  }
}

onMounted$5(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data;
  else await load();
  if (progress.value && progress.value.running) startPolling();
});

onBeforeUnmount(() => stopPolling());

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$5("v-btn");
  const _component_v_alert = _resolveComponent$5("v-alert");
  const _component_v_card_title = _resolveComponent$5("v-card-title");
  const _component_v_progress_linear = _resolveComponent$5("v-progress-linear");
  const _component_v_card_text = _resolveComponent$5("v-card-text");
  const _component_v_card = _resolveComponent$5("v-card");

  return (_openBlock$5(), _createElementBlock$5("section", _hoisted_1$5, [
    _createElementVNode$5("div", _hoisted_2$5, [
      _cache[4] || (_cache[4] = _createElementVNode$5("div", null, [
        _createElementVNode$5("h2", null, "总览"),
        _createElementVNode$5("p", null, "同一部电影同时存在多个版本时，按规则组保留优先级最高的版本")
      ], -1)),
      _createElementVNode$5("div", _hoisted_3$5, [
        _createVNode$5(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$5(() => [...(_cache[2] || (_cache[2] = [
            _createTextVNode$4("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$5(_component_v_btn, {
          color: "primary",
          variant: "tonal",
          "prepend-icon": "mdi-radar",
          loading: scanning.value,
          disabled: progress.value.running,
          onClick: doScan
        }, {
          default: _withCtx$5(() => [...(_cache[3] || (_cache[3] = [
            _createTextVNode$4(" 立即扫描 ", -1)
          ]))]),
          _: 1
        }, 8, ["loading", "disabled"])
      ])
    ]),
    (error.value)
      ? (_openBlock$5(), _createBlock$5(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$5(() => [
            _createTextVNode$4(_toDisplayString$5(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$5("", true),
    (message.value)
      ? (_openBlock$5(), _createBlock$5(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$5(() => [
            _createTextVNode$4(_toDisplayString$5(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$5("", true),
    (progress.value.running)
      ? (_openBlock$5(), _createBlock$5(_component_v_card, {
          key: 2,
          variant: "tonal",
          class: "block"
        }, {
          default: _withCtx$5(() => [
            _createVNode$5(_component_v_card_title, { class: "block-title" }, {
              default: _withCtx$5(() => [...(_cache[5] || (_cache[5] = [
                _createTextVNode$4("当前任务", -1)
              ]))]),
              _: 1
            }),
            _createVNode$5(_component_v_card_text, null, {
              default: _withCtx$5(() => [
                _createElementVNode$5("div", _hoisted_4$5, [
                  _createElementVNode$5("div", _hoisted_5$5, [
                    _createElementVNode$5("span", _hoisted_6$5, "正在扫描：" + _toDisplayString$5(progressText.value), 1),
                    _createElementVNode$5("span", _hoisted_7$5, _toDisplayString$5(progress.value.percent || 0) + "%", 1)
                  ]),
                  _createVNode$5(_component_v_progress_linear, {
                    "model-value": progress.value.percent || 0,
                    indeterminate: !progress.value.total,
                    height: "10",
                    rounded: "",
                    color: "primary"
                  }, null, 8, ["model-value", "indeterminate"]),
                  _createElementVNode$5("div", _hoisted_8$5, _toDisplayString$5(progress.value.done || 0) + " / " + _toDisplayString$5(progress.value.total || '…'), 1)
                ])
              ]),
              _: 1
            })
          ]),
          _: 1
        }))
      : _createCommentVNode$5("", true),
    _createElementVNode$5("div", _hoisted_9$5, [
      _createVNode$5(_component_v_card, {
        variant: "flat",
        class: "stat-card",
        onClick: _cache[0] || (_cache[0] = $event => (emit('goto', 'pending')))
      }, {
        default: _withCtx$5(() => [
          _cache[6] || (_cache[6] = _createElementVNode$5("div", { class: "stat-label" }, "待清理", -1)),
          _createElementVNode$5("div", _hoisted_10$5, _toDisplayString$5(summary.value.pending), 1),
          _cache[7] || (_cache[7] = _createElementVNode$5("div", { class: "stat-hint" }, "手动清理模式下需确认后删除", -1))
        ]),
        _: 1
      }),
      _createVNode$5(_component_v_card, {
        variant: "flat",
        class: "stat-card",
        onClick: _cache[1] || (_cache[1] = $event => (emit('goto', 'review')))
      }, {
        default: _withCtx$5(() => [
          _cache[8] || (_cache[8] = _createElementVNode$5("div", { class: "stat-label" }, "待人工对比", -1)),
          _createElementVNode$5("div", _hoisted_11$4, _toDisplayString$5(summary.value.review), 1),
          _createElementVNode$5("div", _hoisted_12$4, _toDisplayString$5(reviewExtra.value.length) + " 部由待清理转入", 1)
        ]),
        _: 1
      }),
      _createVNode$5(_component_v_card, {
        variant: "flat",
        class: "stat-card"
      }, {
        default: _withCtx$5(() => [
          _cache[9] || (_cache[9] = _createElementVNode$5("div", { class: "stat-label" }, "最近检查", -1)),
          _createElementVNode$5("div", _hoisted_13$4, _toDisplayString$5(summary.value.time), 1),
          _createElementVNode$5("div", _hoisted_14$4, _toDisplayString$5(summary.value.mode) + " · " + _toDisplayString$5(summary.value.mappings) + " 组映射", 1)
        ]),
        _: 1
      }),
      _createVNode$5(_component_v_card, {
        variant: "flat",
        class: "stat-card"
      }, {
        default: _withCtx$5(() => [
          _cache[10] || (_cache[10] = _createElementVNode$5("div", { class: "stat-label" }, "检查电影目录", -1)),
          _createElementVNode$5("div", _hoisted_15$3, _toDisplayString$5(summary.value.checked), 1),
          _createElementVNode$5("div", _hoisted_16$3, "重复 " + _toDisplayString$5(summary.value.duplicates) + " · 已处理 " + _toDisplayString$5(summary.value.handled), 1)
        ]),
        _: 1
      })
    ]),
    _createVNode$5(_component_v_card, {
      variant: "flat",
      class: "block"
    }, {
      default: _withCtx$5(() => [
        _createVNode$5(_component_v_card_title, { class: "block-title" }, {
          default: _withCtx$5(() => [...(_cache[11] || (_cache[11] = [
            _createTextVNode$4("清理概况", -1)
          ]))]),
          _: 1
        }),
        _createVNode$5(_component_v_card_text, null, {
          default: _withCtx$5(() => [
            _createElementVNode$5("div", _hoisted_17$3, [
              _cache[12] || (_cache[12] = _createElementVNode$5("span", null, "清理模式", -1)),
              _createElementVNode$5("strong", null, _toDisplayString$5(summary.value.mode), 1)
            ]),
            _createElementVNode$5("div", _hoisted_18$3, [
              _cache[13] || (_cache[13] = _createElementVNode$5("span", null, "映射组", -1)),
              _createElementVNode$5("strong", null, _toDisplayString$5(summary.value.mappings) + " 组", 1)
            ]),
            _createElementVNode$5("div", _hoisted_19$3, [
              _cache[14] || (_cache[14] = _createElementVNode$5("span", null, "重复条目", -1)),
              _createElementVNode$5("strong", null, _toDisplayString$5(summary.value.duplicates), 1)
            ]),
            _createElementVNode$5("div", _hoisted_20$3, [
              _cache[15] || (_cache[15] = _createElementVNode$5("span", null, "历史已清理", -1)),
              _createElementVNode$5("strong", null, _toDisplayString$5(summary.value.cleaned) + " 部", 1)
            ]),
            _createElementVNode$5("div", _hoisted_21$3, [
              _cache[16] || (_cache[16] = _createElementVNode$5("span", null, "本次已处理", -1)),
              _createElementVNode$5("strong", null, _toDisplayString$5(summary.value.handled), 1)
            ])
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
const OverviewPane = /*#__PURE__*/_export_sfc(_sfc_main$5, [['__scopeId',"data-v-821504ee"]]);

const {createElementVNode:_createElementVNode$4,createTextVNode:_createTextVNode$3,resolveComponent:_resolveComponent$4,withCtx:_withCtx$4,createVNode:_createVNode$4,toDisplayString:_toDisplayString$4,openBlock:_openBlock$4,createBlock:_createBlock$4,createCommentVNode:_createCommentVNode$4,createElementBlock:_createElementBlock$4,renderList:_renderList$4,Fragment:_Fragment$4,normalizeClass:_normalizeClass$3,withModifiers:_withModifiers$1,withKeys:_withKeys$2} = await importShared('vue');


const _hoisted_1$4 = { class: "pane" };
const _hoisted_2$4 = { class: "pane-head" };
const _hoisted_3$4 = { class: "pane-actions" };
const _hoisted_4$4 = {
  key: 2,
  class: "bulk-bar"
};
const _hoisted_5$4 = { class: "bulk-text" };
const _hoisted_6$4 = { class: "bulk-actions" };
const _hoisted_7$4 = {
  key: 3,
  class: "filter-bar"
};
const _hoisted_8$4 = {
  key: 4,
  class: "bulk-note"
};
const _hoisted_9$4 = {
  key: 5,
  class: "empty-state"
};
const _hoisted_10$4 = {
  key: 6,
  class: "empty-state"
};
const _hoisted_11$3 = {
  key: 7,
  class: "empty-state"
};
const _hoisted_12$3 = {
  key: 8,
  class: "poster-grid"
};
const _hoisted_13$3 = ["onClick", "onKeyup"];
const _hoisted_14$3 = ["src", "alt"];
const _hoisted_15$2 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_16$2 = ["onClick"];
const _hoisted_17$2 = { class: "poster-meta" };
const _hoisted_18$2 = ["title"];
const _hoisted_19$2 = ["title"];
const _hoisted_20$2 = { class: "detail-row" };
const _hoisted_21$2 = {
  key: 0,
  class: "detail-row"
};
const _hoisted_22$1 = { class: "text-error" };
const _hoisted_23$1 = { class: "detail-row" };
const _hoisted_24$1 = { class: "detail-row" };
const _hoisted_25$1 = { class: "detail-row" };
const _hoisted_26$1 = { class: "detail-row" };
const _hoisted_27$1 = { class: "detail-row" };

const {computed: computed$4,onMounted: onMounted$4,ref: ref$4,watch: watch$2} = await importShared('vue');


const _sfc_main$4 = {
  __name: 'PendingPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
},
  emits: ['refresh', 'goto'],
  setup(__props, { emit: __emit }) {

/**
 * 待清理：海报墙展示待清理的低优先级版本；点海报看详情并操作。
 */
const props = __props;

const emit = __emit;

const loading = ref$4(false);
const saving = ref$4(false);
const error = ref$4('');
const message = ref$4('');
const items = ref$4([]);
const selectedIds = ref$4([]);
const detail = ref$4(null);
const keyword = ref$4('');
const sortKey = ref$4('time');
const onlyFailed = ref$4(false);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$4(null);

const SORT_OPTIONS = [
  { title: '最近扫描在前', value: 'time' },
  { title: '影片名', value: 'title' },
];

// 按关键字与“只看失败”过滤，再按所选排序方式排列
const rows = computed$4(() => {
  const key = String(keyword.value || '').trim().toLowerCase();
  const filtered = (items.value || []).filter(item => {
    if (onlyFailed.value && item.status !== 'failed') return false
    if (!key) return true
    const text = `${item.title || ''} ${item.rule_group || ''} ${item.directory || ''} ${item.keep_label || ''} ${item.drop_label || ''} ${item.drop_path || ''}`.toLowerCase();
    return text.includes(key)
  });
  return filtered.sort((a, b) => {
    if (sortKey.value === 'title') return String(a.title || '').localeCompare(String(b.title || ''), 'zh')
    return String(b.time || '').localeCompare(String(a.time || ''))
  })
});

const failedCount = computed$4(() => (items.value || []).filter(i => i.status === 'failed').length);

const selectedCount = computed$4(() => selectedIds.value.filter(id => rows.value.some(r => r.id === id)).length);

function applyData(data) {
  items.value = (data && data.pending) || [];
  const valid = new Set(items.value.map(i => i.id));
  selectedIds.value = selectedIds.value.filter(id => valid.has(id));
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const data = await loadPageData();
    applyData(data);
    emit('refresh');
  } catch (err) {
    error.value = '读取待清理失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

/**
 * 弹出页面内确认框，返回用户是否确认。
 *
 * @param {string} message 确认文案
 * @param {object} options 可选 { title, confirmText, cancelText, destructive }
 * @returns {Promise<boolean>} 用户是否确认
 */
function askConfirm(message, options = {}) {
  return new Promise(resolve => {
    confirmState.value = {
      message,
      title: options.title || '请确认',
      confirmText: options.confirmText || '确定',
      cancelText: options.cancelText || '取消',
      destructive: !!options.destructive,
      resolve,
    };
  })
}

/**
 * 结束当前确认框并返回结果。
 *
 * @param {boolean} confirmed 是否确认
 */
function resolveConfirm(confirmed) {
  const state = confirmState.value;
  confirmState.value = null;
  if (state && typeof state.resolve === 'function') state.resolve(confirmed);
}

function toggleSelect(item) {
  const id = item && item.id;
  if (!id) return
  const idx = selectedIds.value.indexOf(id);
  if (idx >= 0) selectedIds.value.splice(idx, 1);
  else selectedIds.value.push(id);
}

/**
 * 提交一批清理：选中的项全部提交，失败项保留在待清理列表里。
 *
 * @param {string[]} ids 待清理项标识
 * @param {string} confirmText 确认提示
 */
async function cleanItems(ids, confirmText) {
  const targets = (ids || []).filter(Boolean);
  if (!targets.length) return
  if (!(await askConfirm(confirmText, { title: '确认清理', confirmText: '清理', destructive: true }))) return
  saving.value = true;
  error.value = '';
  message.value = '';
  try {
    const data = await clean(targets);
    message.value = (data && data.message) || '清理已提交';
    const failed = (data && data.failed) || [];
    detail.value = null;
    // 清理成功的移出勾选，失败的保持勾选便于重试
    selectedIds.value = selectedIds.value.filter(id => failed.includes(id));
    await load();
  } catch (err) {
    error.value = '清理失败：' + (err && err.message ? err.message : err);
  } finally {
    saving.value = false;
  }
}

function cleanOne(item) {
  if (!item || !item.id) return
  return cleanItems([item.id], `确认删除《${item.title || '该电影'}》的低优先级版本？`)
}

function cleanSelected() {
  const ids = rows.value.filter(i => selectedIds.value.includes(i.id)).map(i => i.id);
  if (!ids.length) {
    error.value = '请先勾选要清理的电影';
    return
  }
  return cleanItems(ids, `确认清理已勾选的 ${ids.length} 部电影的低优先级版本？该操作不可撤销。`)
}

function cleanAll() {
  const ids = rows.value.map(i => i.id).filter(Boolean);
  if (!ids.length) {
    error.value = '没有可清理的电影';
    return
  }
  return cleanItems(ids, `确认清理全部 ${ids.length} 部电影的低优先级版本？该操作不可撤销。`)
}

async function convertItems(rows) {
  const list = (rows || []).filter(i => i && i.id);
  if (!list.length) return
  const titles = list.map(i => i.title || '').filter(Boolean);
  if (!(await askConfirm(
    `确认把 ${titles.length} 部电影的自动判定转为人工对比？\n`
    + `${titles.slice(0, 5).join('、')}${titles.length > 5 ? ' 等' : ''}\n`
    + '这些电影会移出待清理，改到「待人工对比」由你手动选择要保留的文件，本操作不会删除任何文件。',
    { title: '转为人工对比', confirmText: '转入对比' },
  ))) return
  saving.value = true;
  error.value = '';
  message.value = '';
  try {
    const data = await reviewConvert(list.map(i => ({ title: i.title || '', id: i.id })));
    message.value = (data && data.message) || '已转入待人工对比';
    detail.value = null;
    selectedIds.value = [];
    const converted = (data && data.converted) || [];
    if (converted.length) emit('goto', 'review');
    await load();
  } catch (err) {
    error.value = '转入待人工对比失败：' + (err && err.message ? err.message : err);
  } finally {
    saving.value = false;
  }
}

function convertOne(item) {
  return convertItems(item ? [item] : [])
}

function convertSelected() {
  const rows = items.value.filter(i => selectedIds.value.includes(i.id));
  if (!rows.length) {
    error.value = '请先勾选要转入人工对比的电影';
    return
  }
  return convertItems(rows)
}

function openDetail(item) { detail.value = item; }

watch$2(() => props.data, (data) => { if (data && Object.keys(data).length) applyData(data); }, { deep: true });

onMounted$4(async () => {
  if (props.data && Object.keys(props.data || {}).length) applyData(props.data);
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$4("v-btn");
  const _component_v_alert = _resolveComponent$4("v-alert");
  const _component_v_spacer = _resolveComponent$4("v-spacer");
  const _component_v_text_field = _resolveComponent$4("v-text-field");
  const _component_v_select = _resolveComponent$4("v-select");
  const _component_v_switch = _resolveComponent$4("v-switch");
  const _component_v_icon = _resolveComponent$4("v-icon");
  const _component_v_card_title = _resolveComponent$4("v-card-title");
  const _component_v_divider = _resolveComponent$4("v-divider");
  const _component_v_card_text = _resolveComponent$4("v-card-text");
  const _component_v_card_actions = _resolveComponent$4("v-card-actions");
  const _component_v_card = _resolveComponent$4("v-card");
  const _component_v_dialog = _resolveComponent$4("v-dialog");

  return (_openBlock$4(), _createElementBlock$4("section", _hoisted_1$4, [
    _createElementVNode$4("div", _hoisted_2$4, [
      _cache[12] || (_cache[12] = _createElementVNode$4("div", null, [
        _createElementVNode$4("h2", null, "待清理"),
        _createElementVNode$4("p", null, "以下电影存在可清理的低优先级版本，点海报看详情后确认清理，或转入人工对比")
      ], -1)),
      _createElementVNode$4("div", _hoisted_3$4, [
        _createVNode$4(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$4(() => [...(_cache[11] || (_cache[11] = [
            _createTextVNode$3("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
      ])
    ]),
    (error.value)
      ? (_openBlock$4(), _createBlock$4(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$4(() => [
            _createTextVNode$3(_toDisplayString$4(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$4("", true),
    (message.value)
      ? (_openBlock$4(), _createBlock$4(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$4(() => [
            _createTextVNode$3(_toDisplayString$4(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$4("", true),
    (items.value.length)
      ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_4$4, [
          _createElementVNode$4("span", _hoisted_5$4, "已选 " + _toDisplayString$4(selectedCount.value) + " / " + _toDisplayString$4(rows.value.length), 1),
          _createVNode$4(_component_v_spacer),
          _createElementVNode$4("div", _hoisted_6$4, [
            _createVNode$4(_component_v_btn, {
              color: "error",
              variant: "flat",
              size: "small",
              "prepend-icon": "mdi-delete-sweep",
              loading: saving.value,
              disabled: !selectedCount.value,
              onClick: cleanSelected
            }, {
              default: _withCtx$4(() => [...(_cache[13] || (_cache[13] = [
                _createTextVNode$3(" 清理已选 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"]),
            _createVNode$4(_component_v_btn, {
              color: "error",
              variant: "tonal",
              size: "small",
              "prepend-icon": "mdi-delete-forever",
              loading: saving.value,
              disabled: !rows.value.length,
              onClick: cleanAll
            }, {
              default: _withCtx$4(() => [...(_cache[14] || (_cache[14] = [
                _createTextVNode$3(" 全部清理 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"]),
            _createVNode$4(_component_v_btn, {
              color: "primary",
              variant: "tonal",
              size: "small",
              "prepend-icon": "mdi-compare-horizontal",
              loading: saving.value,
              disabled: !selectedCount.value,
              onClick: convertSelected
            }, {
              default: _withCtx$4(() => [...(_cache[15] || (_cache[15] = [
                _createTextVNode$3(" 对比已选 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"])
          ])
        ]))
      : _createCommentVNode$4("", true),
    (items.value.length)
      ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_7$4, [
          _createVNode$4(_component_v_text_field, {
            modelValue: keyword.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((keyword).value = $event)),
            density: "compact",
            variant: "outlined",
            "hide-details": "",
            placeholder: "搜索片名 / 目录 / 保留或删除版本",
            clearable: "",
            class: "filter-search"
          }, null, 8, ["modelValue"]),
          _createVNode$4(_component_v_select, {
            modelValue: sortKey.value,
            "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((sortKey).value = $event)),
            items: SORT_OPTIONS,
            "item-title": "title",
            "item-value": "value",
            density: "compact",
            variant: "outlined",
            "hide-details": "",
            class: "filter-sort"
          }, null, 8, ["modelValue"]),
          _createVNode$4(_component_v_switch, {
            modelValue: onlyFailed.value,
            "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((onlyFailed).value = $event)),
            label: `只看失败（${failedCount.value}）`,
            "hide-details": "",
            inset: "",
            density: "compact",
            color: "primary",
            class: "filter-switch"
          }, null, 8, ["modelValue", "label"])
        ]))
      : _createCommentVNode$4("", true),
    (items.value.length)
      ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_8$4, " 点海报右下角圆点勾选后批量执行，未勾选的电影保持不变；若系统自动判定的保留版本不对，点「对比」把影片转入待人工对比，由你手动选择要保留的文件（不会删除任何文件）。 "))
      : _createCommentVNode$4("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_9$4, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_10$4, [
            _createVNode$4(_component_v_icon, {
              icon: "mdi-inbox-outline",
              size: "44"
            }),
            _cache[16] || (_cache[16] = _createElementVNode$4("div", null, "没有待清理项目。自动清理模式下低优先级版本会在扫描时直接删除；手动清理模式下需扫描后在此确认。", -1))
          ]))
        : (!rows.value.length)
          ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_11$3, [
              _createVNode$4(_component_v_icon, {
                icon: "mdi-filter-outline",
                size: "44"
              }),
              _cache[17] || (_cache[17] = _createElementVNode$4("div", null, "没有符合条件的电影。", -1))
            ]))
          : (_openBlock$4(), _createElementBlock$4("div", _hoisted_12$3, [
              (_openBlock$4(true), _createElementBlock$4(_Fragment$4, null, _renderList$4(rows.value, (item) => {
                return (_openBlock$4(), _createElementBlock$4("article", {
                  key: item.id,
                  class: _normalizeClass$3(["poster-card", { selected: selectedIds.value.includes(item.id) }])
                }, [
                  _createElementVNode$4("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (openDetail(item)),
                    onKeyup: _withKeys$2($event => (openDetail(item)), ["enter"])
                  }, [
                    (item.poster_url)
                      ? (_openBlock$4(), _createElementBlock$4("img", {
                          key: 0,
                          src: item.poster_url,
                          alt: item.title,
                          loading: "lazy"
                        }, null, 8, _hoisted_14$3))
                      : (_openBlock$4(), _createElementBlock$4("div", _hoisted_15$2, [
                          _createVNode$4(_component_v_icon, {
                            icon: "mdi-movie-open",
                            size: "34"
                          }),
                          _createElementVNode$4("span", null, _toDisplayString$4(item.title), 1)
                        ])),
                    _createElementVNode$4("span", {
                      class: _normalizeClass$3(["poster-badge", { failed: item.status === 'failed' }])
                    }, _toDisplayString$4(item.status === 'failed' ? '清理失败' : '待清理'), 3),
                    _createElementVNode$4("span", {
                      class: _normalizeClass$3(["poster-check", { on: selectedIds.value.includes(item.id) }]),
                      onClick: _withModifiers$1($event => (toggleSelect(item)), ["stop"])
                    }, [
                      _createVNode$4(_component_v_icon, { size: "16" }, {
                        default: _withCtx$4(() => [
                          _createTextVNode$3(_toDisplayString$4(selectedIds.value.includes(item.id) ? 'mdi-check' : ''), 1)
                        ]),
                        _: 2
                      }, 1024)
                    ], 10, _hoisted_16$2)
                  ], 40, _hoisted_13$3),
                  _createElementVNode$4("div", _hoisted_17$2, [
                    _createElementVNode$4("div", {
                      class: "poster-title",
                      title: item.title
                    }, _toDisplayString$4(item.title), 9, _hoisted_18$2),
                    _createElementVNode$4("div", {
                      class: "poster-sub",
                      title: item.status === 'failed' ? item.status_text : ''
                    }, "保留 " + _toDisplayString$4(item.keep_label || '—'), 9, _hoisted_19$2)
                  ])
                ], 2))
              }), 128))
            ])),
    _createVNode$4(_component_v_dialog, {
      "model-value": !!detail.value,
      "max-width": "720",
      scrollable: "",
      "onUpdate:modelValue": _cache[7] || (_cache[7] = (v) => !v && (detail.value = null))
    }, {
      default: _withCtx$4(() => [
        (detail.value)
          ? (_openBlock$4(), _createBlock$4(_component_v_card, { key: 0 }, {
              default: _withCtx$4(() => [
                _createVNode$4(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$4(() => [
                    _createTextVNode$3(_toDisplayString$4(detail.value.title) + " ", 1),
                    _createVNode$4(_component_v_spacer),
                    _createVNode$4(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[3] || (_cache[3] = $event => (detail.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$4(_component_v_divider),
                _createVNode$4(_component_v_card_text, null, {
                  default: _withCtx$4(() => [
                    _createElementVNode$4("div", _hoisted_20$2, [
                      _cache[18] || (_cache[18] = _createElementVNode$4("span", null, "规则组", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.rule_group || '-'), 1)
                    ]),
                    (detail.value.status === 'failed')
                      ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_21$2, [
                          _cache[19] || (_cache[19] = _createElementVNode$4("span", null, "处理结果", -1)),
                          _createElementVNode$4("span", _hoisted_22$1, _toDisplayString$4(detail.value.status_text || '清理失败'), 1)
                        ]))
                      : _createCommentVNode$4("", true),
                    _createElementVNode$4("div", _hoisted_23$1, [
                      _cache[20] || (_cache[20] = _createElementVNode$4("span", null, "媒体库目录", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.directory || '-'), 1)
                    ]),
                    _createElementVNode$4("div", _hoisted_24$1, [
                      _cache[21] || (_cache[21] = _createElementVNode$4("span", null, "保留版本", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.keep_label || '-'), 1)
                    ]),
                    _createElementVNode$4("div", _hoisted_25$1, [
                      _cache[22] || (_cache[22] = _createElementVNode$4("span", null, "待删除", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.drop_label || '-'), 1)
                    ]),
                    _createElementVNode$4("div", _hoisted_26$1, [
                      _cache[23] || (_cache[23] = _createElementVNode$4("span", null, "判定依据", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.reason || '-'), 1)
                    ]),
                    _createElementVNode$4("div", _hoisted_27$1, [
                      _cache[24] || (_cache[24] = _createElementVNode$4("span", null, "来源", -1)),
                      _createTextVNode$3(_toDisplayString$4(detail.value.source || '-'), 1)
                    ])
                  ]),
                  _: 1
                }),
                _createVNode$4(_component_v_divider),
                _createVNode$4(_component_v_card_actions, null, {
                  default: _withCtx$4(() => [
                    _createVNode$4(_component_v_spacer),
                    _createVNode$4(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[4] || (_cache[4] = $event => (detail.value = null))
                    }, {
                      default: _withCtx$4(() => [...(_cache[25] || (_cache[25] = [
                        _createTextVNode$3("关闭", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$4(_component_v_btn, {
                      color: "primary",
                      variant: "tonal",
                      loading: saving.value,
                      onClick: _cache[5] || (_cache[5] = $event => (convertOne(detail.value)))
                    }, {
                      default: _withCtx$4(() => [...(_cache[26] || (_cache[26] = [
                        _createTextVNode$3("对比", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"]),
                    _createVNode$4(_component_v_btn, {
                      color: "error",
                      variant: "flat",
                      loading: saving.value,
                      onClick: _cache[6] || (_cache[6] = $event => (cleanOne(detail.value)))
                    }, {
                      default: _withCtx$4(() => [...(_cache[27] || (_cache[27] = [
                        _createTextVNode$3("清理", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$4("", true)
      ]),
      _: 1
    }, 8, ["model-value"]),
    _createVNode$4(_component_v_dialog, {
      "model-value": !!confirmState.value,
      "max-width": "420",
      "onUpdate:modelValue": _cache[10] || (_cache[10] = (v) => !v && resolveConfirm(false))
    }, {
      default: _withCtx$4(() => [
        (confirmState.value)
          ? (_openBlock$4(), _createBlock$4(_component_v_card, { key: 0 }, {
              default: _withCtx$4(() => [
                _createVNode$4(_component_v_card_title, { class: "text-subtitle-1" }, {
                  default: _withCtx$4(() => [
                    _createTextVNode$3(_toDisplayString$4(confirmState.value.title), 1)
                  ]),
                  _: 1
                }),
                _createVNode$4(_component_v_card_text, { style: {"white-space":"pre-line"} }, {
                  default: _withCtx$4(() => [
                    _createTextVNode$3(_toDisplayString$4(confirmState.value.message), 1)
                  ]),
                  _: 1
                }),
                _createVNode$4(_component_v_card_actions, null, {
                  default: _withCtx$4(() => [
                    _createVNode$4(_component_v_spacer),
                    _createVNode$4(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[8] || (_cache[8] = $event => (resolveConfirm(false)))
                    }, {
                      default: _withCtx$4(() => [
                        _createTextVNode$3(_toDisplayString$4(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$4(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[9] || (_cache[9] = $event => (resolveConfirm(true)))
                    }, {
                      default: _withCtx$4(() => [
                        _createTextVNode$3(_toDisplayString$4(confirmState.value.confirmText), 1)
                      ]),
                      _: 1
                    }, 8, ["color"])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$4("", true)
      ]),
      _: 1
    }, 8, ["model-value"])
  ]))
}
}

};
const PendingPane = /*#__PURE__*/_export_sfc(_sfc_main$4, [['__scopeId',"data-v-8fbd743c"]]);

const {createElementVNode:_createElementVNode$3,createTextVNode:_createTextVNode$2,resolveComponent:_resolveComponent$3,withCtx:_withCtx$3,createVNode:_createVNode$3,toDisplayString:_toDisplayString$3,openBlock:_openBlock$3,createBlock:_createBlock$3,createCommentVNode:_createCommentVNode$3,createElementBlock:_createElementBlock$3,renderList:_renderList$3,Fragment:_Fragment$3,normalizeClass:_normalizeClass$2,withModifiers:_withModifiers,withKeys:_withKeys$1} = await importShared('vue');


const _hoisted_1$3 = { class: "pane" };
const _hoisted_2$3 = { class: "pane-head" };
const _hoisted_3$3 = { class: "pane-actions" };
const _hoisted_4$3 = {
  key: 3,
  class: "empty-state"
};
const _hoisted_5$3 = {
  key: 4,
  class: "empty-state"
};
const _hoisted_6$3 = {
  key: 5,
  class: "poster-grid"
};
const _hoisted_7$3 = ["onClick", "onKeyup"];
const _hoisted_8$3 = ["src", "alt"];
const _hoisted_9$3 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_10$3 = ["onClick"];
const _hoisted_11$2 = { class: "poster-meta" };
const _hoisted_12$2 = ["title"];
const _hoisted_13$2 = { class: "poster-sub" };
const _hoisted_14$2 = { class: "text-truncate" };
const _hoisted_15$1 = { class: "detail-meta" };
const _hoisted_16$1 = {
  key: 0,
  class: "detail-meta"
};
const _hoisted_17$1 = { class: "table-wrap" };
const _hoisted_18$1 = { class: "version-table" };
const _hoisted_19$1 = { class: "pick-col" };
const _hoisted_20$1 = { class: "path-text" };
const _hoisted_21$1 = { class: "detail-meta mt-2" };

const {computed: computed$3,onMounted: onMounted$3,ref: ref$3,watch: watch$1} = await importShared('vue');


const _sfc_main$3 = {
  __name: 'ReviewPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
},
  emits: ['refresh', 'goto'],
  setup(__props, { emit: __emit }) {

/**
 * 待人工对比：海报墙展示需人工对比的电影；点海报选择要保留的版本。
 */
const props = __props;

const emit = __emit;

const loading = ref$3(false);
const busy = ref$3('');
const error = ref$3('');
const message = ref$3('');
const items = ref$3([]);
const extras = ref$3([]);
const selection = ref$3({});
const selectedTitles = ref$3([]);
const detail = ref$3(null);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$3(null);

computed$3(() => selectedTitles.value.length);

function applyData(data) {
  items.value = (data && data.review) || [];
  extras.value = (data && data.review_extra) || [];
  const valid = new Set(items.value.map(i => i && i.title).filter(Boolean));
  selectedTitles.value = selectedTitles.value.filter(t => valid.has(t));
}

/**
 * 勾选/取消海报右下角的选择圆点。
 *
 * @param {object} item 待对比条目
 */
function toggleSelect(item) {
  const title = item && item.title;
  if (!title) return
  const idx = selectedTitles.value.indexOf(title);
  if (idx >= 0) selectedTitles.value.splice(idx, 1);
  else selectedTitles.value.push(title);
}

/**
 * 判断条目的海报是否已勾选。
 *
 * @param {object} item 待对比条目
 * @returns {boolean} 是否已选
 */
function isSelected(item) {
  return !!(item && item.title && selectedTitles.value.includes(item.title))
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const data = await loadPageData();
    applyData(data);
    emit('refresh');
  } catch (err) {
    error.value = '读取待人工对比失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

function choice(item) {
  return (item && selection.value[item.title || '']) || ''
}

function setChoice(item, path) {
  if (!item) return
  const title = item.title || '';
  const next = { ...selection.value };
  if (path && next[title] === path) delete next[title];
  else if (path) next[title] = path;
  selection.value = next;
}

function factsText(values) {
  if (!values || !values.length) return '-'
  return values.join(' / ')
}

function audioText(texts) {
  const ignore = ['sub ', 'cmsub', '中字', 'chs', 'cht', 'hevc', 'h264', 'mpeg 2', 'vc 1',
    '2160p 4k uhd', '1080p', '720p', '480p', '10bit', 'hdr', 'sdr', 'no-hdr'];
  const rows = (texts || []).filter(t => !ignore.includes(t) && !/^\d{5}$/.test(t));
  return rows.length ? rows.join(' / ') : '-'
}

function subtitleText(texts) {
  const rows = (texts || []).filter(t => t.startsWith('sub '));
  return rows.length ? rows.map(t => t.slice(4)).join(' / ') : '无'
}

/**
 * 弹出页面内确认框，返回用户是否确认。
 *
 * @param {string} message 确认文案
 * @param {object} options 可选 { title, confirmText, cancelText, destructive }
 * @returns {Promise<boolean>} 用户是否确认
 */
function askConfirm(message, options = {}) {
  return new Promise(resolve => {
    confirmState.value = {
      message,
      title: options.title || '请确认',
      confirmText: options.confirmText || '确定',
      cancelText: options.cancelText || '取消',
      destructive: !!options.destructive,
      resolve,
    };
  })
}

/**
 * 结束当前确认框并返回结果。
 *
 * @param {boolean} confirmed 是否确认
 */
function resolveConfirm(confirmed) {
  const state = confirmState.value;
  confirmState.value = null;
  if (state && typeof state.resolve === 'function') state.resolve(confirmed);
}

function openDetail(item) { detail.value = item; }

async function skipReview(item) {
  if (!item || !item.title) return
  if (choice(item)) {
    error.value = '已勾选版本时不能跳过此影片，请先再次点击勾选框取消勾选';
    return
  }
  if (!(await askConfirm(`跳过《${item.title}》后，该影片不再出现在待人工对比与待清理中，后续扫描也会跳过。确认跳过？`, { title: '跳过此影片', confirmText: '跳过', destructive: true }))) return
  busy.value = item.title;
  error.value = '';
  message.value = '';
  try {
    const data = await reviewSkip(item.title);
    message.value = (data && data.message) || '已跳过该影片';
    const next = { ...selection.value };
    delete next[item.title];
    selection.value = next;
    detail.value = null;
    await load();
  } catch (err) {
    error.value = '跳过失败：' + (err && err.message ? err.message : err);
  } finally {
    busy.value = '';
  }
}

async function chooseReview(item) {
  if (!item || !item.title) return
  const keepPath = choice(item);
  if (!keepPath) {
    error.value = '请先选择一个要保留的版本';
    return
  }
  const keepVersion = (item.versions || []).find(v => v.path === keepPath) || {};
  if (!(await askConfirm(`确认保留「${keepVersion.kind_text || '该版本'}」并清理其他 ${(item.versions || []).length - 1} 个版本？其他版本会进入待清理，需在待清理页再次确认后才会删除。`, { title: '保留此文件', confirmText: '保留并转入待清理', destructive: true }))) return
  busy.value = item.title;
  error.value = '';
  message.value = '';
  try {
    const data = await reviewChoose(item.title, keepPath);
    message.value = (data && data.message) || '已转入待清理';
    const next = { ...selection.value };
    delete next[item.title];
    selection.value = next;
    detail.value = null;
    emit('goto', 'pending');
    await load();
  } catch (err) {
    error.value = '转入待清理失败：' + (err && err.message ? err.message : err);
  } finally {
    busy.value = '';
  }
}

const detailChoice = computed$3(() => (detail.value ? choice(detail.value) : ''));

watch$1(() => props.data, (data) => { if (data && Object.keys(data).length) applyData(data); }, { deep: true });

onMounted$3(async () => {
  if (props.data && Object.keys(props.data || {}).length) applyData(props.data);
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$3("v-btn");
  const _component_v_alert = _resolveComponent$3("v-alert");
  const _component_v_icon = _resolveComponent$3("v-icon");
  const _component_v_spacer = _resolveComponent$3("v-spacer");
  const _component_v_card_title = _resolveComponent$3("v-card-title");
  const _component_v_divider = _resolveComponent$3("v-divider");
  const _component_v_checkbox_btn = _resolveComponent$3("v-checkbox-btn");
  const _component_v_card_text = _resolveComponent$3("v-card-text");
  const _component_v_card_actions = _resolveComponent$3("v-card-actions");
  const _component_v_card = _resolveComponent$3("v-card");
  const _component_v_dialog = _resolveComponent$3("v-dialog");

  return (_openBlock$3(), _createElementBlock$3("section", _hoisted_1$3, [
    _createElementVNode$3("div", _hoisted_2$3, [
      _cache[9] || (_cache[9] = _createElementVNode$3("div", null, [
        _createElementVNode$3("h2", null, "待人工对比"),
        _createElementVNode$3("p", null, "规则组无法给出结论的重复影片，以及由待清理转入的影片：点海报查看各版本探测信息，自行选择要保留的文件")
      ], -1)),
      _createElementVNode$3("div", _hoisted_3$3, [
        _createVNode$3(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$3(() => [...(_cache[8] || (_cache[8] = [
            _createTextVNode$2("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
      ])
    ]),
    (error.value)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$3(() => [
            _createTextVNode$2(_toDisplayString$3(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    (message.value)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$3(() => [
            _createTextVNode$2(_toDisplayString$3(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    (items.value.length)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 2,
          type: "info",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$3(() => [
            _createTextVNode$2(" 以下 " + _toDisplayString$3(items.value.length) + " 部电影中，" + _toDisplayString$3(extras.value.length) + " 部由待清理页「对比」转入（自动判定已撤回），其余为规则组无法给出结论的影片。本模块不做任何删除。 ", 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$3("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_4$3, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_5$3, [
            _createVNode$3(_component_v_icon, {
              icon: "mdi-compare-horizontal",
              size: "44"
            }),
            _cache[10] || (_cache[10] = _createElementVNode$3("div", null, "没有需要人工对比的电影。无法识别或规则组无法区分的重复版本会出现在这里。", -1))
          ]))
        : (_openBlock$3(), _createElementBlock$3("div", _hoisted_6$3, [
            (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(items.value, (item, index) => {
              return (_openBlock$3(), _createElementBlock$3("article", {
                key: index,
                class: _normalizeClass$2(["poster-card", { selected: !!choice(item), picked: isSelected(item) }])
              }, [
                _createElementVNode$3("div", {
                  class: "poster-frame",
                  role: "button",
                  tabindex: "0",
                  onClick: $event => (openDetail(item)),
                  onKeyup: _withKeys$1($event => (openDetail(item)), ["enter"])
                }, [
                  (item.poster_url)
                    ? (_openBlock$3(), _createElementBlock$3("img", {
                        key: 0,
                        src: item.poster_url,
                        alt: item.title,
                        loading: "lazy"
                      }, null, 8, _hoisted_8$3))
                    : (_openBlock$3(), _createElementBlock$3("div", _hoisted_9$3, [
                        _createVNode$3(_component_v_icon, {
                          icon: "mdi-movie-open",
                          size: "34"
                        }),
                        _createElementVNode$3("span", null, _toDisplayString$3(item.title), 1)
                      ])),
                  _createElementVNode$3("span", {
                    class: _normalizeClass$2(["poster-badge", { extra: item.converted }])
                  }, _toDisplayString$3(item.converted ? '对比转入' : '待对比'), 3),
                  _createElementVNode$3("span", {
                    class: _normalizeClass$2(["poster-check", { on: isSelected(item) }]),
                    onClick: _withModifiers($event => (toggleSelect(item)), ["stop"])
                  }, [
                    _createVNode$3(_component_v_icon, { size: "16" }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$2(_toDisplayString$3(isSelected(item) ? 'mdi-check' : ''), 1)
                      ]),
                      _: 2
                    }, 1024)
                  ], 10, _hoisted_10$3)
                ], 40, _hoisted_7$3),
                _createElementVNode$3("div", _hoisted_11$2, [
                  _createElementVNode$3("div", {
                    class: "poster-title",
                    title: item.title
                  }, _toDisplayString$3(item.title), 9, _hoisted_12$2),
                  _createElementVNode$3("div", _hoisted_13$2, _toDisplayString$3((item.versions || []).length) + " 个版本", 1)
                ])
              ], 2))
            }), 128))
          ])),
    _createVNode$3(_component_v_dialog, {
      "model-value": !!detail.value,
      "max-width": "1100",
      scrollable: "",
      "onUpdate:modelValue": _cache[4] || (_cache[4] = (v) => !v && (detail.value = null))
    }, {
      default: _withCtx$3(() => [
        (detail.value)
          ? (_openBlock$3(), _createBlock$3(_component_v_card, { key: 0 }, {
              default: _withCtx$3(() => [
                _createVNode$3(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$3(() => [
                    _createElementVNode$3("span", _hoisted_14$2, _toDisplayString$3(detail.value.title), 1),
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[0] || (_cache[0] = $event => (detail.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_text, null, {
                  default: _withCtx$3(() => [
                    _createElementVNode$3("div", _hoisted_15$1, " 规则组：" + _toDisplayString$3(detail.value.rule_group) + "｜目录：" + _toDisplayString$3(detail.value.directory) + "｜检查时间：" + _toDisplayString$3(detail.value.time || '-'), 1),
                    (detail.value.status_text)
                      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_16$1, _toDisplayString$3(detail.value.status_text), 1))
                      : _createCommentVNode$3("", true),
                    _createElementVNode$3("div", _hoisted_17$1, [
                      _createElementVNode$3("table", _hoisted_18$1, [
                        _cache[11] || (_cache[11] = _createElementVNode$3("thead", null, [
                          _createElementVNode$3("tr", null, [
                            _createElementVNode$3("th", { class: "pick-col" }, "选择"),
                            _createElementVNode$3("th", null, "载体"),
                            _createElementVNode$3("th", null, "体积"),
                            _createElementVNode$3("th", null, "优先级层级"),
                            _createElementVNode$3("th", null, "分辨率"),
                            _createElementVNode$3("th", null, "片源"),
                            _createElementVNode$3("th", null, "编码"),
                            _createElementVNode$3("th", null, "HDR"),
                            _createElementVNode$3("th", null, "音轨"),
                            _createElementVNode$3("th", null, "字幕"),
                            _createElementVNode$3("th", null, "判定记录")
                          ])
                        ], -1)),
                        _createElementVNode$3("tbody", null, [
                          (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(detail.value.versions || [], (version, vIndex) => {
                            return (_openBlock$3(), _createElementBlock$3("tr", { key: vIndex }, [
                              _createElementVNode$3("td", _hoisted_19$1, [
                                _createVNode$3(_component_v_checkbox_btn, {
                                  "model-value": detailChoice.value,
                                  value: version.path,
                                  density: "compact",
                                  "hide-details": "",
                                  "onUpdate:modelValue": $event => (setChoice(detail.value, version.path))
                                }, null, 8, ["model-value", "value", "onUpdate:modelValue"])
                              ]),
                              _createElementVNode$3("td", null, [
                                _createTextVNode$2(_toDisplayString$3(version.kind_text) + " ", 1),
                                _createElementVNode$3("div", _hoisted_20$1, _toDisplayString$3(version.path), 1)
                              ]),
                              _createElementVNode$3("td", null, _toDisplayString$3(version.size), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(version.priority ? '第 ' + version.priority + ' 层' : '未命中'), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(factsText(version.facts && version.facts.resolutions)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(factsText(version.facts && version.facts.sources)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(factsText(version.facts && version.facts.vcodecs)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(factsText(version.facts && version.facts.hdr)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(audioText(version.tech_texts)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3(subtitleText(version.tech_texts)), 1),
                              _createElementVNode$3("td", null, _toDisplayString$3((version.record_texts || []).join(' / ') || '无记录'), 1)
                            ]))
                          }), 128))
                        ])
                      ])
                    ]),
                    _createElementVNode$3("div", _hoisted_21$1, [
                      _cache[12] || (_cache[12] = _createTextVNode$2(" 探测到的全部流信息： ", -1)),
                      (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(detail.value.versions || [], (version, vIndex) => {
                        return (_openBlock$3(), _createElementBlock$3("span", {
                          key: 'all' + vIndex
                        }, " 【" + _toDisplayString$3(version.kind_text) + "】" + _toDisplayString$3((version.tech_texts || []).join('、') || '未探测到') + "； ", 1))
                      }), 128))
                    ])
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_actions, null, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_btn, {
                      variant: "tonal",
                      color: "error",
                      size: "small",
                      disabled: !!detailChoice.value,
                      loading: busy.value === detail.value.title,
                      onClick: _cache[1] || (_cache[1] = $event => (skipReview(detail.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[13] || (_cache[13] = [
                        _createTextVNode$2(" 跳过此影片 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled", "loading"]),
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[2] || (_cache[2] = $event => (detail.value = null))
                    }, {
                      default: _withCtx$3(() => [...(_cache[14] || (_cache[14] = [
                        _createTextVNode$2("关闭", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      variant: "flat",
                      color: "primary",
                      size: "small",
                      disabled: !detailChoice.value,
                      loading: busy.value === detail.value.title,
                      onClick: _cache[3] || (_cache[3] = $event => (chooseReview(detail.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[15] || (_cache[15] = [
                        _createTextVNode$2(" 保留此文件 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled", "loading"])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$3("", true)
      ]),
      _: 1
    }, 8, ["model-value"]),
    _createVNode$3(_component_v_dialog, {
      "model-value": !!confirmState.value,
      "max-width": "420",
      "onUpdate:modelValue": _cache[7] || (_cache[7] = (v) => !v && resolveConfirm(false))
    }, {
      default: _withCtx$3(() => [
        (confirmState.value)
          ? (_openBlock$3(), _createBlock$3(_component_v_card, { key: 0 }, {
              default: _withCtx$3(() => [
                _createVNode$3(_component_v_card_title, { class: "text-subtitle-1" }, {
                  default: _withCtx$3(() => [
                    _createTextVNode$2(_toDisplayString$3(confirmState.value.title), 1)
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_card_text, { style: {"white-space":"pre-line"} }, {
                  default: _withCtx$3(() => [
                    _createTextVNode$2(_toDisplayString$3(confirmState.value.message), 1)
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_card_actions, null, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[5] || (_cache[5] = $event => (resolveConfirm(false)))
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$2(_toDisplayString$3(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[6] || (_cache[6] = $event => (resolveConfirm(true)))
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$2(_toDisplayString$3(confirmState.value.confirmText), 1)
                      ]),
                      _: 1
                    }, 8, ["color"])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$3("", true)
      ]),
      _: 1
    }, 8, ["model-value"])
  ]))
}
}

};
const ReviewPane = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-55dafa85"]]);

const {createElementVNode:_createElementVNode$2,toDisplayString:_toDisplayString$2,createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$2,withCtx:_withCtx$2,createVNode:_createVNode$2,openBlock:_openBlock$2,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,renderList:_renderList$2,Fragment:_Fragment$2,createElementBlock:_createElementBlock$2,normalizeClass:_normalizeClass$1,withKeys:_withKeys} = await importShared('vue');


const _hoisted_1$2 = { class: "pane" };
const _hoisted_2$2 = { class: "pane-head" };
const _hoisted_3$2 = { class: "pane-actions" };
const _hoisted_4$2 = {
  key: 1,
  class: "filter-bar"
};
const _hoisted_5$2 = { class: "sort-chips" };
const _hoisted_6$2 = {
  key: 2,
  class: "empty-state"
};
const _hoisted_7$2 = {
  key: 3,
  class: "empty-state"
};
const _hoisted_8$2 = {
  key: 4,
  class: "empty-state"
};
const _hoisted_9$2 = {
  key: 5,
  class: "poster-grid"
};
const _hoisted_10$2 = ["onClick", "onKeyup"];
const _hoisted_11$1 = ["src", "alt"];
const _hoisted_12$1 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_13$1 = { class: "poster-meta" };
const _hoisted_14$1 = ["title"];
const _hoisted_15 = { class: "poster-sub" };
const _hoisted_16 = { class: "text-truncate" };
const _hoisted_17 = { class: "detail-row" };
const _hoisted_18 = { class: "detail-row" };
const _hoisted_19 = { class: "detail-row" };
const _hoisted_20 = {
  key: 0,
  class: "detail-row"
};
const _hoisted_21 = {
  key: 1,
  class: "record-section"
};
const _hoisted_22 = { class: "record-title" };
const _hoisted_23 = { class: "record-head" };
const _hoisted_24 = { class: "record-index" };
const _hoisted_25 = { class: "record-time" };
const _hoisted_26 = { class: "record-line" };
const _hoisted_27 = { class: "record-line" };
const _hoisted_28 = {
  key: 0,
  class: "record-line"
};

const {computed: computed$2,onMounted: onMounted$2,ref: ref$2,watch} = await importShared('vue');


const _sfc_main$2 = {
  __name: 'DetailPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
},
  setup(__props) {

/**
 * 检查明细：海报墙展示最近一次扫描的全部重复条目，点海报看具体判定。
 */
const props = __props;

const loading = ref$2(false);
const error = ref$2('');
const localData = ref$2(props.data || {});
const detailItem = ref$2(null);
const keyword = ref$2('');
const sortKey = ref$2('time');
const sortDesc = ref$2({ time: true, state: false, title: false });

const SORT_OPTIONS = [
  { title: '最近扫描', value: 'time' },
  { title: '影片名', value: 'title' },
  { title: '清理状态', value: 'state' },
];

const items = computed$2(() => {
  const list = (localData.value && localData.value.report && localData.value.report.items) || [];
  return list.filter(item => item.status !== 'single')
});

function sortValue(item, field) {
  if (field === 'title') return String(item.title || '')
  if (field === 'state') return String(item.clean_state || '')
  return String(item.clean_time || item.status_text || item.time || '')
}

/**
 * 切换排序字段；再次点击同一字段则反转升降序。
 * @param {string} key 排序字段
 */
function toggleSort(key) {
  if (sortKey.value === key) {
    sortDesc.value[key] = !sortDesc.value[key];
    return
  }
  sortKey.value = key;
}

const rows = computed$2(() => {
  const key = String(keyword.value || '').trim().toLowerCase();
  const filtered = items.value.filter(item => {
    if (!key) return true
    const text = `${item.title || ''} ${item.rule_group || ''} ${item.keep_label || ''} ${item.drop_label || ''} ${item.status_text || ''} ${item.clean_state || ''} ${item.source || ''}`.toLowerCase();
    return text.includes(key)
  });
  const field = sortKey.value;
  const desc = Boolean(sortDesc.value[field]);
  return filtered.sort((a, b) => {
    const diff = field === 'title' || field === 'state'
      ? sortValue(a, field).localeCompare(sortValue(b, field), 'zh')
      : sortValue(a, field).localeCompare(sortValue(b, field));
    return desc ? -diff : diff
  })
});

function cleanStateColor(state) {
  if (state === '已手动清理') return 'success'
  if (state === '已自动清理') return 'info'
  return 'default'
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    localData.value = (await loadPageData()) || {};
  } catch (err) {
    error.value = '读取检查明细失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

watch(() => props.data, (data) => { if (data && Object.keys(data).length) localData.value = data; }, { deep: true });
onMounted$2(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data;
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$2("v-btn");
  const _component_v_alert = _resolveComponent$2("v-alert");
  const _component_v_text_field = _resolveComponent$2("v-text-field");
  const _component_v_icon = _resolveComponent$2("v-icon");
  const _component_v_chip = _resolveComponent$2("v-chip");
  const _component_v_spacer = _resolveComponent$2("v-spacer");
  const _component_v_card_title = _resolveComponent$2("v-card-title");
  const _component_v_divider = _resolveComponent$2("v-divider");
  const _component_v_card_text = _resolveComponent$2("v-card-text");
  const _component_v_card_actions = _resolveComponent$2("v-card-actions");
  const _component_v_card = _resolveComponent$2("v-card");
  const _component_v_dialog = _resolveComponent$2("v-dialog");

  return (_openBlock$2(), _createElementBlock$2("section", _hoisted_1$2, [
    _createElementVNode$2("div", _hoisted_2$2, [
      _createElementVNode$2("div", null, [
        _cache[4] || (_cache[4] = _createElementVNode$2("h2", null, "检查明细", -1)),
        _createElementVNode$2("p", null, "最近一次扫描发现的全部重复条目，共 " + _toDisplayString$2(items.value.length) + " 条；点海报看具体情况", 1)
      ]),
      _createElementVNode$2("div", _hoisted_3$2, [
        _createVNode$2(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$2(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode$1("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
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
            _createTextVNode$1(_toDisplayString$2(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$2("", true),
    (items.value.length)
      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_4$2, [
          _createVNode$2(_component_v_text_field, {
            modelValue: keyword.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((keyword).value = $event)),
            density: "compact",
            variant: "outlined",
            "hide-details": "",
            placeholder: "搜索片名 / 判定 / 版本 / 清理情况",
            clearable: "",
            class: "filter-search"
          }, null, 8, ["modelValue"]),
          _createElementVNode$2("div", _hoisted_5$2, [
            (_openBlock$2(), _createElementBlock$2(_Fragment$2, null, _renderList$2(SORT_OPTIONS, (option) => {
              return _createVNode$2(_component_v_chip, {
                key: option.value,
                size: "small",
                variant: sortKey.value === option.value ? 'flat' : 'tonal',
                color: sortKey.value === option.value ? 'primary' : undefined,
                onClick: $event => (toggleSort(option.value))
              }, {
                default: _withCtx$2(() => [
                  _createTextVNode$1(_toDisplayString$2(option.title) + " ", 1),
                  (sortKey.value === option.value)
                    ? (_openBlock$2(), _createBlock$2(_component_v_icon, {
                        key: 0,
                        end: "",
                        size: "14"
                      }, {
                        default: _withCtx$2(() => [
                          _createTextVNode$1(_toDisplayString$2(sortDesc.value[option.value] ? 'mdi-arrow-down' : 'mdi-arrow-up'), 1)
                        ]),
                        _: 2
                      }, 1024))
                    : _createCommentVNode$2("", true)
                ]),
                _: 2
              }, 1032, ["variant", "color", "onClick"])
            }), 64))
          ])
        ]))
      : _createCommentVNode$2("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_6$2, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_7$2, [
            _createVNode$2(_component_v_icon, {
              icon: "mdi-movie-off-outline",
              size: "44"
            }),
            _cache[6] || (_cache[6] = _createElementVNode$2("div", null, "本次检查没有发现同名重复版本。", -1))
          ]))
        : (!rows.value.length)
          ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_8$2, [
              _createVNode$2(_component_v_icon, {
                icon: "mdi-filter-outline",
                size: "44"
              }),
              _cache[7] || (_cache[7] = _createElementVNode$2("div", null, "没有符合条件的条目。", -1))
            ]))
          : (_openBlock$2(), _createElementBlock$2("div", _hoisted_9$2, [
              (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(rows.value, (item, index) => {
                return (_openBlock$2(), _createElementBlock$2("article", {
                  key: index,
                  class: "poster-card"
                }, [
                  _createElementVNode$2("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (detailItem.value = item),
                    onKeyup: _withKeys($event => (detailItem.value = item), ["enter"])
                  }, [
                    (item.poster_url)
                      ? (_openBlock$2(), _createElementBlock$2("img", {
                          key: 0,
                          src: item.poster_url,
                          alt: item.title,
                          loading: "lazy"
                        }, null, 8, _hoisted_11$1))
                      : (_openBlock$2(), _createElementBlock$2("div", _hoisted_12$1, [
                          _createVNode$2(_component_v_icon, {
                            icon: "mdi-movie-open",
                            size: "34"
                          }),
                          _createElementVNode$2("span", null, _toDisplayString$2(item.title), 1)
                        ])),
                    _createElementVNode$2("span", {
                      class: _normalizeClass$1(["poster-badge", 'state-' + (item.status || 'other')])
                    }, _toDisplayString$2(item.clean_state || '未清理'), 3)
                  ], 40, _hoisted_10$2),
                  _createElementVNode$2("div", _hoisted_13$1, [
                    _createElementVNode$2("div", {
                      class: "poster-title",
                      title: item.title
                    }, _toDisplayString$2(item.title), 9, _hoisted_14$1),
                    _createElementVNode$2("div", _hoisted_15, _toDisplayString$2(item.status_text || '-'), 1)
                  ])
                ]))
              }), 128))
            ])),
    _createVNode$2(_component_v_dialog, {
      "model-value": !!detailItem.value,
      "max-width": "760",
      scrollable: "",
      "onUpdate:modelValue": _cache[3] || (_cache[3] = (v) => !v && (detailItem.value = null))
    }, {
      default: _withCtx$2(() => [
        (detailItem.value)
          ? (_openBlock$2(), _createBlock$2(_component_v_card, { key: 0 }, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$2(() => [
                    _createElementVNode$2("span", _hoisted_16, _toDisplayString$2(detailItem.value.title), 1),
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[1] || (_cache[1] = $event => (detailItem.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_text, null, {
                  default: _withCtx$2(() => [
                    _createElementVNode$2("div", _hoisted_17, [
                      _cache[8] || (_cache[8] = _createElementVNode$2("span", null, "规则组", -1)),
                      _createTextVNode$1(_toDisplayString$2(detailItem.value.rule_group || '-'), 1)
                    ]),
                    _createElementVNode$2("div", _hoisted_18, [
                      _cache[9] || (_cache[9] = _createElementVNode$2("span", null, "处理结果", -1)),
                      _createTextVNode$1(_toDisplayString$2(detailItem.value.status_text || '-'), 1)
                    ]),
                    _createElementVNode$2("div", _hoisted_19, [
                      _cache[10] || (_cache[10] = _createElementVNode$2("span", null, "清理情况", -1)),
                      _createVNode$2(_component_v_chip, {
                        size: "small",
                        color: cleanStateColor(detailItem.value.clean_state),
                        variant: "tonal"
                      }, {
                        default: _withCtx$2(() => [
                          _createTextVNode$1(_toDisplayString$2(detailItem.value.clean_state || '未清理'), 1)
                        ]),
                        _: 1
                      }, 8, ["color"])
                    ]),
                    (detailItem.value.clean_time)
                      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_20, [
                          _cache[11] || (_cache[11] = _createElementVNode$2("span", null, "清理时间", -1)),
                          _createTextVNode$1(_toDisplayString$2(detailItem.value.clean_time), 1)
                        ]))
                      : _createCommentVNode$2("", true),
                    ((detailItem.value.clean_records || []).length)
                      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_21, [
                          _createElementVNode$2("div", _hoisted_22, "清理记录（共 " + _toDisplayString$2((detailItem.value.clean_records || []).length) + " 次，最新在前）", 1),
                          (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(detailItem.value.clean_records, (rec, rIndex) => {
                            return (_openBlock$2(), _createElementBlock$2("div", {
                              key: rIndex,
                              class: _normalizeClass$1(["clean-record", { latest: rIndex === 0 }])
                            }, [
                              _createElementVNode$2("div", _hoisted_23, [
                                _createElementVNode$2("span", _hoisted_24, _toDisplayString$2(rIndex === 0 ? '最新' : '第 ' + ((detailItem.value.clean_records || []).length - rIndex) + ' 次'), 1),
                                _createElementVNode$2("span", _hoisted_25, _toDisplayString$2(rec.time || '-'), 1),
                                (rec.mode)
                                  ? (_openBlock$2(), _createBlock$2(_component_v_chip, {
                                      key: 0,
                                      size: "x-small",
                                      variant: "tonal"
                                    }, {
                                      default: _withCtx$2(() => [
                                        _createTextVNode$1(_toDisplayString$2(rec.mode === 'auto' ? '自动清理' : '手动清理'), 1)
                                      ]),
                                      _: 2
                                    }, 1024))
                                  : _createCommentVNode$2("", true)
                              ]),
                              _createElementVNode$2("div", _hoisted_26, [
                                _cache[12] || (_cache[12] = _createElementVNode$2("span", null, "保留", -1)),
                                _createTextVNode$1(_toDisplayString$2(rec.keep_label || rec.keep_path || '-'), 1)
                              ]),
                              _createElementVNode$2("div", _hoisted_27, [
                                _cache[13] || (_cache[13] = _createElementVNode$2("span", null, "淘汰", -1)),
                                _createTextVNode$1(_toDisplayString$2(rec.drop_label || rec.drop_path || '-'), 1)
                              ]),
                              (rec.reason)
                                ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_28, [
                                    _cache[14] || (_cache[14] = _createElementVNode$2("span", null, "依据", -1)),
                                    _createTextVNode$1(_toDisplayString$2(rec.reason), 1)
                                  ]))
                                : _createCommentVNode$2("", true)
                            ], 2))
                          }), 128))
                        ]))
                      : _createCommentVNode$2("", true)
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_actions, null, {
                  default: _withCtx$2(() => [
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[2] || (_cache[2] = $event => (detailItem.value = null))
                    }, {
                      default: _withCtx$2(() => [...(_cache[15] || (_cache[15] = [
                        _createTextVNode$1("关闭", -1)
                      ]))]),
                      _: 1
                    })
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$2("", true)
      ]),
      _: 1
    }, 8, ["model-value"])
  ]))
}
}

};
const DetailPane = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-fcf10808"]]);

const {createElementVNode:_createElementVNode$1,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,toDisplayString:_toDisplayString$1,openBlock:_openBlock$1,createBlock:_createBlock$1,createCommentVNode:_createCommentVNode$1,createElementBlock:_createElementBlock$1,renderList:_renderList$1,Fragment:_Fragment$1} = await importShared('vue');


const _hoisted_1$1 = { class: "mdl-settings" };
const _hoisted_2$1 = { class: "pane-head" };
const _hoisted_3$1 = { class: "pane-actions" };
const _hoisted_4$1 = { class: "text-caption mb-2" };
const _hoisted_5$1 = { class: "mt-1 text-medium-emphasis" };
const _hoisted_6$1 = {
  key: 0,
  class: "text-warning mt-1"
};
const _hoisted_7$1 = {
  class: "d-flex flex-wrap align-center mb-2",
  style: {"gap":"8px"}
};
const _hoisted_8$1 = { class: "text-caption" };
const _hoisted_9$1 = {
  class: "d-flex flex-wrap mt-3",
  style: {"gap":"8px"}
};
const _hoisted_10$1 = { class: "cron-block" };

const {computed: computed$1,onMounted: onMounted$1,ref: ref$1} = await importShared('vue');


const _sfc_main$1 = {
  __name: 'SettingsPane',
  props: {
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
  api: {
    type: Object,
    default: null,
  },
},
  setup(__props) {

const props = __props;


const ruleGroups = ref$1([]);
const libraries = ref$1([]);
const loadError = ref$1('');
const cronOpen = ref$1(false);
const tab = ref$1('basic');
const saving = ref$1(false);
const statusMessage = ref$1('');
const statusError = ref$1('');
const loading = ref$1(true);

// MKVToolNix 状态与安装
const mkvtoolnix = ref$1({ available: false, installed: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '', hint: '', hint: '' });
const mkvtoolnixLoading = ref$1(false);
const mkvtoolnixMessage = ref$1('');

// 读取 MKVToolNix 状态（版本、路径、是否就绪）
async function refreshMkvToolnix() {
  try {
    const data = await loadMkvToolnix();
    if (data && data.success !== false) mkvtoolnix.value = { ...mkvtoolnix.value, ...data };
  } catch (err) {
    mkvtoolnixMessage.value = '读取 MKVToolNix 状态失败：' + (err && err.message ? err.message : err);
  }
}

// 安装 MKVToolNix：online 走代理下载官方 AppImage，offline 解包安装目录里的包
async function doInstallMkvToolnix(mode) {
  mkvtoolnixLoading.value = true;
  mkvtoolnixMessage.value = mode === 'offline' ? '正在解包离线包…' : '正在下载安装（走 MoviePilot 代理），请稍候…';
  try {
    const data = await installMkvToolnix(mode, form.value.mkvtoolnix_dir);
    if (data && data.status) mkvtoolnix.value = { ...mkvtoolnix.value, ...data.status };
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '完成';
    if (data && data.success) await refreshMkvToolnix();
  } catch (err) {
    mkvtoolnixMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    mkvtoolnixLoading.value = false;
  }
}

// 从宿主读取优先级规则组与媒体库目录，宿主配置变化后重新打开页面即可刷新。
async function loadOptions$1() {
  try {
    const data = await loadOptions();
    ruleGroups.value = (data && data.rule_groups) || [];
    libraries.value = (data && data.libraries) || [];
    if (!ruleGroups.value.length) {
      loadError.value = '没有读取到优先级规则组，请先在“设定-优先级规则组”中创建规则组';
    }
  } catch (err) {
    loadError.value = '读取规则组与媒体库目录失败：' + (err && err.message ? err.message : err);
  }
}

const form = ref$1({
  enabled: false,
  onlyonce: false,
  notify: false,
  realtime: false,
  show_sidebar_nav: false,
  read_remux_records: true,
  clean_orphan_nfo: false,
  use_tmdb_poster: true,
  enable_mkvtoolnix: true,
  mkvtoolnix_dir: '/config/tools/mkvtoolnix',
  clean_mode: 'auto',
  delete_loser_torrent: false,
  delete_winner_source: false,
  cron: '0 3 * * *',
  mappings: [],
  exclude_paths: '',
});

// 检查周期：宿主全局注册的 VCronVuetify 需要 5 段表达式，这里做 6 段（秒）与 5 段的兼容转换。
const cronParts = computed$1(() => String(form.value.cron || '').trim().split(/\s+/).filter(Boolean));

const cronValue5 = computed$1(() => {
  const parts = cronParts.value;
  if (parts.length === 6) return parts.slice(1).join(' ')
  if (parts.length === 5) return parts.join(' ')
  return '0 3 * * *'
});

const cronText = computed$1(() => cronValue5.value);

const cronLocale = {
  '*': { day: { value: { text: '{{value.alt}}号' }, range: { text: '{{start.alt}}号-{{end.alt}}号' } },
        dayOfWeek: { empty: { text: '一周的每一天' } }, hour: { empty: { text: '每小时' } },
        minute: { empty: { text: '每分钟' } } },
  week: { text: '周' },
  'q-minute': { text: '分钟' },
  'q-hour': { text: '小时' },
};

// 接收可视化选择器的结果，统一保存为“分 时 日 月 周”。
function onCronChange(value) {
  const next = String(value || '').trim();
  if (next) form.value.cron = next;
}

// 深拷贝配置，避免直接修改宿主传入的对象。
function cloneConfig(source) {
  if (!source || typeof source !== 'object') return {}
  return JSON.parse(JSON.stringify(source))
}

// 按当前下拉选项生成映射组，保留已有选择。
function generateMappings() {
  const known = {}
  ;(form.value.mappings || []).forEach(row => {
    if (row && row.media_directory) known[row.media_directory] = row;
  });
  const fallback = ruleGroups.value.length ? ruleGroups.value[0].value : '';
  form.value.mappings = libraries.value.map(library => {
    const hit = known[library.value];
    return {
      enabled: true,
      rule_group: hit ? hit.rule_group : fallback,
      media_directory: library.value,
    }
  });
}

// 新增一条空白映射组。
function addMapping() {
  form.value.mappings = [
    ...(form.value.mappings || []),
    { enabled: true, rule_group: ruleGroups.value.length ? ruleGroups.value[0].value : '', media_directory: '' },
  ];
}

// 删除指定映射组。
function removeMapping(index) {
  const rows = [...(form.value.mappings || [])];
  rows.splice(index, 1);
  form.value.mappings = rows;
}

// 仅应用映射组：提交后保持设置面板打开。
async function applyMappings() {
  await persist('映射组已应用');
}

// 保存整份插件设置。
async function saveAllSettings() {
  await persist('设置已保存');
}

// 通过插件接口保存整份配置。
async function persist(okText) {
  saving.value = true;
  statusMessage.value = '';
  statusError.value = '';
  try {
    const payload = cloneConfig(form.value);
    const data = await saveConfig(payload);
    statusMessage.value = (data && data.message) || okText;
  } catch (err) {
    statusError.value = '保存配置失败：' + (err && err.message ? err.message : err);
  } finally {
    saving.value = false;
  }
}

// 读取当前配置；宿主弹窗模式下直接使用传入的 initialConfig。
async function loadOwnConfig() {
  loading.value = true;
  try {
    const data = await loadConfig();
    const model = (data && (data.model || data)) || {};
    form.value = Object.assign(form.value, cloneConfig(model));
    if (!Array.isArray(form.value.mappings)) form.value.mappings = [];
  } catch (err) {
    statusError.value = '读取插件配置失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

const mappingCount = computed$1(() => (form.value.mappings || []).length);

onMounted$1(async () => {
  setApi(props.api);
  const initial = props.initialConfig || {};
  if (initial && Object.keys(initial).length) {
    form.value = Object.assign(form.value, cloneConfig(initial));
    if (!Array.isArray(form.value.mappings)) form.value.mappings = [];
    loading.value = false;
  } else {
    await loadOwnConfig();
  }
  loadOptions$1();
  refreshMkvToolnix();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$1("v-btn");
  const _component_v_alert = _resolveComponent$1("v-alert");
  const _component_VTab = _resolveComponent$1("VTab");
  const _component_VTabs = _resolveComponent$1("VTabs");
  const _component_VDivider = _resolveComponent$1("VDivider");
  const _component_VCardTitle = _resolveComponent$1("VCardTitle");
  const _component_VSwitch = _resolveComponent$1("VSwitch");
  const _component_VCol = _resolveComponent$1("VCol");
  const _component_VRow = _resolveComponent$1("VRow");
  const _component_VCardText = _resolveComponent$1("VCardText");
  const _component_VCard = _resolveComponent$1("VCard");
  const _component_VChip = _resolveComponent$1("VChip");
  const _component_VTextField = _resolveComponent$1("VTextField");
  const _component_VBtn = _resolveComponent$1("VBtn");
  const _component_VAlert = _resolveComponent$1("VAlert");
  const _component_VExpansionPanelTitle = _resolveComponent$1("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent$1("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent$1("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent$1("VExpansionPanels");
  const _component_VWindowItem = _resolveComponent$1("VWindowItem");
  const _component_VSpacer = _resolveComponent$1("VSpacer");
  const _component_VSelect = _resolveComponent$1("VSelect");
  const _component_VTextarea = _resolveComponent$1("VTextarea");
  const _component_VCronVuetify = _resolveComponent$1("VCronVuetify");
  const _component_VExpandTransition = _resolveComponent$1("VExpandTransition");
  const _component_VWindow = _resolveComponent$1("VWindow");
  const _component_VForm = _resolveComponent$1("VForm");

  return (_openBlock$1(), _createElementBlock$1("section", _hoisted_1$1, [
    _createElementVNode$1("div", _hoisted_2$1, [
      _cache[22] || (_cache[22] = _createElementVNode$1("div", null, [
        _createElementVNode$1("h2", null, "设置"),
        _createElementVNode$1("p", null, "基本开关、媒体目录映射、媒体扫描与清理规则；所有字段与「我的插件-设置」共用同一份配置")
      ], -1)),
      _createElementVNode$1("div", _hoisted_3$1, [
        _createVNode$1(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: loadOwnConfig
        }, {
          default: _withCtx$1(() => [...(_cache[20] || (_cache[20] = [
            _createTextVNode("重新读取", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$1(_component_v_btn, {
          color: "success",
          variant: "flat",
          "prepend-icon": "mdi-content-save",
          loading: saving.value,
          onClick: saveAllSettings
        }, {
          default: _withCtx$1(() => [...(_cache[21] || (_cache[21] = [
            _createTextVNode("保存设置", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
      ])
    ]),
    (statusError.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$1(() => [
            _createTextVNode(_toDisplayString$1(statusError.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    (statusMessage.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$1(() => [
            _createTextVNode(_toDisplayString$1(statusMessage.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    _createVNode$1(_component_VForm, { class: "mdl-config" }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_VTabs, {
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
          density: "compact",
          "show-arrows": ""
        }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_VTab, { value: "basic" }, {
              default: _withCtx$1(() => [...(_cache[23] || (_cache[23] = [
                _createTextVNode("基本", -1)
              ]))]),
              _: 1
            }),
            _createVNode$1(_component_VTab, { value: "media" }, {
              default: _withCtx$1(() => [...(_cache[24] || (_cache[24] = [
                _createTextVNode("媒体目录", -1)
              ]))]),
              _: 1
            }),
            _createVNode$1(_component_VTab, { value: "scan" }, {
              default: _withCtx$1(() => [...(_cache[25] || (_cache[25] = [
                _createTextVNode("媒体扫描", -1)
              ]))]),
              _: 1
            })
          ]),
          _: 1
        }, 8, ["modelValue"]),
        _createVNode$1(_component_VDivider, { class: "mb-3" }),
        _createVNode$1(_component_VWindow, {
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((tab).value = $event)),
          touch: false
        }, {
          default: _withCtx$1(() => [
            _createVNode$1(_component_VWindowItem, { value: "basic" }, {
              default: _withCtx$1(() => [
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[26] || (_cache[26] = [
                        _createTextVNode("基本开关", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VRow, { dense: "" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.enabled,
                                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((form.value.enabled) = $event)),
                                  label: "启用插件",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.onlyonce,
                                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((form.value.onlyonce) = $event)),
                                  label: "立即运行一次",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.notify,
                                  "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((form.value.notify) = $event)),
                                  label: "发送通知",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.show_sidebar_nav,
                                  "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((form.value.show_sidebar_nav) = $event)),
                                  label: "在侧边栏“整理”下显示插件入口",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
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
                }),
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[27] || (_cache[27] = [
                        _createTextVNode("记录与资源", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VRow, null, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, { cols: "12" }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.read_remux_records,
                                  "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((form.value.read_remux_records) = $event)),
                                  label: "读取原盘转封装插件（BDmvRemuxer）的记录",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[28] || (_cache[28] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, [
                                  _createTextVNode(" 开启后读取「原盘转封装」插件已完成任务的记录，用于两件事："),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 1. 补全该版本的实际规格——杜比视界 Profile、HDR 范围、最佳音轨、时长，这些信息目录名和下载记录里常常没有；"),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 2. 把它转封装产出的成品 MKV 排除在重复比对之外：这个文件是原盘的直拷产物， 与原盘规格同源，原盘的去留由转封装插件自己决定，本插件不再判它重复，也不抢先清理源盘。"),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 关闭或未安装该插件时本插件照常工作，只是上面两项信息缺失：判定改用下载/整理记录与实测探测。 每次成功读取后会在本地保存一份记录快照，对方插件临时不可用时自动改用快照。 ")
                                ], -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, { cols: "12" }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.use_tmdb_poster,
                                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.use_tmdb_poster) = $event)),
                                  label: "本地找不到海报时从 TMDB 取海报",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[29] || (_cache[29] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 复用 MoviePilot 已配置的 TMDB：媒体目录里没有 poster.jpg / folder.jpg / cover.jpg 等本地海报时， 按片名与年份查询 TMDB，把海报下载到插件缓存目录后显示在海报墙上。 ", -1))
                              ]),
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
                }),
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, {
                      class: "text-subtitle-1 d-flex flex-wrap align-center",
                      style: {"gap":"4px 8px"}
                    }, {
                      default: _withCtx$1(() => [
                        _cache[31] || (_cache[31] = _createElementVNode$1("span", { class: "me-auto" }, "MKVToolNix（可选）", -1)),
                        (form.value.enable_mkvtoolnix)
                          ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                              key: 0,
                              size: "small",
                              color: mkvtoolnix.value.available ? 'success' : 'warning',
                              variant: "tonal"
                            }, {
                              default: _withCtx$1(() => [
                                _createTextVNode(_toDisplayString$1(mkvtoolnix.value.available ? '已就绪' : '未安装'), 1)
                              ]),
                              _: 1
                            }, 8, ["color"]))
                          : (_openBlock$1(), _createBlock$1(_component_VChip, {
                              key: 1,
                              size: "small",
                              variant: "tonal"
                            }, {
                              default: _withCtx$1(() => [...(_cache[30] || (_cache[30] = [
                                _createTextVNode("仅用 ffprobe", -1)
                              ]))]),
                              _: 1
                            }))
                      ]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, { class: "pb-0 pt-0" }, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VSwitch, {
                          modelValue: form.value.enable_mkvtoolnix,
                          "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((form.value.enable_mkvtoolnix) = $event)),
                          label: "启用 MKVToolNix",
                          density: "compact",
                          "hide-details": "",
                          inset: "",
                          class: "mkv-switch"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    (!form.value.enable_mkvtoolnix)
                      ? (_openBlock$1(), _createBlock$1(_component_VCardText, {
                          key: 0,
                          class: "text-caption text-medium-emphasis"
                        }, {
                          default: _withCtx$1(() => [...(_cache[32] || (_cache[32] = [
                            _createTextVNode(" 未启用时只用 ffprobe 探测：编码、分辨率、码率、HDR 与 REMUX 判定都不受影响； ", -1),
                            _createElementVNode$1("strong", null, "但蓝光原盘的字幕与音轨语言识别不出来", -1),
                            _createTextVNode("， CNSUB（中字）与国配相关规则层会缺一半依据，判定可能退化为“需人工确认”。 需要区分中字/国配时再打开此开关。 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock$1(), _createBlock$1(_component_VCardText, { key: 1 }, {
                          default: _withCtx$1(() => [
                            _createElementVNode$1("div", _hoisted_4$1, [
                              _cache[33] || (_cache[33] = _createElementVNode$1("div", { class: "font-weight-medium mb-1" }, "作用（不装也能用，但字幕与音轨语言会缺）", -1)),
                              _cache[34] || (_cache[34] = _createElementVNode$1("div", null, [
                                _createTextVNode("· "),
                                _createElementVNode$1("strong", null, "蓝光 m2ts 的轨道语言"),
                                _createTextVNode("：ffprobe 不解析蓝光 PMT 语言描述符（实测语言字段全为空）， 只有 mkvmerge 能读出 "),
                                _createElementVNode$1("code", null, "sub chi"),
                                _createTextVNode("、"),
                                _createElementVNode$1("code", null, "dts hd ma chi"),
                                _createTextVNode(" 这类信息。")
                              ], -1)),
                              _cache[35] || (_cache[35] = _createElementVNode$1("div", null, "· 拿不到语言时，规则组里的 CNSUB（中字）、SPECSUB（特效字幕）与国配层都无法判定， 带有中字的版本可能被当作“无中字”处理。", -1)),
                              _createElementVNode$1("div", _hoisted_5$1, " 当前版本：" + _toDisplayString$1(mkvtoolnix.value.version || '未安装'), 1),
                              (mkvtoolnix.value.hint)
                                ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_6$1, _toDisplayString$1(mkvtoolnix.value.hint), 1))
                                : _createCommentVNode$1("", true)
                            ]),
                            _createVNode$1(_component_VTextField, {
                              modelValue: form.value.mkvtoolnix_dir,
                              "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.mkvtoolnix_dir) = $event)),
                              label: "MKVToolNix 安装目录",
                              density: "compact",
                              "hide-details": "",
                              placeholder: "/config/tools/mkvtoolnix",
                              class: "mb-1",
                              onBlur: refreshMkvToolnix
                            }, null, 8, ["modelValue"]),
                            _cache[43] || (_cache[43] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mb-2" }, [
                              _createTextVNode(" 默认 "),
                              _createElementVNode$1("code", null, "/config/tools/mkvtoolnix"),
                              _createTextVNode("（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别； 在线安装与离线解包都会装到这里。改成其他路径需先保存设置才会生效。 ")
                            ], -1)),
                            _createElementVNode$1("div", _hoisted_7$1, [
                              (mkvtoolnix.value.x86_64)
                                ? (_openBlock$1(), _createBlock$1(_component_VBtn, {
                                    key: 0,
                                    size: "small",
                                    color: "primary",
                                    variant: "flat",
                                    "prepend-icon": "mdi-download",
                                    loading: mkvtoolnixLoading.value,
                                    onClick: _cache[9] || (_cache[9] = $event => (doInstallMkvToolnix('online')))
                                  }, {
                                    default: _withCtx$1(() => [...(_cache[36] || (_cache[36] = [
                                      _createTextVNode("在线安装", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["loading"]))
                                : _createCommentVNode$1("", true),
                              _createVNode$1(_component_VBtn, {
                                size: "small",
                                variant: "tonal",
                                "prepend-icon": "mdi-package-variant",
                                loading: mkvtoolnixLoading.value,
                                onClick: _cache[10] || (_cache[10] = $event => (doInstallMkvToolnix('offline')))
                              }, {
                                default: _withCtx$1(() => [...(_cache[37] || (_cache[37] = [
                                  _createTextVNode("从安装目录解包安装", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode$1(_component_VBtn, {
                                size: "small",
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                onClick: refreshMkvToolnix
                              }, {
                                default: _withCtx$1(() => [...(_cache[38] || (_cache[38] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              })
                            ]),
                            (mkvtoolnixMessage.value)
                              ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                  key: 0,
                                  type: "info",
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mb-2"
                                }, {
                                  default: _withCtx$1(() => [
                                    _createTextVNode(_toDisplayString$1(mkvtoolnixMessage.value), 1)
                                  ]),
                                  _: 1
                                }))
                              : _createCommentVNode$1("", true),
                            _createVNode$1(_component_VExpansionPanels, {
                              variant: "accordion",
                              flat: ""
                            }, {
                              default: _withCtx$1(() => [
                                (mkvtoolnix.value.x86_64)
                                  ? (_openBlock$1(), _createBlock$1(_component_VExpansionPanel, { key: 0 }, {
                                      default: _withCtx$1(() => [
                                        _createVNode$1(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                          default: _withCtx$1(() => [...(_cache[39] || (_cache[39] = [
                                            _createTextVNode("在线安装（仅 x86_64）", -1)
                                          ]))]),
                                          _: 1
                                        }),
                                        _createVNode$1(_component_VExpansionPanelText, { class: "text-caption" }, {
                                          default: _withCtx$1(() => [...(_cache[40] || (_cache[40] = [
                                            _createElementVNode$1("div", null, "1. 点上面的「在线安装」，插件会通过 MoviePilot 设置里的代理下载官方 AppImage。", -1),
                                            _createElementVNode$1("div", null, [
                                              _createTextVNode("2. 下载地址："),
                                              _createElementVNode$1("code", null, "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                              _createTextVNode("（默认尝试 104.0、103.0）。")
                                            ], -1),
                                            _createElementVNode$1("div", null, [
                                              _createTextVNode("3. 下载后自动解包到 "),
                                              _createElementVNode$1("code", null, "/config/tools/mkvtoolnix"),
                                              _createTextVNode("，该目录在持久化卷上，容器重建不会丢失。")
                                            ], -1),
                                            _createElementVNode$1("div", { class: "text-medium-emphasis mt-1" }, "直连官方源通常只有十几 KB/s，务必确认 MoviePilot 已配置代理，否则会非常慢。", -1)
                                          ]))]),
                                          _: 1
                                        })
                                      ]),
                                      _: 1
                                    }))
                                  : _createCommentVNode$1("", true),
                                _createVNode$1(_component_VExpansionPanel, null, {
                                  default: _withCtx$1(() => [
                                    _createVNode$1(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                      default: _withCtx$1(() => [...(_cache[41] || (_cache[41] = [
                                        _createTextVNode("离线安装（x86_64 / ARM 通用）", -1)
                                      ]))]),
                                      _: 1
                                    }),
                                    _createVNode$1(_component_VExpansionPanelText, { class: "text-caption" }, {
                                      default: _withCtx$1(() => [...(_cache[42] || (_cache[42] = [
                                        _createElementVNode$1("div", { class: "font-weight-medium mb-1" }, "x86_64", -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("在能上网的电脑打开 "),
                                          _createElementVNode$1("a", {
                                            href: "https://mkvtoolnix.download/downloads.html",
                                            target: "_blank",
                                            rel: "noopener"
                                          }, "mkvtoolnix.download/downloads.html"),
                                          _createTextVNode("，")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("下载 “Linux AppImage” 的 "),
                                          _createElementVNode$1("code", null, "MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                          _createTextVNode("，")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("把它放进 "),
                                          _createElementVNode$1("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode("，再点上面的「从安装目录解包安装」。")
                                        ], -1),
                                        _createElementVNode$1("div", { class: "font-weight-medium mt-2 mb-1" }, "ARM（aarch64 / armv7）", -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("官方"),
                                          _createElementVNode$1("strong", null, "不提供"),
                                          _createTextVNode(" ARM 的 AppImage，需要下载发行版软件包：")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("· Debian / Ubuntu："),
                                          _createElementVNode$1("code", null, "pkgs.org"),
                                          _createTextVNode(" 搜 mkvtoolnix，下载 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix_*_arm64.deb"),
                                          _createTextVNode("（或 armhf）")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("· Alpine："),
                                          _createElementVNode$1("code", null, "dl-cdn.alpinelinux.org"),
                                          _createTextVNode(" 对应版本目录下取 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix-*.apk")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("· Arch Linux ARM："),
                                          _createElementVNode$1("code", null, "archlinuxarm.org"),
                                          _createTextVNode(" 的 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix-*.pkg.tar.*")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode("解包 deb："),
                                          _createElementVNode$1("code", null, "ar x 包.deb && tar -xf data.tar.*"),
                                          _createTextVNode("，把 "),
                                          _createElementVNode$1("code", null, "usr/bin/mkvmerge"),
                                          _createTextVNode("、"),
                                          _createElementVNode$1("code", null, "mkvextract"),
                                          _createTextVNode(" 和 "),
                                          _createElementVNode$1("code", null, "usr/lib/*"),
                                          _createTextVNode(" 里的 "),
                                          _createElementVNode$1("code", null, "lib*.so*"),
                                          _createTextVNode(" 复制到 "),
                                          _createElementVNode$1("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode("（库放 "),
                                          _createElementVNode$1("code", null, "lib/"),
                                          _createTextVNode(" 子目录）。")
                                        ], -1),
                                        _createElementVNode$1("div", { class: "mt-2 text-medium-emphasis" }, [
                                          _createTextVNode(" 也可以直接在容器里用发行版包管理器安装（如 "),
                                          _createElementVNode$1("code", null, "apk add mkvtoolnix"),
                                          _createTextVNode("），插件会自动回退到系统 PATH 里的 mkvmerge；但容器重建后需要重装。 ")
                                        ], -1)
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
                        }))
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode$1(_component_VWindowItem, { value: "media" }, {
              default: _withCtx$1(() => [
                (loadError.value)
                  ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                      key: 0,
                      type: "error",
                      variant: "tonal",
                      class: "mb-3",
                      density: "compact"
                    }, {
                      default: _withCtx$1(() => [
                        _createTextVNode(_toDisplayString$1(loadError.value), 1)
                      ]),
                      _: 1
                    }))
                  : _createCommentVNode$1("", true),
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[44] || (_cache[44] = [
                        _createTextVNode("扫描范围", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _cache[50] || (_cache[50] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mb-2" }, " 每个映射组把「设定-规则-优先级规则组」里的一个规则组与「设定-目录」里的一个媒体库目录绑定； 同一部电影的原盘（BDMV 原盘目录或 ISO 镜像）与单文件按该规则组层级比对。 规则组或目录变化后重新打开本页即可看到最新选项。 ", -1)),
                        _createVNode$1(_component_VCard, {
                          variant: "outlined",
                          class: "mapping-card"
                        }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCardTitle, { class: "text-subtitle-2 d-flex align-center" }, {
                              default: _withCtx$1(() => [
                                _cache[45] || (_cache[45] = _createTextVNode(" 规则组 ↔ 媒体库目录 映射 ", -1)),
                                _createVNode$1(_component_VSpacer),
                                _createElementVNode$1("span", _hoisted_8$1, "共 " + _toDisplayString$1(mappingCount.value) + " 组", 1)
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCardText, null, {
                              default: _withCtx$1(() => [
                                (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(form.value.mappings, (row, index) => {
                                  return (_openBlock$1(), _createBlock$1(_component_VRow, {
                                    key: index,
                                    align: "center"
                                  }, {
                                    default: _withCtx$1(() => [
                                      _createVNode$1(_component_VCol, {
                                        cols: "12",
                                        md: "2"
                                      }, {
                                        default: _withCtx$1(() => [
                                          _createVNode$1(_component_VSwitch, {
                                            modelValue: row.enabled,
                                            "onUpdate:modelValue": $event => ((row.enabled) = $event),
                                            label: "启用",
                                            "hide-details": "",
                                            density: "compact"
                                          }, null, 8, ["modelValue", "onUpdate:modelValue"])
                                        ]),
                                        _: 2
                                      }, 1024),
                                      _createVNode$1(_component_VCol, {
                                        cols: "12",
                                        md: "5"
                                      }, {
                                        default: _withCtx$1(() => [
                                          _createVNode$1(_component_VSelect, {
                                            modelValue: row.rule_group,
                                            "onUpdate:modelValue": $event => ((row.rule_group) = $event),
                                            label: "优先级规则组",
                                            items: ruleGroups.value,
                                            clearable: "",
                                            density: "compact",
                                            "hide-details": ""
                                          }, null, 8, ["modelValue", "onUpdate:modelValue", "items"])
                                        ]),
                                        _: 2
                                      }, 1024),
                                      _createVNode$1(_component_VCol, {
                                        cols: "12",
                                        md: "4"
                                      }, {
                                        default: _withCtx$1(() => [
                                          _createVNode$1(_component_VSelect, {
                                            modelValue: row.media_directory,
                                            "onUpdate:modelValue": $event => ((row.media_directory) = $event),
                                            label: "媒体库目录",
                                            items: libraries.value,
                                            clearable: "",
                                            density: "compact",
                                            "hide-details": ""
                                          }, null, 8, ["modelValue", "onUpdate:modelValue", "items"])
                                        ]),
                                        _: 2
                                      }, 1024),
                                      _createVNode$1(_component_VCol, {
                                        cols: "12",
                                        md: "1"
                                      }, {
                                        default: _withCtx$1(() => [
                                          _createVNode$1(_component_VBtn, {
                                            icon: "mdi-delete",
                                            variant: "text",
                                            color: "error",
                                            size: "small",
                                            onClick: $event => (removeMapping(index))
                                          }, null, 8, ["onClick"])
                                        ]),
                                        _: 2
                                      }, 1024)
                                    ]),
                                    _: 2
                                  }, 1024))
                                }), 128)),
                                (!mappingCount.value)
                                  ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                      key: 0,
                                      type: "warning",
                                      variant: "tonal",
                                      density: "compact",
                                      class: "mt-2"
                                    }, {
                                      default: _withCtx$1(() => [...(_cache[46] || (_cache[46] = [
                                        _createTextVNode(" 尚未配置映射组：点击“生成映射组”按现有电影类媒体库目录生成。 ", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : _createCommentVNode$1("", true)
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createElementVNode$1("div", _hoisted_9$1, [
                          _createVNode$1(_component_VBtn, {
                            color: "primary",
                            variant: "tonal",
                            size: "small",
                            "prepend-icon": "mdi-plus",
                            onClick: addMapping
                          }, {
                            default: _withCtx$1(() => [...(_cache[47] || (_cache[47] = [
                              _createTextVNode("添加映射组", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode$1(_component_VBtn, {
                            color: "secondary",
                            variant: "tonal",
                            size: "small",
                            "prepend-icon": "mdi-auto-fix",
                            onClick: generateMappings
                          }, {
                            default: _withCtx$1(() => [...(_cache[48] || (_cache[48] = [
                              _createTextVNode("生成映射组", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode$1(_component_VBtn, {
                            color: "secondary",
                            variant: "outlined",
                            size: "small",
                            "prepend-icon": "mdi-link-variant",
                            onClick: applyMappings
                          }, {
                            default: _withCtx$1(() => [...(_cache[49] || (_cache[49] = [
                              _createTextVNode("应用映射组", -1)
                            ]))]),
                            _: 1
                          })
                        ]),
                        _cache[51] || (_cache[51] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " “应用映射组”只提交映射组表格；其余开关、清理模式、周期与排除路径请用“保存设置”一并保存。 ", -1)),
                        _createVNode$1(_component_VRow, { class: "mt-3" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, { cols: "12" }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VTextarea, {
                                  modelValue: form.value.exclude_paths,
                                  "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((form.value.exclude_paths) = $event)),
                                  label: "排除路径",
                                  rows: "2",
                                  placeholder: "每行一个目录",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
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
                })
              ]),
              _: 1
            }),
            _createVNode$1(_component_VWindowItem, { value: "scan" }, {
              default: _withCtx$1(() => [
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[52] || (_cache[52] = [
                        _createTextVNode("检查周期", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createElementVNode$1("div", _hoisted_10$1, [
                          _createVNode$1(_component_VTextField, {
                            "model-value": cronText.value,
                            readonly: "",
                            density: "comfortable",
                            "hide-details": "",
                            "append-inner-icon": "mdi-clock-outline",
                            "onClick:control": _cache[12] || (_cache[12] = $event => (cronOpen.value = !cronOpen.value)),
                            "onClick:appendInner": _cache[13] || (_cache[13] = $event => (cronOpen.value = !cronOpen.value))
                          }, null, 8, ["model-value"]),
                          _createVNode$1(_component_VExpandTransition, null, {
                            default: _withCtx$1(() => [
                              (cronOpen.value)
                                ? (_openBlock$1(), _createBlock$1(_component_VCard, {
                                    key: 0,
                                    variant: "outlined",
                                    class: "mt-2 cron-panel"
                                  }, {
                                    default: _withCtx$1(() => [
                                      _createVNode$1(_component_VCardText, { class: "pa-2" }, {
                                        default: _withCtx$1(() => [
                                          _createVNode$1(_component_VCronVuetify, {
                                            "model-value": cronValue5.value,
                                            "custom-locale": cronLocale,
                                            locale: "zh-cn",
                                            "onUpdate:modelValue": onCronChange
                                          }, null, 8, ["model-value"])
                                        ]),
                                        _: 1
                                      })
                                    ]),
                                    _: 1
                                  }))
                                : _createCommentVNode$1("", true)
                            ]),
                            _: 1
                          })
                        ])
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }),
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[53] || (_cache[53] = [
                        _createTextVNode("扫描与清理", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VRow, { dense: "" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSelect, {
                                  modelValue: form.value.clean_mode,
                                  "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((form.value.clean_mode) = $event)),
                                  label: "清理模式",
                                  items: [
                      { title: '自动清理（扫描后直接删除低优先级版本）', value: 'auto' },
                      { title: '手动清理（在详情页确认后点击清理）', value: 'manual' },
                    ],
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.delete_loser_torrent,
                                  "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((form.value.delete_loser_torrent) = $event)),
                                  label: "清理淘汰版本源文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.delete_winner_source,
                                  "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((form.value.delete_winner_source) = $event)),
                                  label: "清理保留版本源文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, { cols: "12" }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.clean_orphan_nfo,
                                  "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((form.value.clean_orphan_nfo) = $event)),
                                  label: "扫描时删除没有对应视频的冗余 NFO",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[54] || (_cache[54] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, [
                                  _createTextVNode(" 同一部电影换版本后，旧版本的 NFO 常留在目录里，例如目录中已有 "),
                                  _createElementVNode$1("code", null, "下水道 (1957).mkv"),
                                  _createTextVNode("，旁边还躺着 "),
                                  _createElementVNode$1("code", null, "下水道 (1957) 1080p PCM.nfo"),
                                  _createTextVNode("。 这类文件已经不对应任何视频，却会让按文件名识别版本的插件误以为存在第二个版本， 从而出现“重复”误报。"),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 开启后，每次扫描会检查每个电影目录：以正片文件名为基准，把“去掉 1080p/2160p、H.265、 DTSHD-MA、TrueHD、Atmos 等规格后缀后与正片同名”的多余 NFO 视为残留并删除。"),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 保护规则：与正片同名的 NFO 始终保留；目录里没有任何正片、或只有原盘结构时不做处理； 无关的 NFO（片名不同）不会被删除；字幕与图片一律不动。"),
                                  _createElementVNode$1("br"),
                                  _createTextVNode(" 默认关闭。开启后删除不可撤销，建议先手动核对几个目录再决定是否常开。 ")
                                ], -1))
                              ]),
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
                }),
                _createVNode$1(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx$1(() => [...(_cache[55] || (_cache[55] = [
                        _createTextVNode("实时监控与自动执行", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VRow, null, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.realtime,
                                  "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((form.value.realtime) = $event)),
                                  label: "实时监控新入库电影",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[56] || (_cache[56] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 开启后 MoviePilot 整理入库完成会立即检查该电影目录是否同时存在原盘（含 ISO 镜像）与单文件， 并每分钟扫描映射组目录中刚有写入变化的电影目录兜底；只检查单个目录，不会触发全库扫描。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [...(_cache[57] || (_cache[57] = [
                                _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 监控到重复后通知沿用「扫描完成」与「自动/手动整理完成」模板； 刚写入或有转封装中间文件的目录会等稳定后再判断，避免误判。 ", -1)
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
                })
              ]),
              _: 1
            })
          ]),
          _: 1
        }, 8, ["modelValue"])
      ]),
      _: 1
    })
  ]))
}
}

};
const SettingsPane = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-e6ac6baf"]]);

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,mergeProps:_mergeProps,toDisplayString:_toDisplayString,withCtx:_withCtx,renderList:_renderList,Fragment:_Fragment,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,normalizeClass:_normalizeClass,createBlock:_createBlock} = await importShared('vue');


const _hoisted_1 = { class: "mdl-page" };
const _hoisted_2 = { class: "mdl-top" };
const _hoisted_3 = { class: "mdl-identity" };
const _hoisted_4 = { class: "mdl-mobile-selected" };
const _hoisted_5 = { class: "mdl-layout" };
const _hoisted_6 = { class: "mdl-rail" };
const _hoisted_7 = { class: "mdl-rail-list" };
const _hoisted_8 = ["aria-pressed", "onClick"];
const _hoisted_9 = {
  key: 0,
  class: "mdl-badge"
};
const _hoisted_10 = {
  key: 1,
  class: "mdl-count"
};
const _hoisted_11 = { class: "mdl-rail-foot" };
const _hoisted_12 = { class: "mdl-foot-value" };
const _hoisted_13 = { class: "mdl-foot-value" };
const _hoisted_14 = { class: "mdl-workspace" };

const {computed,onMounted,onUnmounted,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'AppPage',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  navKey: { type: String, default: 'main' },
},
  setup(__props) {

/**
 * 插件侧栏入口：左侧为分区导航（桌面），移动端折叠为顶部下拉。
 * 分区：总览、待清理、待人工对比、检查明细、设置。
 */
const props = __props;

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'pending', title: '待清理', icon: 'mdi-delete-sweep-outline' },
  { key: 'review', title: '待人工对比', icon: 'mdi-compare-horizontal' },
  { key: 'detail', title: '检查明细', icon: 'mdi-movie-open-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
];

const active = ref('overview');
const report = ref({});
const pendingCount = ref(0);
const reviewCount = ref(0);
const progress = ref({ running: false });
let timer = null;

setApi(props.api);

computed(() => (SECTIONS.find(s => s.key === active.value) || {}).title || '');

/**
 * 侧栏底部「最近检查」显示的最近一次扫描时间。
 */
const lastCheck = computed(() => (report.value && report.value.time) || '尚未扫描');

/**
 * 侧栏底部「运行状态」：扫描中 / 空闲。
 */
const runningText = computed(() => (progress.value && progress.value.running ? '扫描中' : '空闲'));

function goto(key) {
  if (SECTIONS.some(s => s.key === key)) active.value = key;
}

/**
 * 读取页面数据，更新侧栏的数量角标与状态信息。
 */
async function loadStatus() {
  try {
    const data = await loadPageData();
    report.value = (data && data.report) || {};
    pendingCount.value = ((data && data.pending) || []).length;
    reviewCount.value = (((data && data.review) || []).length) + (((data && data.review_extra) || []).length);
    progress.value = (data && data.progress) || { running: false };
    if (progress.value && progress.value.running) startPolling();
    else stopPolling();
  } catch (err) {
    // 侧栏状态读取失败不影响页面使用
  }
}

/**
 * 扫描运行中每 3 秒刷新一次侧栏状态。
 */
function startPolling() {
  if (timer) return
  timer = window.setInterval(async () => {
    try {
      const data = await loadPageData();
      report.value = (data && data.report) || {};
      pendingCount.value = ((data && data.pending) || []).length;
      reviewCount.value = (((data && data.review) || []).length) + (((data && data.review_extra) || []).length);
      progress.value = (data && data.progress) || { running: false };
      if (!(progress.value && progress.value.running)) stopPolling();
    } catch (err) {
      // 单次失败不中断轮询
    }
  }, 3000);
}

/**
 * 停止轮询。
 */
function stopPolling() {
  if (timer) {
    window.clearInterval(timer);
    timer = null;
  }
}

onMounted(loadStatus);
onUnmounted(stopPolling);

return (_ctx, _cache) => {
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_list_item = _resolveComponent("v-list-item");
  const _component_v_select = _resolveComponent("v-select");

  return (_openBlock(), _createBlock(PluginBoundary, null, {
    default: _withCtx(() => [
      _createElementVNode("div", _hoisted_1, [
        _createElementVNode("header", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _createVNode(_component_v_icon, {
              icon: "mdi-filter-remove-outline",
              color: "primary",
              size: "28"
            }),
            _cache[1] || (_cache[1] = _createElementVNode("div", null, [
              _createElementVNode("h1", null, "重复清理"),
              _createElementVNode("p", null, "同一部电影同时存在多个版本（蓝光原盘目录、ISO 镜像、单文件视频，或其中任意组合）时，按选定的优先级规则组保留最高优先级版本")
            ], -1))
          ])
        ]),
        _createVNode(_component_v_select, {
          class: "mdl-mobile-select",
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
            _createElementVNode("span", _hoisted_4, _toDisplayString(item.raw.title), 1)
          ]),
          _: 1
        }, 8, ["model-value"]),
        _createElementVNode("div", _hoisted_5, [
          _createElementVNode("aside", _hoisted_6, [
            _cache[4] || (_cache[4] = _createElementVNode("div", { class: "mdl-rail-head" }, [
              _createElementVNode("span", { class: "text-subtitle-2" }, "分区")
            ], -1)),
            _createElementVNode("div", _hoisted_7, [
              (_openBlock(), _createElementBlock(_Fragment, null, _renderList(SECTIONS, (section) => {
                return _createElementVNode("button", {
                  key: section.key,
                  type: "button",
                  class: _normalizeClass(["mdl-rail-item", { 'mdl-rail-item--active': section.key === active.value }]),
                  "aria-pressed": section.key === active.value,
                  onClick: $event => (active.value = section.key)
                }, [
                  _createVNode(_component_v_icon, {
                    icon: section.icon,
                    size: "20"
                  }, null, 8, ["icon"]),
                  _createElementVNode("span", null, _toDisplayString(section.title), 1),
                  (section.key === 'pending' && pendingCount.value)
                    ? (_openBlock(), _createElementBlock("span", _hoisted_9, _toDisplayString(pendingCount.value), 1))
                    : (section.key === 'review' && reviewCount.value)
                      ? (_openBlock(), _createElementBlock("span", _hoisted_10, _toDisplayString(reviewCount.value), 1))
                      : _createCommentVNode("", true)
                ], 10, _hoisted_8)
              }), 64))
            ]),
            _createElementVNode("div", _hoisted_11, [
              _cache[2] || (_cache[2] = _createElementVNode("div", { class: "mdl-foot-label" }, "最近检查", -1)),
              _createElementVNode("div", _hoisted_12, _toDisplayString(lastCheck.value), 1),
              _cache[3] || (_cache[3] = _createElementVNode("div", { class: "mdl-foot-label mt-1" }, "运行状态", -1)),
              _createElementVNode("div", _hoisted_13, _toDisplayString(runningText.value), 1)
            ])
          ]),
          _createElementVNode("main", _hoisted_14, [
            (active.value === 'overview')
              ? (_openBlock(), _createBlock(OverviewPane, {
                  key: 0,
                  api: __props.api,
                  "plugin-id": __props.pluginId,
                  onGoto: goto
                }, null, 8, ["api", "plugin-id"]))
              : (active.value === 'pending')
                ? (_openBlock(), _createBlock(PendingPane, {
                    key: 1,
                    api: __props.api,
                    "plugin-id": __props.pluginId,
                    onGoto: goto
                  }, null, 8, ["api", "plugin-id"]))
                : (active.value === 'review')
                  ? (_openBlock(), _createBlock(ReviewPane, {
                      key: 2,
                      api: __props.api,
                      "plugin-id": __props.pluginId,
                      onGoto: goto
                    }, null, 8, ["api", "plugin-id"]))
                  : (active.value === 'detail')
                    ? (_openBlock(), _createBlock(DetailPane, {
                        key: 3,
                        api: __props.api,
                        "plugin-id": __props.pluginId
                      }, null, 8, ["api", "plugin-id"]))
                    : (_openBlock(), _createBlock(SettingsPane, {
                        key: 4,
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
const AppPage = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-8d90a721"]]);

export { AppPage as default };
