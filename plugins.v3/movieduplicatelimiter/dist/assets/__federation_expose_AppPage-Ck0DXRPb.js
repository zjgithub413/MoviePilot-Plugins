import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, l as loadPageData, r as rescan, c as clean, a as reviewConvert, b as reviewSkip, d as reviewChoose, s as setApi, S as SettingsPane } from './SettingsPane-Dz7mFCrA.js';

/**
 * 错误边界：插件内部渲染出错时只在自己区域内提示，绝不冒泡到宿主前端。
 *
 * 宿主前端把插件组件当作普通组件挂载，插件抛出未捕获异常时整个 Vue 应用会卸载，
 * 表现为页面跳回登录界面。这一层负责兜住，并把崩溃现场写进 sessionStorage，
 * 这样即使页面被踢走，下次打开也能看到上次崩溃的原因。
 */
const {defineComponent,onErrorCaptured,onMounted: onMounted$5,ref: ref$5} = await importShared('vue');


const STORAGE_KEY = 'mdl.lastError';
const failure = ref$5(null);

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

const _sfc_main$5 = defineComponent({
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

    onMounted$5(() => {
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

const {toDisplayString:_toDisplayString$5,createElementVNode:_createElementVNode$5,openBlock:_openBlock$5,createElementBlock:_createElementBlock$5,createCommentVNode:_createCommentVNode$5,createTextVNode:_createTextVNode$4,resolveComponent:_resolveComponent$5,withCtx:_withCtx$5,createVNode:_createVNode$5,renderSlot:_renderSlot} = await importShared('vue');


const _hoisted_1$5 = {
  key: 0,
  class: "mdl-fallback"
};
const _hoisted_2$5 = { class: "mdl-fallback__message" };
const _hoisted_3$5 = { class: "mdl-fallback__hint" };
const _hoisted_4$5 = {
  key: 0,
  class: "mdl-fallback__stack"
};
const _hoisted_5$5 = { class: "mdl-fallback__actions" };

function _sfc_render(_ctx, _cache, $props, $setup, $data, $options) {
  const _component_v_btn = _resolveComponent$5("v-btn");
  const _component_v_alert = _resolveComponent$5("v-alert");

  return (_ctx.failure)
    ? (_openBlock$5(), _createElementBlock$5("div", _hoisted_1$5, [
        _createVNode$5(_component_v_alert, {
          type: "error",
          variant: "tonal"
        }, {
          default: _withCtx$5(() => [
            _cache[2] || (_cache[2] = _createTextVNode$4(" 重复清理页面渲染出错，已隔离，不影响其它页面。 ", -1)),
            _createElementVNode$5("div", _hoisted_2$5, _toDisplayString$5(_ctx.failure.message), 1),
            _createElementVNode$5("div", _hoisted_3$5, _toDisplayString$5(_ctx.hintOf(_ctx.failure.message)), 1),
            (_ctx.failure.stack)
              ? (_openBlock$5(), _createElementBlock$5("pre", _hoisted_4$5, _toDisplayString$5(_ctx.failure.stack), 1))
              : _createCommentVNode$5("", true),
            _createElementVNode$5("div", _hoisted_5$5, [
              _createVNode$5(_component_v_btn, {
                size: "small",
                variant: "tonal",
                onClick: _ctx.reset
              }, {
                default: _withCtx$5(() => [...(_cache[0] || (_cache[0] = [
                  _createTextVNode$4("重试", -1)
                ]))]),
                _: 1
              }, 8, ["onClick"]),
              _createVNode$5(_component_v_btn, {
                size: "small",
                variant: "text",
                onClick: _ctx.reload
              }, {
                default: _withCtx$5(() => [...(_cache[1] || (_cache[1] = [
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
const PluginBoundary = /*#__PURE__*/_export_sfc(_sfc_main$5, [['render',_sfc_render],['__scopeId',"data-v-823097b1"]]);

const {createElementVNode:_createElementVNode$4,createTextVNode:_createTextVNode$3,resolveComponent:_resolveComponent$4,withCtx:_withCtx$4,createVNode:_createVNode$4,toDisplayString:_toDisplayString$4,openBlock:_openBlock$4,createBlock:_createBlock$4,createCommentVNode:_createCommentVNode$4,createElementBlock:_createElementBlock$4} = await importShared('vue');


const _hoisted_1$4 = { class: "pane" };
const _hoisted_2$4 = { class: "pane-head" };
const _hoisted_3$4 = { class: "pane-actions" };
const _hoisted_4$4 = { class: "progress-row" };
const _hoisted_5$4 = { class: "progress-head" };
const _hoisted_6$4 = { class: "progress-label" };
const _hoisted_7$4 = { class: "progress-percent" };
const _hoisted_8$4 = { class: "progress-text" };
const _hoisted_9$4 = { class: "stat-grid" };
const _hoisted_10$4 = { class: "stat-value" };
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

const {computed: computed$4,onBeforeUnmount,onMounted: onMounted$4,ref: ref$4} = await importShared('vue');


const _sfc_main$4 = {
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

const localData = ref$4(props.data || {});
const loading = ref$4(false);
const scanning = ref$4(false);
const error = ref$4('');
const message = ref$4('');
let timer = null;

const report = computed$4(() => (localData.value && localData.value.report) || {});
const pending = computed$4(() => (localData.value && localData.value.pending) || []);
const review = computed$4(() => (localData.value && localData.value.review) || []);
const reviewExtra = computed$4(() => (localData.value && localData.value.review_extra) || []);
const progress = computed$4(() => (localData.value && localData.value.progress) || {});
const summary = computed$4(() => {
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

const progressText = computed$4(() => {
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

onMounted$4(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data;
  else await load();
  if (progress.value && progress.value.running) startPolling();
});

onBeforeUnmount(() => stopPolling());

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$4("v-btn");
  const _component_v_alert = _resolveComponent$4("v-alert");
  const _component_v_card_title = _resolveComponent$4("v-card-title");
  const _component_v_progress_linear = _resolveComponent$4("v-progress-linear");
  const _component_v_card_text = _resolveComponent$4("v-card-text");
  const _component_v_card = _resolveComponent$4("v-card");

  return (_openBlock$4(), _createElementBlock$4("section", _hoisted_1$4, [
    _createElementVNode$4("div", _hoisted_2$4, [
      _cache[4] || (_cache[4] = _createElementVNode$4("div", null, [
        _createElementVNode$4("h2", null, "总览"),
        _createElementVNode$4("p", null, "同一部电影同时存在多个版本时，按规则组保留优先级最高的版本")
      ], -1)),
      _createElementVNode$4("div", _hoisted_3$4, [
        _createVNode$4(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$4(() => [...(_cache[2] || (_cache[2] = [
            _createTextVNode$3("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$4(_component_v_btn, {
          color: "primary",
          variant: "tonal",
          "prepend-icon": "mdi-radar",
          loading: scanning.value,
          disabled: progress.value.running,
          onClick: doScan
        }, {
          default: _withCtx$4(() => [...(_cache[3] || (_cache[3] = [
            _createTextVNode$3(" 立即扫描 ", -1)
          ]))]),
          _: 1
        }, 8, ["loading", "disabled"])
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
    (progress.value.running)
      ? (_openBlock$4(), _createBlock$4(_component_v_card, {
          key: 2,
          variant: "tonal",
          class: "block"
        }, {
          default: _withCtx$4(() => [
            _createVNode$4(_component_v_card_title, { class: "block-title" }, {
              default: _withCtx$4(() => [...(_cache[5] || (_cache[5] = [
                _createTextVNode$3("当前任务", -1)
              ]))]),
              _: 1
            }),
            _createVNode$4(_component_v_card_text, null, {
              default: _withCtx$4(() => [
                _createElementVNode$4("div", _hoisted_4$4, [
                  _createElementVNode$4("div", _hoisted_5$4, [
                    _createElementVNode$4("span", _hoisted_6$4, "正在扫描：" + _toDisplayString$4(progressText.value), 1),
                    _createElementVNode$4("span", _hoisted_7$4, _toDisplayString$4(progress.value.percent || 0) + "%", 1)
                  ]),
                  _createVNode$4(_component_v_progress_linear, {
                    "model-value": progress.value.percent || 0,
                    indeterminate: !progress.value.total,
                    height: "10",
                    rounded: "",
                    color: "primary"
                  }, null, 8, ["model-value", "indeterminate"]),
                  _createElementVNode$4("div", _hoisted_8$4, _toDisplayString$4(progress.value.done || 0) + " / " + _toDisplayString$4(progress.value.total || '…'), 1)
                ])
              ]),
              _: 1
            })
          ]),
          _: 1
        }))
      : _createCommentVNode$4("", true),
    _createElementVNode$4("div", _hoisted_9$4, [
      _createVNode$4(_component_v_card, {
        variant: "flat",
        class: "stat-card",
        onClick: _cache[0] || (_cache[0] = $event => (emit('goto', 'pending')))
      }, {
        default: _withCtx$4(() => [
          _cache[6] || (_cache[6] = _createElementVNode$4("div", { class: "stat-label" }, "待清理", -1)),
          _createElementVNode$4("div", _hoisted_10$4, _toDisplayString$4(summary.value.pending), 1),
          _cache[7] || (_cache[7] = _createElementVNode$4("div", { class: "stat-hint" }, "手动清理模式下需确认后删除", -1))
        ]),
        _: 1
      }),
      _createVNode$4(_component_v_card, {
        variant: "flat",
        class: "stat-card",
        onClick: _cache[1] || (_cache[1] = $event => (emit('goto', 'review')))
      }, {
        default: _withCtx$4(() => [
          _cache[8] || (_cache[8] = _createElementVNode$4("div", { class: "stat-label" }, "待人工对比", -1)),
          _createElementVNode$4("div", _hoisted_11$4, _toDisplayString$4(summary.value.review), 1),
          _createElementVNode$4("div", _hoisted_12$4, _toDisplayString$4(reviewExtra.value.length) + " 部由待清理转入", 1)
        ]),
        _: 1
      }),
      _createVNode$4(_component_v_card, {
        variant: "flat",
        class: "stat-card"
      }, {
        default: _withCtx$4(() => [
          _cache[9] || (_cache[9] = _createElementVNode$4("div", { class: "stat-label" }, "最近检查", -1)),
          _createElementVNode$4("div", _hoisted_13$4, _toDisplayString$4(summary.value.time), 1),
          _createElementVNode$4("div", _hoisted_14$4, _toDisplayString$4(summary.value.mode) + " · " + _toDisplayString$4(summary.value.mappings) + " 组映射", 1)
        ]),
        _: 1
      }),
      _createVNode$4(_component_v_card, {
        variant: "flat",
        class: "stat-card"
      }, {
        default: _withCtx$4(() => [
          _cache[10] || (_cache[10] = _createElementVNode$4("div", { class: "stat-label" }, "检查电影目录", -1)),
          _createElementVNode$4("div", _hoisted_15$3, _toDisplayString$4(summary.value.checked), 1),
          _createElementVNode$4("div", _hoisted_16$3, "重复 " + _toDisplayString$4(summary.value.duplicates) + " · 已处理 " + _toDisplayString$4(summary.value.handled), 1)
        ]),
        _: 1
      })
    ]),
    _createVNode$4(_component_v_card, {
      variant: "flat",
      class: "block"
    }, {
      default: _withCtx$4(() => [
        _createVNode$4(_component_v_card_title, { class: "block-title" }, {
          default: _withCtx$4(() => [...(_cache[11] || (_cache[11] = [
            _createTextVNode$3("清理概况", -1)
          ]))]),
          _: 1
        }),
        _createVNode$4(_component_v_card_text, null, {
          default: _withCtx$4(() => [
            _createElementVNode$4("div", _hoisted_17$3, [
              _cache[12] || (_cache[12] = _createElementVNode$4("span", null, "清理模式", -1)),
              _createElementVNode$4("strong", null, _toDisplayString$4(summary.value.mode), 1)
            ]),
            _createElementVNode$4("div", _hoisted_18$3, [
              _cache[13] || (_cache[13] = _createElementVNode$4("span", null, "映射组", -1)),
              _createElementVNode$4("strong", null, _toDisplayString$4(summary.value.mappings) + " 组", 1)
            ]),
            _createElementVNode$4("div", _hoisted_19$3, [
              _cache[14] || (_cache[14] = _createElementVNode$4("span", null, "重复条目", -1)),
              _createElementVNode$4("strong", null, _toDisplayString$4(summary.value.duplicates), 1)
            ]),
            _createElementVNode$4("div", _hoisted_20$3, [
              _cache[15] || (_cache[15] = _createElementVNode$4("span", null, "历史已清理", -1)),
              _createElementVNode$4("strong", null, _toDisplayString$4(summary.value.cleaned) + " 部", 1)
            ]),
            _createElementVNode$4("div", _hoisted_21$3, [
              _cache[16] || (_cache[16] = _createElementVNode$4("span", null, "本次已处理", -1)),
              _createElementVNode$4("strong", null, _toDisplayString$4(summary.value.handled), 1)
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
const OverviewPane = /*#__PURE__*/_export_sfc(_sfc_main$4, [['__scopeId',"data-v-821504ee"]]);

const {createElementVNode:_createElementVNode$3,createTextVNode:_createTextVNode$2,resolveComponent:_resolveComponent$3,withCtx:_withCtx$3,createVNode:_createVNode$3,toDisplayString:_toDisplayString$3,openBlock:_openBlock$3,createBlock:_createBlock$3,createCommentVNode:_createCommentVNode$3,createElementBlock:_createElementBlock$3,renderList:_renderList$3,Fragment:_Fragment$3,normalizeClass:_normalizeClass$3,withModifiers:_withModifiers$1,withKeys:_withKeys$2} = await importShared('vue');


const _hoisted_1$3 = { class: "pane" };
const _hoisted_2$3 = { class: "pane-head" };
const _hoisted_3$3 = { class: "pane-actions" };
const _hoisted_4$3 = {
  key: 2,
  class: "bulk-bar"
};
const _hoisted_5$3 = { class: "bulk-text" };
const _hoisted_6$3 = { class: "bulk-actions" };
const _hoisted_7$3 = {
  key: 3,
  class: "filter-bar"
};
const _hoisted_8$3 = {
  key: 4,
  class: "bulk-note"
};
const _hoisted_9$3 = {
  key: 5,
  class: "empty-state"
};
const _hoisted_10$3 = {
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

const {computed: computed$3,onMounted: onMounted$3,ref: ref$3,watch: watch$2} = await importShared('vue');


const _sfc_main$3 = {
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

const loading = ref$3(false);
const saving = ref$3(false);
const error = ref$3('');
const message = ref$3('');
const items = ref$3([]);
const selectedIds = ref$3([]);
const detail = ref$3(null);
const keyword = ref$3('');
const sortKey = ref$3('time');
const onlyFailed = ref$3(false);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$3(null);

const SORT_OPTIONS = [
  { title: '最近扫描在前', value: 'time' },
  { title: '影片名', value: 'title' },
];

// 按关键字与“只看失败”过滤，再按所选排序方式排列
const rows = computed$3(() => {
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

const failedCount = computed$3(() => (items.value || []).filter(i => i.status === 'failed').length);

const selectedCount = computed$3(() => selectedIds.value.filter(id => rows.value.some(r => r.id === id)).length);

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

onMounted$3(async () => {
  if (props.data && Object.keys(props.data || {}).length) applyData(props.data);
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$3("v-btn");
  const _component_v_alert = _resolveComponent$3("v-alert");
  const _component_v_spacer = _resolveComponent$3("v-spacer");
  const _component_v_text_field = _resolveComponent$3("v-text-field");
  const _component_v_select = _resolveComponent$3("v-select");
  const _component_v_switch = _resolveComponent$3("v-switch");
  const _component_v_icon = _resolveComponent$3("v-icon");
  const _component_v_card_title = _resolveComponent$3("v-card-title");
  const _component_v_divider = _resolveComponent$3("v-divider");
  const _component_v_card_text = _resolveComponent$3("v-card-text");
  const _component_v_card_actions = _resolveComponent$3("v-card-actions");
  const _component_v_card = _resolveComponent$3("v-card");
  const _component_v_dialog = _resolveComponent$3("v-dialog");

  return (_openBlock$3(), _createElementBlock$3("section", _hoisted_1$3, [
    _createElementVNode$3("div", _hoisted_2$3, [
      _cache[12] || (_cache[12] = _createElementVNode$3("div", null, [
        _createElementVNode$3("h2", null, "待清理"),
        _createElementVNode$3("p", null, "以下电影存在可清理的低优先级版本，点海报看详情后确认清理，或转入人工对比")
      ], -1)),
      _createElementVNode$3("div", _hoisted_3$3, [
        _createVNode$3(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$3(() => [...(_cache[11] || (_cache[11] = [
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
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_4$3, [
          _createElementVNode$3("span", _hoisted_5$3, "已选 " + _toDisplayString$3(selectedCount.value) + " / " + _toDisplayString$3(rows.value.length), 1),
          _createVNode$3(_component_v_spacer),
          _createElementVNode$3("div", _hoisted_6$3, [
            _createVNode$3(_component_v_btn, {
              color: "error",
              variant: "flat",
              size: "small",
              "prepend-icon": "mdi-delete-sweep",
              loading: saving.value,
              disabled: !selectedCount.value,
              onClick: cleanSelected
            }, {
              default: _withCtx$3(() => [...(_cache[13] || (_cache[13] = [
                _createTextVNode$2(" 清理已选 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"]),
            _createVNode$3(_component_v_btn, {
              color: "error",
              variant: "tonal",
              size: "small",
              "prepend-icon": "mdi-delete-forever",
              loading: saving.value,
              disabled: !rows.value.length,
              onClick: cleanAll
            }, {
              default: _withCtx$3(() => [...(_cache[14] || (_cache[14] = [
                _createTextVNode$2(" 全部清理 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"]),
            _createVNode$3(_component_v_btn, {
              color: "primary",
              variant: "tonal",
              size: "small",
              "prepend-icon": "mdi-compare-horizontal",
              loading: saving.value,
              disabled: !selectedCount.value,
              onClick: convertSelected
            }, {
              default: _withCtx$3(() => [...(_cache[15] || (_cache[15] = [
                _createTextVNode$2(" 对比已选 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"])
          ])
        ]))
      : _createCommentVNode$3("", true),
    (items.value.length)
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_7$3, [
          _createVNode$3(_component_v_text_field, {
            modelValue: keyword.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((keyword).value = $event)),
            density: "compact",
            variant: "outlined",
            "hide-details": "",
            placeholder: "搜索片名 / 目录 / 保留或删除版本",
            clearable: "",
            class: "filter-search"
          }, null, 8, ["modelValue"]),
          _createVNode$3(_component_v_select, {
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
          _createVNode$3(_component_v_switch, {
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
      : _createCommentVNode$3("", true),
    (items.value.length)
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_8$3, " 点海报右下角圆点勾选后批量执行，未勾选的电影保持不变；若系统自动判定的保留版本不对，点「对比」把影片转入待人工对比，由你手动选择要保留的文件（不会删除任何文件）。 "))
      : _createCommentVNode$3("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_9$3, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_10$3, [
            _createVNode$3(_component_v_icon, {
              icon: "mdi-inbox-outline",
              size: "44"
            }),
            _cache[16] || (_cache[16] = _createElementVNode$3("div", null, "没有待清理项目。自动清理模式下低优先级版本会在扫描时直接删除；手动清理模式下需扫描后在此确认。", -1))
          ]))
        : (!rows.value.length)
          ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_11$3, [
              _createVNode$3(_component_v_icon, {
                icon: "mdi-filter-outline",
                size: "44"
              }),
              _cache[17] || (_cache[17] = _createElementVNode$3("div", null, "没有符合条件的电影。", -1))
            ]))
          : (_openBlock$3(), _createElementBlock$3("div", _hoisted_12$3, [
              (_openBlock$3(true), _createElementBlock$3(_Fragment$3, null, _renderList$3(rows.value, (item) => {
                return (_openBlock$3(), _createElementBlock$3("article", {
                  key: item.id,
                  class: _normalizeClass$3(["poster-card", { selected: selectedIds.value.includes(item.id) }])
                }, [
                  _createElementVNode$3("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (openDetail(item)),
                    onKeyup: _withKeys$2($event => (openDetail(item)), ["enter"])
                  }, [
                    (item.poster_url)
                      ? (_openBlock$3(), _createElementBlock$3("img", {
                          key: 0,
                          src: item.poster_url,
                          alt: item.title,
                          loading: "lazy"
                        }, null, 8, _hoisted_14$3))
                      : (_openBlock$3(), _createElementBlock$3("div", _hoisted_15$2, [
                          _createVNode$3(_component_v_icon, {
                            icon: "mdi-movie-open",
                            size: "34"
                          }),
                          _createElementVNode$3("span", null, _toDisplayString$3(item.title), 1)
                        ])),
                    _createElementVNode$3("span", {
                      class: _normalizeClass$3(["poster-badge", { failed: item.status === 'failed' }])
                    }, _toDisplayString$3(item.status === 'failed' ? '清理失败' : '待清理'), 3),
                    _createElementVNode$3("span", {
                      class: _normalizeClass$3(["poster-check", { on: selectedIds.value.includes(item.id) }]),
                      onClick: _withModifiers$1($event => (toggleSelect(item)), ["stop"])
                    }, [
                      _createVNode$3(_component_v_icon, { size: "16" }, {
                        default: _withCtx$3(() => [
                          _createTextVNode$2(_toDisplayString$3(selectedIds.value.includes(item.id) ? 'mdi-check' : ''), 1)
                        ]),
                        _: 2
                      }, 1024)
                    ], 10, _hoisted_16$2)
                  ], 40, _hoisted_13$3),
                  _createElementVNode$3("div", _hoisted_17$2, [
                    _createElementVNode$3("div", {
                      class: "poster-title",
                      title: item.title
                    }, _toDisplayString$3(item.title), 9, _hoisted_18$2),
                    _createElementVNode$3("div", {
                      class: "poster-sub",
                      title: item.status === 'failed' ? item.status_text : ''
                    }, "保留 " + _toDisplayString$3(item.keep_label || '—'), 9, _hoisted_19$2)
                  ])
                ], 2))
              }), 128))
            ])),
    _createVNode$3(_component_v_dialog, {
      "model-value": !!detail.value,
      "max-width": "720",
      scrollable: "",
      "onUpdate:modelValue": _cache[7] || (_cache[7] = (v) => !v && (detail.value = null))
    }, {
      default: _withCtx$3(() => [
        (detail.value)
          ? (_openBlock$3(), _createBlock$3(_component_v_card, { key: 0 }, {
              default: _withCtx$3(() => [
                _createVNode$3(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$3(() => [
                    _createTextVNode$2(_toDisplayString$3(detail.value.title) + " ", 1),
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[3] || (_cache[3] = $event => (detail.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_text, null, {
                  default: _withCtx$3(() => [
                    _createElementVNode$3("div", _hoisted_20$2, [
                      _cache[18] || (_cache[18] = _createElementVNode$3("span", null, "规则组", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.rule_group || '-'), 1)
                    ]),
                    (detail.value.status === 'failed')
                      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_21$2, [
                          _cache[19] || (_cache[19] = _createElementVNode$3("span", null, "处理结果", -1)),
                          _createElementVNode$3("span", _hoisted_22$1, _toDisplayString$3(detail.value.status_text || '清理失败'), 1)
                        ]))
                      : _createCommentVNode$3("", true),
                    _createElementVNode$3("div", _hoisted_23$1, [
                      _cache[20] || (_cache[20] = _createElementVNode$3("span", null, "媒体库目录", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.directory || '-'), 1)
                    ]),
                    _createElementVNode$3("div", _hoisted_24$1, [
                      _cache[21] || (_cache[21] = _createElementVNode$3("span", null, "保留版本", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.keep_label || '-'), 1)
                    ]),
                    _createElementVNode$3("div", _hoisted_25$1, [
                      _cache[22] || (_cache[22] = _createElementVNode$3("span", null, "待删除", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.drop_label || '-'), 1)
                    ]),
                    _createElementVNode$3("div", _hoisted_26$1, [
                      _cache[23] || (_cache[23] = _createElementVNode$3("span", null, "判定依据", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.reason || '-'), 1)
                    ]),
                    _createElementVNode$3("div", _hoisted_27$1, [
                      _cache[24] || (_cache[24] = _createElementVNode$3("span", null, "来源", -1)),
                      _createTextVNode$2(_toDisplayString$3(detail.value.source || '-'), 1)
                    ])
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_actions, null, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[4] || (_cache[4] = $event => (detail.value = null))
                    }, {
                      default: _withCtx$3(() => [...(_cache[25] || (_cache[25] = [
                        _createTextVNode$2("关闭", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      color: "primary",
                      variant: "tonal",
                      loading: saving.value,
                      onClick: _cache[5] || (_cache[5] = $event => (convertOne(detail.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[26] || (_cache[26] = [
                        _createTextVNode$2("对比", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"]),
                    _createVNode$3(_component_v_btn, {
                      color: "error",
                      variant: "flat",
                      loading: saving.value,
                      onClick: _cache[6] || (_cache[6] = $event => (cleanOne(detail.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[27] || (_cache[27] = [
                        _createTextVNode$2("清理", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"])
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
      "onUpdate:modelValue": _cache[10] || (_cache[10] = (v) => !v && resolveConfirm(false))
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
                      onClick: _cache[8] || (_cache[8] = $event => (resolveConfirm(false)))
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$2(_toDisplayString$3(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[9] || (_cache[9] = $event => (resolveConfirm(true)))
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
const PendingPane = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-8fbd743c"]]);

const {createElementVNode:_createElementVNode$2,createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$2,withCtx:_withCtx$2,createVNode:_createVNode$2,toDisplayString:_toDisplayString$2,openBlock:_openBlock$2,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,createElementBlock:_createElementBlock$2,renderList:_renderList$2,Fragment:_Fragment$2,normalizeClass:_normalizeClass$2,withModifiers:_withModifiers,withKeys:_withKeys$1} = await importShared('vue');


const _hoisted_1$2 = { class: "pane" };
const _hoisted_2$2 = { class: "pane-head" };
const _hoisted_3$2 = { class: "pane-actions" };
const _hoisted_4$2 = {
  key: 3,
  class: "empty-state"
};
const _hoisted_5$2 = {
  key: 4,
  class: "empty-state"
};
const _hoisted_6$2 = {
  key: 5,
  class: "poster-grid"
};
const _hoisted_7$2 = ["onClick", "onKeyup"];
const _hoisted_8$2 = ["src", "alt"];
const _hoisted_9$2 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_10$2 = ["onClick"];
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

const {computed: computed$2,onMounted: onMounted$2,ref: ref$2,watch: watch$1} = await importShared('vue');


const _sfc_main$2 = {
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

const loading = ref$2(false);
const busy = ref$2('');
const error = ref$2('');
const message = ref$2('');
const items = ref$2([]);
const extras = ref$2([]);
const selection = ref$2({});
const selectedTitles = ref$2([]);
const detail = ref$2(null);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$2(null);

computed$2(() => selectedTitles.value.length);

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

const detailChoice = computed$2(() => (detail.value ? choice(detail.value) : ''));

watch$1(() => props.data, (data) => { if (data && Object.keys(data).length) applyData(data); }, { deep: true });

onMounted$2(async () => {
  if (props.data && Object.keys(props.data || {}).length) applyData(props.data);
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$2("v-btn");
  const _component_v_alert = _resolveComponent$2("v-alert");
  const _component_v_icon = _resolveComponent$2("v-icon");
  const _component_v_spacer = _resolveComponent$2("v-spacer");
  const _component_v_card_title = _resolveComponent$2("v-card-title");
  const _component_v_divider = _resolveComponent$2("v-divider");
  const _component_v_checkbox_btn = _resolveComponent$2("v-checkbox-btn");
  const _component_v_card_text = _resolveComponent$2("v-card-text");
  const _component_v_card_actions = _resolveComponent$2("v-card-actions");
  const _component_v_card = _resolveComponent$2("v-card");
  const _component_v_dialog = _resolveComponent$2("v-dialog");

  return (_openBlock$2(), _createElementBlock$2("section", _hoisted_1$2, [
    _createElementVNode$2("div", _hoisted_2$2, [
      _cache[9] || (_cache[9] = _createElementVNode$2("div", null, [
        _createElementVNode$2("h2", null, "待人工对比"),
        _createElementVNode$2("p", null, "规则组无法给出结论的重复影片，以及由待清理转入的影片：点海报查看各版本探测信息，自行选择要保留的文件")
      ], -1)),
      _createElementVNode$2("div", _hoisted_3$2, [
        _createVNode$2(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$2(() => [...(_cache[8] || (_cache[8] = [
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
    (message.value)
      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$2(() => [
            _createTextVNode$1(_toDisplayString$2(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$2("", true),
    (items.value.length)
      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
          key: 2,
          type: "info",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$2(() => [
            _createTextVNode$1(" 以下 " + _toDisplayString$2(items.value.length) + " 部电影中，" + _toDisplayString$2(extras.value.length) + " 部由待清理页「对比」转入（自动判定已撤回），其余为规则组无法给出结论的影片。本模块不做任何删除。 ", 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$2("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_4$2, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_5$2, [
            _createVNode$2(_component_v_icon, {
              icon: "mdi-compare-horizontal",
              size: "44"
            }),
            _cache[10] || (_cache[10] = _createElementVNode$2("div", null, "没有需要人工对比的电影。无法识别或规则组无法区分的重复版本会出现在这里。", -1))
          ]))
        : (_openBlock$2(), _createElementBlock$2("div", _hoisted_6$2, [
            (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(items.value, (item, index) => {
              return (_openBlock$2(), _createElementBlock$2("article", {
                key: index,
                class: _normalizeClass$2(["poster-card", { selected: !!choice(item), picked: isSelected(item) }])
              }, [
                _createElementVNode$2("div", {
                  class: "poster-frame",
                  role: "button",
                  tabindex: "0",
                  onClick: $event => (openDetail(item)),
                  onKeyup: _withKeys$1($event => (openDetail(item)), ["enter"])
                }, [
                  (item.poster_url)
                    ? (_openBlock$2(), _createElementBlock$2("img", {
                        key: 0,
                        src: item.poster_url,
                        alt: item.title,
                        loading: "lazy"
                      }, null, 8, _hoisted_8$2))
                    : (_openBlock$2(), _createElementBlock$2("div", _hoisted_9$2, [
                        _createVNode$2(_component_v_icon, {
                          icon: "mdi-movie-open",
                          size: "34"
                        }),
                        _createElementVNode$2("span", null, _toDisplayString$2(item.title), 1)
                      ])),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-badge", { extra: item.converted }])
                  }, _toDisplayString$2(item.converted ? '对比转入' : '待对比'), 3),
                  _createElementVNode$2("span", {
                    class: _normalizeClass$2(["poster-check", { on: isSelected(item) }]),
                    onClick: _withModifiers($event => (toggleSelect(item)), ["stop"])
                  }, [
                    _createVNode$2(_component_v_icon, { size: "16" }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$1(_toDisplayString$2(isSelected(item) ? 'mdi-check' : ''), 1)
                      ]),
                      _: 2
                    }, 1024)
                  ], 10, _hoisted_10$2)
                ], 40, _hoisted_7$2),
                _createElementVNode$2("div", _hoisted_11$2, [
                  _createElementVNode$2("div", {
                    class: "poster-title",
                    title: item.title
                  }, _toDisplayString$2(item.title), 9, _hoisted_12$2),
                  _createElementVNode$2("div", _hoisted_13$2, _toDisplayString$2((item.versions || []).length) + " 个版本", 1)
                ])
              ], 2))
            }), 128))
          ])),
    _createVNode$2(_component_v_dialog, {
      "model-value": !!detail.value,
      "max-width": "1100",
      scrollable: "",
      "onUpdate:modelValue": _cache[4] || (_cache[4] = (v) => !v && (detail.value = null))
    }, {
      default: _withCtx$2(() => [
        (detail.value)
          ? (_openBlock$2(), _createBlock$2(_component_v_card, { key: 0 }, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$2(() => [
                    _createElementVNode$2("span", _hoisted_14$2, _toDisplayString$2(detail.value.title), 1),
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[0] || (_cache[0] = $event => (detail.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_text, null, {
                  default: _withCtx$2(() => [
                    _createElementVNode$2("div", _hoisted_15$1, " 规则组：" + _toDisplayString$2(detail.value.rule_group) + "｜目录：" + _toDisplayString$2(detail.value.directory) + "｜检查时间：" + _toDisplayString$2(detail.value.time || '-'), 1),
                    (detail.value.status_text)
                      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_16$1, _toDisplayString$2(detail.value.status_text), 1))
                      : _createCommentVNode$2("", true),
                    _createElementVNode$2("div", _hoisted_17$1, [
                      _createElementVNode$2("table", _hoisted_18$1, [
                        _cache[11] || (_cache[11] = _createElementVNode$2("thead", null, [
                          _createElementVNode$2("tr", null, [
                            _createElementVNode$2("th", { class: "pick-col" }, "选择"),
                            _createElementVNode$2("th", null, "载体"),
                            _createElementVNode$2("th", null, "体积"),
                            _createElementVNode$2("th", null, "优先级层级"),
                            _createElementVNode$2("th", null, "分辨率"),
                            _createElementVNode$2("th", null, "片源"),
                            _createElementVNode$2("th", null, "编码"),
                            _createElementVNode$2("th", null, "HDR"),
                            _createElementVNode$2("th", null, "音轨"),
                            _createElementVNode$2("th", null, "字幕"),
                            _createElementVNode$2("th", null, "判定记录")
                          ])
                        ], -1)),
                        _createElementVNode$2("tbody", null, [
                          (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(detail.value.versions || [], (version, vIndex) => {
                            return (_openBlock$2(), _createElementBlock$2("tr", { key: vIndex }, [
                              _createElementVNode$2("td", _hoisted_19$1, [
                                _createVNode$2(_component_v_checkbox_btn, {
                                  "model-value": detailChoice.value,
                                  value: version.path,
                                  density: "compact",
                                  "hide-details": "",
                                  "onUpdate:modelValue": $event => (setChoice(detail.value, version.path))
                                }, null, 8, ["model-value", "value", "onUpdate:modelValue"])
                              ]),
                              _createElementVNode$2("td", null, [
                                _createTextVNode$1(_toDisplayString$2(version.kind_text) + " ", 1),
                                _createElementVNode$2("div", _hoisted_20$1, _toDisplayString$2(version.path), 1)
                              ]),
                              _createElementVNode$2("td", null, _toDisplayString$2(version.size), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(version.priority ? '第 ' + version.priority + ' 层' : '未命中'), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(factsText(version.facts && version.facts.resolutions)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(factsText(version.facts && version.facts.sources)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(factsText(version.facts && version.facts.vcodecs)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(factsText(version.facts && version.facts.hdr)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(audioText(version.tech_texts)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2(subtitleText(version.tech_texts)), 1),
                              _createElementVNode$2("td", null, _toDisplayString$2((version.record_texts || []).join(' / ') || '无记录'), 1)
                            ]))
                          }), 128))
                        ])
                      ])
                    ]),
                    _createElementVNode$2("div", _hoisted_21$1, [
                      _cache[12] || (_cache[12] = _createTextVNode$1(" 探测到的全部流信息： ", -1)),
                      (_openBlock$2(true), _createElementBlock$2(_Fragment$2, null, _renderList$2(detail.value.versions || [], (version, vIndex) => {
                        return (_openBlock$2(), _createElementBlock$2("span", {
                          key: 'all' + vIndex
                        }, " 【" + _toDisplayString$2(version.kind_text) + "】" + _toDisplayString$2((version.tech_texts || []).join('、') || '未探测到') + "； ", 1))
                      }), 128))
                    ])
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_actions, null, {
                  default: _withCtx$2(() => [
                    _createVNode$2(_component_v_btn, {
                      variant: "tonal",
                      color: "error",
                      size: "small",
                      disabled: !!detailChoice.value,
                      loading: busy.value === detail.value.title,
                      onClick: _cache[1] || (_cache[1] = $event => (skipReview(detail.value)))
                    }, {
                      default: _withCtx$2(() => [...(_cache[13] || (_cache[13] = [
                        _createTextVNode$1(" 跳过此影片 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled", "loading"]),
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[2] || (_cache[2] = $event => (detail.value = null))
                    }, {
                      default: _withCtx$2(() => [...(_cache[14] || (_cache[14] = [
                        _createTextVNode$1("关闭", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$2(_component_v_btn, {
                      variant: "flat",
                      color: "primary",
                      size: "small",
                      disabled: !detailChoice.value,
                      loading: busy.value === detail.value.title,
                      onClick: _cache[3] || (_cache[3] = $event => (chooseReview(detail.value)))
                    }, {
                      default: _withCtx$2(() => [...(_cache[15] || (_cache[15] = [
                        _createTextVNode$1(" 保留此文件 ", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled", "loading"])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$2("", true)
      ]),
      _: 1
    }, 8, ["model-value"]),
    _createVNode$2(_component_v_dialog, {
      "model-value": !!confirmState.value,
      "max-width": "420",
      "onUpdate:modelValue": _cache[7] || (_cache[7] = (v) => !v && resolveConfirm(false))
    }, {
      default: _withCtx$2(() => [
        (confirmState.value)
          ? (_openBlock$2(), _createBlock$2(_component_v_card, { key: 0 }, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_card_title, { class: "text-subtitle-1" }, {
                  default: _withCtx$2(() => [
                    _createTextVNode$1(_toDisplayString$2(confirmState.value.title), 1)
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_card_text, { style: {"white-space":"pre-line"} }, {
                  default: _withCtx$2(() => [
                    _createTextVNode$1(_toDisplayString$2(confirmState.value.message), 1)
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_card_actions, null, {
                  default: _withCtx$2(() => [
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[5] || (_cache[5] = $event => (resolveConfirm(false)))
                    }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$1(_toDisplayString$2(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$2(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[6] || (_cache[6] = $event => (resolveConfirm(true)))
                    }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$1(_toDisplayString$2(confirmState.value.confirmText), 1)
                      ]),
                      _: 1
                    }, 8, ["color"])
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
const ReviewPane = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-55dafa85"]]);

const {createElementVNode:_createElementVNode$1,toDisplayString:_toDisplayString$1,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,openBlock:_openBlock$1,createBlock:_createBlock$1,createCommentVNode:_createCommentVNode$1,renderList:_renderList$1,Fragment:_Fragment$1,createElementBlock:_createElementBlock$1,normalizeClass:_normalizeClass$1,withKeys:_withKeys} = await importShared('vue');


const _hoisted_1$1 = { class: "pane" };
const _hoisted_2$1 = { class: "pane-head" };
const _hoisted_3$1 = { class: "pane-actions" };
const _hoisted_4$1 = {
  key: 1,
  class: "filter-bar"
};
const _hoisted_5$1 = { class: "sort-chips" };
const _hoisted_6$1 = {
  key: 2,
  class: "empty-state"
};
const _hoisted_7$1 = {
  key: 3,
  class: "empty-state"
};
const _hoisted_8$1 = {
  key: 4,
  class: "empty-state"
};
const _hoisted_9$1 = {
  key: 5,
  class: "poster-grid"
};
const _hoisted_10$1 = ["onClick", "onKeyup"];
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

const {computed: computed$1,onMounted: onMounted$1,ref: ref$1,watch} = await importShared('vue');


const _sfc_main$1 = {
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

const loading = ref$1(false);
const error = ref$1('');
const localData = ref$1(props.data || {});
const detailItem = ref$1(null);
const keyword = ref$1('');
const sortKey = ref$1('time');
const sortDesc = ref$1({ time: true, state: false, title: false });

const SORT_OPTIONS = [
  { title: '最近扫描', value: 'time' },
  { title: '影片名', value: 'title' },
  { title: '清理状态', value: 'state' },
];

const items = computed$1(() => {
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

const rows = computed$1(() => {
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
onMounted$1(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data;
  else await load();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$1("v-btn");
  const _component_v_alert = _resolveComponent$1("v-alert");
  const _component_v_text_field = _resolveComponent$1("v-text-field");
  const _component_v_icon = _resolveComponent$1("v-icon");
  const _component_v_chip = _resolveComponent$1("v-chip");
  const _component_v_spacer = _resolveComponent$1("v-spacer");
  const _component_v_card_title = _resolveComponent$1("v-card-title");
  const _component_v_divider = _resolveComponent$1("v-divider");
  const _component_v_card_text = _resolveComponent$1("v-card-text");
  const _component_v_card_actions = _resolveComponent$1("v-card-actions");
  const _component_v_card = _resolveComponent$1("v-card");
  const _component_v_dialog = _resolveComponent$1("v-dialog");

  return (_openBlock$1(), _createElementBlock$1("section", _hoisted_1$1, [
    _createElementVNode$1("div", _hoisted_2$1, [
      _createElementVNode$1("div", null, [
        _cache[4] || (_cache[4] = _createElementVNode$1("h2", null, "检查明细", -1)),
        _createElementVNode$1("p", null, "最近一次扫描发现的全部重复条目，共 " + _toDisplayString$1(items.value.length) + " 条；点海报看具体情况", 1)
      ]),
      _createElementVNode$1("div", _hoisted_3$1, [
        _createVNode$1(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: load
        }, {
          default: _withCtx$1(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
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
            _createTextVNode(_toDisplayString$1(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    (items.value.length)
      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_4$1, [
          _createVNode$1(_component_v_text_field, {
            modelValue: keyword.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((keyword).value = $event)),
            density: "compact",
            variant: "outlined",
            "hide-details": "",
            placeholder: "搜索片名 / 判定 / 版本 / 清理情况",
            clearable: "",
            class: "filter-search"
          }, null, 8, ["modelValue"]),
          _createElementVNode$1("div", _hoisted_5$1, [
            (_openBlock$1(), _createElementBlock$1(_Fragment$1, null, _renderList$1(SORT_OPTIONS, (option) => {
              return _createVNode$1(_component_v_chip, {
                key: option.value,
                size: "small",
                variant: sortKey.value === option.value ? 'flat' : 'tonal',
                color: sortKey.value === option.value ? 'primary' : undefined,
                onClick: $event => (toggleSort(option.value))
              }, {
                default: _withCtx$1(() => [
                  _createTextVNode(_toDisplayString$1(option.title) + " ", 1),
                  (sortKey.value === option.value)
                    ? (_openBlock$1(), _createBlock$1(_component_v_icon, {
                        key: 0,
                        end: "",
                        size: "14"
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode(_toDisplayString$1(sortDesc.value[option.value] ? 'mdi-arrow-down' : 'mdi-arrow-up'), 1)
                        ]),
                        _: 2
                      }, 1024))
                    : _createCommentVNode$1("", true)
                ]),
                _: 2
              }, 1032, ["variant", "color", "onClick"])
            }), 64))
          ])
        ]))
      : _createCommentVNode$1("", true),
    (loading.value && !items.value.length)
      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_6$1, "加载中…"))
      : (!items.value.length)
        ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_7$1, [
            _createVNode$1(_component_v_icon, {
              icon: "mdi-movie-off-outline",
              size: "44"
            }),
            _cache[6] || (_cache[6] = _createElementVNode$1("div", null, "本次检查没有发现同名重复版本。", -1))
          ]))
        : (!rows.value.length)
          ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_8$1, [
              _createVNode$1(_component_v_icon, {
                icon: "mdi-filter-outline",
                size: "44"
              }),
              _cache[7] || (_cache[7] = _createElementVNode$1("div", null, "没有符合条件的条目。", -1))
            ]))
          : (_openBlock$1(), _createElementBlock$1("div", _hoisted_9$1, [
              (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(rows.value, (item, index) => {
                return (_openBlock$1(), _createElementBlock$1("article", {
                  key: index,
                  class: "poster-card"
                }, [
                  _createElementVNode$1("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (detailItem.value = item),
                    onKeyup: _withKeys($event => (detailItem.value = item), ["enter"])
                  }, [
                    (item.poster_url)
                      ? (_openBlock$1(), _createElementBlock$1("img", {
                          key: 0,
                          src: item.poster_url,
                          alt: item.title,
                          loading: "lazy"
                        }, null, 8, _hoisted_11$1))
                      : (_openBlock$1(), _createElementBlock$1("div", _hoisted_12$1, [
                          _createVNode$1(_component_v_icon, {
                            icon: "mdi-movie-open",
                            size: "34"
                          }),
                          _createElementVNode$1("span", null, _toDisplayString$1(item.title), 1)
                        ])),
                    _createElementVNode$1("span", {
                      class: _normalizeClass$1(["poster-badge", 'state-' + (item.status || 'other')])
                    }, _toDisplayString$1(item.clean_state || '未清理'), 3)
                  ], 40, _hoisted_10$1),
                  _createElementVNode$1("div", _hoisted_13$1, [
                    _createElementVNode$1("div", {
                      class: "poster-title",
                      title: item.title
                    }, _toDisplayString$1(item.title), 9, _hoisted_14$1),
                    _createElementVNode$1("div", _hoisted_15, _toDisplayString$1(item.status_text || '-'), 1)
                  ])
                ]))
              }), 128))
            ])),
    _createVNode$1(_component_v_dialog, {
      "model-value": !!detailItem.value,
      "max-width": "760",
      scrollable: "",
      "onUpdate:modelValue": _cache[3] || (_cache[3] = (v) => !v && (detailItem.value = null))
    }, {
      default: _withCtx$1(() => [
        (detailItem.value)
          ? (_openBlock$1(), _createBlock$1(_component_v_card, { key: 0 }, {
              default: _withCtx$1(() => [
                _createVNode$1(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$1(() => [
                    _createElementVNode$1("span", _hoisted_16, _toDisplayString$1(detailItem.value.title), 1),
                    _createVNode$1(_component_v_spacer),
                    _createVNode$1(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: _cache[1] || (_cache[1] = $event => (detailItem.value = null))
                    })
                  ]),
                  _: 1
                }),
                _createVNode$1(_component_v_divider),
                _createVNode$1(_component_v_card_text, null, {
                  default: _withCtx$1(() => [
                    _createElementVNode$1("div", _hoisted_17, [
                      _cache[8] || (_cache[8] = _createElementVNode$1("span", null, "规则组", -1)),
                      _createTextVNode(_toDisplayString$1(detailItem.value.rule_group || '-'), 1)
                    ]),
                    _createElementVNode$1("div", _hoisted_18, [
                      _cache[9] || (_cache[9] = _createElementVNode$1("span", null, "处理结果", -1)),
                      _createTextVNode(_toDisplayString$1(detailItem.value.status_text || '-'), 1)
                    ]),
                    _createElementVNode$1("div", _hoisted_19, [
                      _cache[10] || (_cache[10] = _createElementVNode$1("span", null, "清理情况", -1)),
                      _createVNode$1(_component_v_chip, {
                        size: "small",
                        color: cleanStateColor(detailItem.value.clean_state),
                        variant: "tonal"
                      }, {
                        default: _withCtx$1(() => [
                          _createTextVNode(_toDisplayString$1(detailItem.value.clean_state || '未清理'), 1)
                        ]),
                        _: 1
                      }, 8, ["color"])
                    ]),
                    (detailItem.value.clean_time)
                      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_20, [
                          _cache[11] || (_cache[11] = _createElementVNode$1("span", null, "清理时间", -1)),
                          _createTextVNode(_toDisplayString$1(detailItem.value.clean_time), 1)
                        ]))
                      : _createCommentVNode$1("", true),
                    ((detailItem.value.clean_records || []).length)
                      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_21, [
                          _createElementVNode$1("div", _hoisted_22, "清理记录（共 " + _toDisplayString$1((detailItem.value.clean_records || []).length) + " 次，最新在前）", 1),
                          (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(detailItem.value.clean_records, (rec, rIndex) => {
                            return (_openBlock$1(), _createElementBlock$1("div", {
                              key: rIndex,
                              class: _normalizeClass$1(["clean-record", { latest: rIndex === 0 }])
                            }, [
                              _createElementVNode$1("div", _hoisted_23, [
                                _createElementVNode$1("span", _hoisted_24, _toDisplayString$1(rIndex === 0 ? '最新' : '第 ' + ((detailItem.value.clean_records || []).length - rIndex) + ' 次'), 1),
                                _createElementVNode$1("span", _hoisted_25, _toDisplayString$1(rec.time || '-'), 1),
                                (rec.mode)
                                  ? (_openBlock$1(), _createBlock$1(_component_v_chip, {
                                      key: 0,
                                      size: "x-small",
                                      variant: "tonal"
                                    }, {
                                      default: _withCtx$1(() => [
                                        _createTextVNode(_toDisplayString$1(rec.mode === 'auto' ? '自动清理' : '手动清理'), 1)
                                      ]),
                                      _: 2
                                    }, 1024))
                                  : _createCommentVNode$1("", true)
                              ]),
                              _createElementVNode$1("div", _hoisted_26, [
                                _cache[12] || (_cache[12] = _createElementVNode$1("span", null, "保留", -1)),
                                _createTextVNode(_toDisplayString$1(rec.keep_label || rec.keep_path || '-'), 1)
                              ]),
                              _createElementVNode$1("div", _hoisted_27, [
                                _cache[13] || (_cache[13] = _createElementVNode$1("span", null, "淘汰", -1)),
                                _createTextVNode(_toDisplayString$1(rec.drop_label || rec.drop_path || '-'), 1)
                              ]),
                              (rec.reason)
                                ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_28, [
                                    _cache[14] || (_cache[14] = _createElementVNode$1("span", null, "依据", -1)),
                                    _createTextVNode(_toDisplayString$1(rec.reason), 1)
                                  ]))
                                : _createCommentVNode$1("", true)
                            ], 2))
                          }), 128))
                        ]))
                      : _createCommentVNode$1("", true)
                  ]),
                  _: 1
                }),
                _createVNode$1(_component_v_divider),
                _createVNode$1(_component_v_card_actions, null, {
                  default: _withCtx$1(() => [
                    _createVNode$1(_component_v_spacer),
                    _createVNode$1(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[2] || (_cache[2] = $event => (detailItem.value = null))
                    }, {
                      default: _withCtx$1(() => [...(_cache[15] || (_cache[15] = [
                        _createTextVNode("关闭", -1)
                      ]))]),
                      _: 1
                    })
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }))
          : _createCommentVNode$1("", true)
      ]),
      _: 1
    }, 8, ["model-value"])
  ]))
}
}

};
const DetailPane = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-fcf10808"]]);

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
