import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, c as loadPreview, p as processItems, r as recheckVideo, d as resetFailed, e as recheckOutput, f as restoreDone, g as lockCheck, h as lockApply, s as setApi, l as loadMountCapability, a as loadMkvToolnix, j as loadConfig, b as loadOptions, k as saveConfig, i as installMkvToolnix, m as loadPageData, n as stopAllTasks, o as stopCurrentTask, q as scan } from './api-CBp9YPYA.js';

/**
 * 错误边界：插件内部渲染出错时只在自己区域内提示，绝不冒泡到宿主前端。
 *
 * 宿主前端把插件组件当作普通组件挂载，插件抛出未捕获异常时整个 Vue 应用会卸载，
 * 表现为页面跳回登录界面。这一层负责兜住，并把崩溃现场写进 sessionStorage，
 * 这样即使页面被踢走，下次打开也能看到上次崩溃的原因。
 */
const {defineComponent,onErrorCaptured,onMounted: onMounted$2,ref: ref$5} = await importShared('vue');


const STORAGE_KEY = 'bdmv.lastError';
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

    onMounted$2(() => {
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

const {toDisplayString:_toDisplayString$6,createElementVNode:_createElementVNode$6,openBlock:_openBlock$6,createElementBlock:_createElementBlock$6,createCommentVNode:_createCommentVNode$6,createTextVNode:_createTextVNode$6,resolveComponent:_resolveComponent$6,withCtx:_withCtx$6,createVNode:_createVNode$6,renderSlot:_renderSlot} = await importShared('vue');


const _hoisted_1$6 = {
  key: 0,
  class: "bdmv-fallback"
};
const _hoisted_2$6 = { class: "bdmv-fallback__message" };
const _hoisted_3$6 = { class: "bdmv-fallback__hint" };
const _hoisted_4$6 = {
  key: 0,
  class: "bdmv-fallback__stack"
};
const _hoisted_5$6 = { class: "bdmv-fallback__actions" };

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
            _cache[2] || (_cache[2] = _createTextVNode$6(" 原盘封装页面渲染出错，已隔离，不影响其它页面。 ", -1)),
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
                  _createTextVNode$6("重试", -1)
                ]))]),
                _: 1
              }, 8, ["onClick"]),
              _createVNode$6(_component_v_btn, {
                size: "small",
                variant: "text",
                onClick: _ctx.reload
              }, {
                default: _withCtx$6(() => [...(_cache[1] || (_cache[1] = [
                  _createTextVNode$6("刷新页面", -1)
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
const PluginBoundary = /*#__PURE__*/_export_sfc(_sfc_main$6, [['render',_sfc_render],['__scopeId',"data-v-a20278b5"]]);

const {createElementVNode:_createElementVNode$5,toDisplayString:_toDisplayString$5,createTextVNode:_createTextVNode$5,resolveComponent:_resolveComponent$5,withCtx:_withCtx$5,createVNode:_createVNode$5,openBlock:_openBlock$5,createBlock:_createBlock$5,createCommentVNode:_createCommentVNode$5,renderList:_renderList$4,Fragment:_Fragment$4,createElementBlock:_createElementBlock$5,withKeys:_withKeys$2} = await importShared('vue');


const _hoisted_1$5 = { class: "pane" };
const _hoisted_2$5 = { class: "pane-head" };
const _hoisted_3$5 = { class: "pane-actions" };
const _hoisted_4$5 = { class: "text-caption text-medium-emphasis" };
const _hoisted_5$5 = { class: "text-body-1" };
const _hoisted_6$5 = { class: "d-flex align-center mb-1" };
const _hoisted_7$5 = { class: "text-body-2" };
const _hoisted_8$5 = {
  key: 0,
  class: "text-medium-emphasis"
};
const _hoisted_9$5 = { class: "text-caption" };
const _hoisted_10$5 = { class: "mt-2 d-flex align-center" };
const _hoisted_11$5 = { class: "text-caption text-medium-emphasis me-2" };
const _hoisted_12$5 = { key: 0 };
const _hoisted_13$4 = { class: "text-caption" };
const _hoisted_14$3 = {
  key: 0,
  class: "text-caption text-medium-emphasis mt-1"
};
const _hoisted_15$2 = {
  class: "mt-2 d-flex align-center flex-wrap",
  style: {"gap":"8px"}
};
const _hoisted_16$2 = { class: "stat-grid" };
const _hoisted_17$2 = { class: "stat-icon" };
const _hoisted_18$2 = { class: "stat-value" };
const _hoisted_19$2 = { class: "stat-sub" };
const _hoisted_20$2 = { class: "stat-icon" };
const _hoisted_21$2 = { class: "stat-value" };
const _hoisted_22$2 = { class: "stat-icon" };
const _hoisted_23$2 = { class: "stat-value" };

const {computed: computed$5} = await importShared('vue');



const _sfc_main$5 = {
  __name: 'OverviewPane',
  props: {
  report: { type: Object, default: () => ({}) },
  items: { type: Array, default: () => [] },
  pending: { type: Array, default: () => [] },
  summary: { type: Object, default: () => ({}) },
  progress: { type: Object, default: () => ({}) },
  processMode: { type: String, default: 'manual' },
  loading: { type: Boolean, default: false },
  stopping: { type: Boolean, default: false },
  isScanning: { type: Boolean, default: false },
},
  emits: ['refresh', 'scan', 'stop-current', 'stop-all', 'goto', 'notify', 'notify-error'],
  setup(__props, { emit: __emit }) {

/**
 * 总览：摘要卡片、运行进度与快捷入口。
 */
const props = __props;

const emit = __emit;

const doneItems = computed$5(() => (props.items || []).filter(row => row.status === 'done' || row.status === 'skipped'));
const runningRow = computed$5(() => (props.items || []).find(row => row.status === 'running') || null);
const failedCount = computed$5(() => (props.pending || []).filter(row => row.status === 'failed').length);

const cards = computed$5(() => [
  { label: '最近检查', value: (props.summary || {}).last_check || '暂无记录' },
  { label: '检查媒体库 / 下载', value: `${(props.summary || {}).libraries || 0} 个 / ${(props.summary || {}).download_dirs || 0} 个` },
  { label: '检查电影目录', value: `${(props.summary || {}).movie_dirs || 0} 个` },
  { label: '原盘 总数 / 已处理 / 待整理', value: `${(props.summary || {}).disc_count || 0} / ${(props.summary || {}).processed || 0} / ${(props.summary || {}).pending || 0}` },
]);

const modeText = computed$5(() => (props.processMode === 'auto' ? '自动整理' : '手动整理'));
const totalSize = computed$5(() => {
  const bytes = (props.items || []).reduce((acc, row) => acc + (Number(row.size) || 0), 0);
  if (!bytes) return '-'
  const gb = bytes / 1024 ** 3;
  return gb >= 1024 ? `${(gb / 1024).toFixed(1)} TB` : `${gb.toFixed(1)} GB`
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$5("v-btn");
  const _component_v_alert = _resolveComponent$5("v-alert");
  const _component_v_card = _resolveComponent$5("v-card");
  const _component_v_col = _resolveComponent$5("v-col");
  const _component_v_row = _resolveComponent$5("v-row");
  const _component_v_icon = _resolveComponent$5("v-icon");
  const _component_v_spacer = _resolveComponent$5("v-spacer");
  const _component_v_progress_linear = _resolveComponent$5("v-progress-linear");

  return (_openBlock$5(), _createElementBlock$5("section", _hoisted_1$5, [
    _createElementVNode$5("div", _hoisted_2$5, [
      _createElementVNode$5("div", null, [
        _cache[9] || (_cache[9] = _createElementVNode$5("h2", null, "总览", -1)),
        _createElementVNode$5("p", null, "扫描与整理的整体状态，当前模式：" + _toDisplayString$5(modeText.value) + "（" + _toDisplayString$5(__props.processMode === 'manual' ? '进入待整理由你确认' : '扫描后自动开始整理') + "）", 1)
      ]),
      _createElementVNode$5("div", _hoisted_3$5, [
        _createVNode$5(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: __props.loading,
          onClick: _cache[0] || (_cache[0] = $event => (emit('refresh')))
        }, {
          default: _withCtx$5(() => [...(_cache[10] || (_cache[10] = [
            _createTextVNode$5("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$5(_component_v_btn, {
          color: "primary",
          variant: "flat",
          "prepend-icon": "mdi-radar",
          onClick: _cache[1] || (_cache[1] = $event => (emit('scan')))
        }, {
          default: _withCtx$5(() => [...(_cache[11] || (_cache[11] = [
            _createTextVNode$5("立即扫描", -1)
          ]))]),
          _: 1
        })
      ])
    ]),
    ((__props.summary.errors || []).length)
      ? (_openBlock$5(), _createBlock$5(_component_v_alert, {
          key: 0,
          type: "warning",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$5(() => [
            _createTextVNode$5(_toDisplayString$5((__props.summary.errors || []).join('；')), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$5("", true),
    _createVNode$5(_component_v_row, { dense: "" }, {
      default: _withCtx$5(() => [
        (_openBlock$5(true), _createElementBlock$5(_Fragment$4, null, _renderList$4(cards.value, (card) => {
          return (_openBlock$5(), _createBlock$5(_component_v_col, {
            key: card.label,
            cols: "6",
            md: "3"
          }, {
            default: _withCtx$5(() => [
              _createVNode$5(_component_v_card, {
                variant: "tonal",
                class: "pa-3"
              }, {
                default: _withCtx$5(() => [
                  _createElementVNode$5("div", _hoisted_4$5, _toDisplayString$5(card.label), 1),
                  _createElementVNode$5("div", _hoisted_5$5, _toDisplayString$5(card.value), 1)
                ]),
                _: 2
              }, 1024)
            ]),
            _: 2
          }, 1024))
        }), 128))
      ]),
      _: 1
    }),
    (__props.progress.running)
      ? (_openBlock$5(), _createBlock$5(_component_v_card, {
          key: 1,
          variant: "tonal",
          class: "pa-3"
        }, {
          default: _withCtx$5(() => [
            _createElementVNode$5("div", _hoisted_6$5, [
              _createVNode$5(_component_v_icon, {
                icon: "mdi-filmstrip-box-multiple",
                size: "18",
                class: "me-2"
              }),
              _createElementVNode$5("span", _hoisted_7$5, [
                _createTextVNode$5(" 正在处理：" + _toDisplayString$5(__props.progress.current || '准备中') + " ", 1),
                (__props.progress.stage)
                  ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_8$5, "（" + _toDisplayString$5(__props.progress.stage) + "）", 1))
                  : _createCommentVNode$5("", true)
              ]),
              _createVNode$5(_component_v_spacer),
              _createElementVNode$5("span", _hoisted_9$5, _toDisplayString$5(__props.progress.done) + " / " + _toDisplayString$5(__props.progress.total || '…'), 1)
            ]),
            _createVNode$5(_component_v_progress_linear, {
              "model-value": __props.progress.percent || 0,
              color: "primary",
              height: "8",
              rounded: ""
            }, null, 8, ["model-value"]),
            _createElementVNode$5("div", _hoisted_10$5, [
              _createElementVNode$5("span", _hoisted_11$5, [
                _createTextVNode$5(" 当前影片：" + _toDisplayString$5(runningRow.value ? runningRow.value.display_title : __props.progress.current || '-') + " ", 1),
                (runningRow.value)
                  ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_12$5, "· " + _toDisplayString$5(runningRow.value.stage), 1))
                  : _createCommentVNode$5("", true)
              ]),
              _createVNode$5(_component_v_spacer),
              _createElementVNode$5("span", _hoisted_13$4, _toDisplayString$5(__props.progress.item_percent || 0) + "%", 1)
            ]),
            _createVNode$5(_component_v_progress_linear, {
              "model-value": __props.progress.item_percent || 0,
              color: "info",
              height: "6",
              rounded: "",
              class: "mt-1"
            }, null, 8, ["model-value"]),
            (!__props.isScanning)
              ? (_openBlock$5(), _createElementBlock$5("div", _hoisted_14$3, " 任务逐部串行执行（已执行 " + _toDisplayString$5(__props.progress.done || 0) + "/" + _toDisplayString$5(__props.progress.total || 0) + "，成功 " + _toDisplayString$5(__props.progress.success || 0) + "，失败 " + _toDisplayString$5(__props.progress.failed || 0) + "） ", 1))
              : _createCommentVNode$5("", true),
            _createElementVNode$5("div", _hoisted_15$2, [
              (__props.isScanning)
                ? (_openBlock$5(), _createBlock$5(_component_v_btn, {
                    key: 0,
                    size: "small",
                    variant: "flat",
                    color: "error",
                    "prepend-icon": "mdi-stop",
                    loading: __props.stopping,
                    onClick: _cache[2] || (_cache[2] = $event => (emit('stop-all')))
                  }, {
                    default: _withCtx$5(() => [...(_cache[12] || (_cache[12] = [
                      _createTextVNode$5("停止扫描", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading"]))
                : (_openBlock$5(), _createElementBlock$5(_Fragment$4, { key: 1 }, [
                    _createVNode$5(_component_v_btn, {
                      size: "small",
                      variant: "tonal",
                      color: "warning",
                      "prepend-icon": "mdi-stop-circle-outline",
                      loading: __props.stopping,
                      onClick: _cache[3] || (_cache[3] = $event => (emit('stop-current')))
                    }, {
                      default: _withCtx$5(() => [...(_cache[13] || (_cache[13] = [
                        _createTextVNode$5("停止当前任务", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"]),
                    _createVNode$5(_component_v_btn, {
                      size: "small",
                      variant: "flat",
                      color: "error",
                      "prepend-icon": "mdi-stop",
                      loading: __props.stopping,
                      onClick: _cache[4] || (_cache[4] = $event => (emit('stop-all')))
                    }, {
                      default: _withCtx$5(() => [...(_cache[14] || (_cache[14] = [
                        _createTextVNode$5("停止全部任务", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"])
                  ], 64))
            ])
          ]),
          _: 1
        }))
      : _createCommentVNode$5("", true),
    _createElementVNode$5("div", _hoisted_16$2, [
      _createVNode$5(_component_v_card, {
        variant: "tonal",
        class: "stat-card",
        role: "button",
        tabindex: "0",
        onClick: _cache[5] || (_cache[5] = $event => (emit('goto', 'pending'))),
        onKeyup: _cache[6] || (_cache[6] = _withKeys$2($event => (emit('goto', 'pending')), ["enter"]))
      }, {
        default: _withCtx$5(() => [
          _createElementVNode$5("div", _hoisted_17$2, [
            _createVNode$5(_component_v_icon, {
              icon: "mdi-disc-alert",
              size: "26"
            })
          ]),
          _createElementVNode$5("div", null, [
            _cache[15] || (_cache[15] = _createElementVNode$5("div", { class: "stat-label" }, "待整理", -1)),
            _createElementVNode$5("div", _hoisted_18$2, _toDisplayString$5(__props.pending.length), 1),
            _createElementVNode$5("div", _hoisted_19$2, "其中失败 " + _toDisplayString$5(failedCount.value), 1)
          ])
        ]),
        _: 1
      }),
      _createVNode$5(_component_v_card, {
        variant: "tonal",
        class: "stat-card",
        role: "button",
        tabindex: "0",
        onClick: _cache[7] || (_cache[7] = $event => (emit('goto', 'detail'))),
        onKeyup: _cache[8] || (_cache[8] = _withKeys$2($event => (emit('goto', 'detail')), ["enter"]))
      }, {
        default: _withCtx$5(() => [
          _createElementVNode$5("div", _hoisted_20$2, [
            _createVNode$5(_component_v_icon, {
              icon: "mdi-movie-open-check-outline",
              size: "26"
            })
          ]),
          _createElementVNode$5("div", null, [
            _cache[16] || (_cache[16] = _createElementVNode$5("div", { class: "stat-label" }, "整理明细", -1)),
            _createElementVNode$5("div", _hoisted_21$2, _toDisplayString$5(doneItems.value.length), 1),
            _cache[17] || (_cache[17] = _createElementVNode$5("div", { class: "stat-sub" }, "已封装影片", -1))
          ])
        ]),
        _: 1
      }),
      _createVNode$5(_component_v_card, {
        variant: "tonal",
        class: "stat-card stat-card--plain"
      }, {
        default: _withCtx$5(() => [
          _createElementVNode$5("div", _hoisted_22$2, [
            _createVNode$5(_component_v_icon, {
              icon: "mdi-harddisk",
              size: "26"
            })
          ]),
          _createElementVNode$5("div", null, [
            _cache[18] || (_cache[18] = _createElementVNode$5("div", { class: "stat-label" }, "原盘体积合计", -1)),
            _createElementVNode$5("div", _hoisted_23$2, _toDisplayString$5(totalSize.value), 1),
            _cache[19] || (_cache[19] = _createElementVNode$5("div", { class: "stat-sub" }, "全部记录", -1))
          ])
        ]),
        _: 1
      })
    ])
  ]))
}
}

};
const OverviewPane = /*#__PURE__*/_export_sfc(_sfc_main$5, [['__scopeId',"data-v-458cc4dc"]]);

const {resolveComponent:_resolveComponent$4,createVNode:_createVNode$4,createTextVNode:_createTextVNode$4,withCtx:_withCtx$4,toDisplayString:_toDisplayString$4,openBlock:_openBlock$4,createBlock:_createBlock$4,createCommentVNode:_createCommentVNode$4,renderList:_renderList$3,Fragment:_Fragment$3,createElementBlock:_createElementBlock$4,createElementVNode:_createElementVNode$4} = await importShared('vue');


const _hoisted_1$4 = { class: "disc-block-head" };
const _hoisted_2$4 = { class: "text-subtitle-2" };
const _hoisted_3$4 = {
  key: 0,
  class: "text-caption text-medium-emphasis ms-2"
};
const _hoisted_4$4 = {
  key: 1,
  class: "text-caption text-medium-emphasis ms-2"
};
const _hoisted_5$4 = { class: "text-caption text-medium-emphasis" };
const _hoisted_6$4 = {
  key: 0,
  class: "text-caption text-error mb-1"
};
const _hoisted_7$4 = {
  key: 1,
  class: "text-caption text-medium-emphasis mb-2"
};
const _hoisted_8$4 = {
  key: 2,
  class: "text-caption text-success mb-2"
};
const _hoisted_9$4 = { class: "text-caption text-medium-emphasis mb-1" };
const _hoisted_10$4 = { class: "text-caption text-medium-emphasis mb-1 mt-2" };
const _hoisted_11$4 = { class: "text-caption mb-3" };
const _hoisted_12$4 = {
  key: 0,
  class: "text-medium-emphasis"
};

const {computed: computed$4,ref: ref$4,watch: watch$3} = await importShared('vue');


const _sfc_main$4 = {
  __name: 'PreviewDialog',
  props: {
  modelValue: {
    type: Boolean,
    default: false,
  },
  item: {
    type: Object,
    default: null,
  },
  api: {
    type: Object,
    default: null,
  },
},
  emits: ['update:modelValue', 'apply', 'start'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const loading = ref$4(false);
const errorMessage = ref$4('');
const data = ref$4(null);
// 当前选择的播放列表与音轨
const chosenPlaylist = ref$4('');
const chosenAudio = ref$4([]);
// 用户勾选的字幕序号
const chosenSubtitle = ref$4([]);
// 用户是否手动改过字幕选择，改过之后不再用默认值覆盖
const subtitleTouched = ref$4(false);
const subtitleIndex = ref$4(0);
// 多盘：每张盘自己的选择（键为 disc_label / disc_number / 序号），与单盘字段同名
const discChoices = ref$4({});

const open = computed$4({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
});

const playlists = computed$4(() => (data.value && data.value.playlists) || []);
// 单盘的候选播放列表下拉选项：{title, value}，value 用 mpls 文件名。
// 带「已选中」= 自动判定结果；括号里「内容相同」= 指向同一段视频（不同菜单入口）。
const playlistItems = computed$4(() => playlists.value.map(pl => {
  const same = (pl.same_as && pl.same_as.length) ? `（内容相同：${pl.same_as.join(' / ')}）` : '';
  const marks = [
    pl.selected ? '已选中' : '',
    pl.mark_count ? `${pl.mark_count} 章` : '',
  ].filter(Boolean).join(' · ');
  const head = [pl.name, pl.duration].filter(Boolean).join(' · ');
  return {
    title: `${head}${marks ? ' · ' + marks : ''}${same}`,
    value: pl.name,
  }
}));
// 多盘合并：每张盘各自一份预览（播放列表/音轨/字幕），页面逐盘展示
const multiDisc = computed$4(() => !!(data.value && data.value.multi_disc && Array.isArray(data.value.discs)));
const discs = computed$4(() => (multiDisc.value ? (data.value.discs || []) : []));
const discChosenCount = computed$4(() => Object.keys(discChoices.value || {}).filter(key => (discChoices.value[key]?.audio_touched || discChoices.value[key]?.subtitle_touched || discChoices.value[key]?.playlist)).length);
const audioTracks = computed$4(() => (data.value && data.value.audio) || []);
const subtitleTracks = computed$4(() => (data.value && data.value.subtitle) || []);
const videoTracks = computed$4(() => (data.value && data.value.video) || []);
const warning = computed$4(() => (data.value && data.value.warning) || '');
// 语言来源：mkvmerge 能读到蓝光节目描述里的语言，ffmpeg 读不到时会有提示
const languageSource = computed$4(() => (data.value && data.value.language_source) || '');
// DVD 原盘说明：标题由多个 VOB 分卷拼成
const dvdNote = computed$4(() => (data.value && data.value.dvd_note) || '');
const audioUnknown = computed$4(() => audioTracks.value.length > 0 && audioTracks.value.every(t => !t.language_known));
const subtitleUnknown = computed$4(() => subtitleTracks.value.length > 0 && subtitleTracks.value.every(t => !t.language_known));
const dolbyVision = computed$4(() => (data.value && data.value.dolby_vision) || {});
// 杜比视界提示：双层 DV 会用 mkvmerge 合并 RPU，普通片源走 ffmpeg
const dvText = computed$4(() => {
  const dv = dolbyVision.value;
  if (!dv || !dv.dual_layer) return ''
  const base = `${dv.label || 'Dolby Vision'}`;
  return `双层杜比视界：基础层 ${dv.base_size} + 增强层 ${dv.enhancement_size}，将用 mkvmerge 合并 RPU（${base}）`
});

// 载入预览；切换播放列表或音轨后会重新探测
async function refresh(playlist) {
  if (!props.item || !props.item.id) return
  loading.value = true;
  errorMessage.value = '';
  try {
    const result = await loadPreview(props.item.id, {
      playlist: playlist || chosenPlaylist.value || '',
      audio_tracks: chosenAudio.value.length ? chosenAudio.value : null,
      subtitle_track: subtitleIndex.value,
    });
    data.value = result || null;
    chosenPlaylist.value = (result && result.selected_playlist) || '';
    const keep = audioTracks.value.filter(track => track.keep).map(track => track.index);
    // 未手动选择时，以服务端返回的默认（全部保留）为初值
    if (!chosenAudio.value.length) chosenAudio.value = keep;
    // 字幕同理：首次载入时默认勾选服务端判定保留的轨道
    if (!subtitleTouched.value) {
      chosenSubtitle.value = subtitleTracks.value.filter(track => track.keep).map(track => track.index);
    }
    if (multiDisc.value) initDiscChoices(result);
  } catch (err) {
    errorMessage.value = '加载预览失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

// 盘的唯一键：disc_label 优先，其次碟号/序号
function discKey(disc, discIndex) {
  return String((disc && (disc.disc_label || disc.disc_number)) || (discIndex + 1))
}

// 用预览结果初始化每盘选择：已保存的逐盘选择优先，否则用服务端默认（keep 标记）
function initDiscChoices(result) {
  const next = {};
  const list = (result && result.discs) || [];
  list.forEach((disc, index) => {
    const key = discKey(disc, index);
    const preview = disc.preview || {};
    const audioTracks = preview.audio || [];
    const subtitleTracks = preview.subtitle || [];
    const audioChosen = !!disc.audio_chosen;
    const subtitleChosen = !!disc.subtitle_chosen;
    // 自动（未手动指定播放列表）时留空：后端按该盘全部正片段（multi-part）封装；
    // 只有用户明确选过（disc.chosen_playlist 非空）才固定那一条
    next[key] = {
      playlist: disc.chosen_playlist || '',
      audio_tracks: audioChosen
        ? [...(disc.chosen_audio || [])]
        : audioTracks.filter(track => track.keep).map(track => track.index),
      subtitle_tracks: subtitleChosen
        ? [...(disc.chosen_subtitles || [])]
        : subtitleTracks.filter(track => track.keep).map(track => track.index),
      audio_touched: audioChosen,
      subtitle_touched: subtitleChosen,
    };
  });
  discChoices.value = next;
}

// 多盘：该盘的播放列表下拉选项。第一项为“自动”（按该盘全部正片段封装），其后是单条播放列表
function discPlaylistOptions(disc) {
  const list = (disc && disc.preview && disc.preview.playlists) || [];
  const auto = (disc && disc.auto_playlists) || [];
  const autoTitle = auto.length
    ? `自动（正片 ${auto.length} 段：${auto.map(pl => pl.name).join(' + ')}）`
    : '自动（按该盘正片）';
  const options = [{ title: autoTitle, value: '' }];
  list.forEach(pl => {
    options.push({
      title: `${pl.name} · ${pl.duration || ''}${pl.mark_count ? ' · ' + pl.mark_count + ' 章' : ''}${pl.selected ? ' · 推荐' : ''}`,
      value: pl.name,
    });
  });
  return options
}

function discChoice(disc, discIndex) {
  const key = discKey(disc, discIndex);
  if (!discChoices.value[key]) {
    discChoices.value[key] = { playlist: '', audio_tracks: [], subtitle_tracks: [], audio_touched: false, subtitle_touched: false };
  }
  return discChoices.value[key]
}

// 多盘：某一盘切换播放列表后只重新探测该盘，保留其它盘的选择
async function onDiscPlaylistChange(disc, discIndex, value) {
  if (!props.item || !props.item.id) return
  const key = discKey(disc, discIndex);
  const current = { ...(discChoices.value[key] || {}) };
  current.playlist = value;
  current.audio_tracks = [];
  current.subtitle_tracks = [];
  current.audio_touched = false;
  current.subtitle_touched = false;
  const next = { ...discChoices.value, [key]: current };
  loading.value = true;
  errorMessage.value = '';
  try {
    const result = await loadPreview(props.item.id, { disc: key, playlist: value, choices: snapshotDiscChoices(next) });
    data.value = result || null;
    if (multiDisc.value) initDiscChoices(result);
  } catch (err) {
    errorMessage.value = '加载预览失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

function toggleDiscAudio(disc, discIndex, index) {
  const choice = discChoice(disc, discIndex);
  const list = [...(choice.audio_tracks || [])];
  const pos = list.indexOf(index);
  if (pos >= 0) list.splice(pos, 1);
  else list.push(index);
  choice.audio_tracks = list;
  choice.audio_touched = true;
  discChoices.value = { ...discChoices.value };
}

function toggleDiscSubtitle(disc, discIndex, index) {
  const choice = discChoice(disc, discIndex);
  const list = [...(choice.subtitle_tracks || [])];
  const pos = list.indexOf(index);
  if (pos >= 0) list.splice(pos, 1);
  else list.push(index);
  choice.subtitle_tracks = list;
  choice.subtitle_touched = true;
  discChoices.value = { ...discChoices.value };
}

// 把每盘选择转成提交给后端的 choices（playlist/audio_tracks/subtitle_tracks）
function snapshotDiscChoices(source) {
  const out = {};
  const discsList = discs.value || [];
  discsList.forEach((disc, index) => {
    const key = discKey(disc, index);
    const current = source ? source[key] : (discChoices.value[key] || {});
    if (!current) return
    const row = {};
    if (current.playlist) row.playlist = current.playlist;
    if (current.audio_touched || (current.audio_tracks || []).length) row.audio_tracks = [...(current.audio_tracks || [])].sort((a, b) => a - b);
    if (current.subtitle_touched || (current.subtitle_tracks || []).length) row.subtitle_tracks = [...(current.subtitle_tracks || [])].sort((a, b) => a - b);
    out[key] = row;
  });
  return out
}

// 组装提交给列表页的选择：单盘沿用原字段，多盘额外带 discs（每盘选择）
function buildChoice() {
  const base = {
    id: props.item && props.item.id,
    playlist: multiDisc.value ? '' : chosenPlaylist.value,
    audio_tracks: multiDisc.value ? [] : [...chosenAudio.value].sort((a, b) => a - b),
    subtitle_tracks: multiDisc.value ? [] : [...chosenSubtitle.value].sort((a, b) => a - b),
  };
  if (multiDisc.value) base.discs = snapshotDiscChoices();
  return base
}

// 播放列表选择变化后重新探测该播放列表的轨道
function onPlaylistChange(value) {
  chosenPlaylist.value = value;
  chosenAudio.value = [];
  refresh(value);
}

// 字幕勾选
function toggleSubtitle(index) {
  const list = [...chosenSubtitle.value];
  const position = list.indexOf(index);
  if (position >= 0) list.splice(position, 1);
  else list.push(index);
  chosenSubtitle.value = list;
  subtitleTouched.value = true;
}

// 音轨勾选
function toggleAudio(index) {
  const list = [...chosenAudio.value];
  const position = list.indexOf(index);
  if (position >= 0) list.splice(position, 1);
  else list.push(index);
  chosenAudio.value = list;
}

// 应用选择：回传给列表页，整理时按此执行
// 应用当前选择并立即开始整理这一部
function startNow() {
  emit('start', buildChoice());
  open.value = false;
}

function apply() {
  emit('apply', buildChoice());
  open.value = false;
}

watch$3(
  () => [props.modelValue, props.item && props.item.id],
  ([visible, id]) => {
    if (!visible || !id) return
    data.value = null;
    chosenPlaylist.value = '';
    chosenAudio.value = [];
    chosenSubtitle.value = [];
    subtitleTouched.value = false;
    subtitleIndex.value = 0;
    discChoices.value = {};
    refresh('');
  },
);

return (_ctx, _cache) => {
  const _component_VSpacer = _resolveComponent$4("VSpacer");
  const _component_VBtn = _resolveComponent$4("VBtn");
  const _component_VCardTitle = _resolveComponent$4("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent$4("VCardSubtitle");
  const _component_VDivider = _resolveComponent$4("VDivider");
  const _component_VAlert = _resolveComponent$4("VAlert");
  const _component_VIcon = _resolveComponent$4("VIcon");
  const _component_VSelect = _resolveComponent$4("VSelect");
  const _component_VCheckboxBtn = _resolveComponent$4("VCheckboxBtn");
  const _component_VCardText = _resolveComponent$4("VCardText");
  const _component_VChip = _resolveComponent$4("VChip");
  const _component_VCardActions = _resolveComponent$4("VCardActions");
  const _component_VCard = _resolveComponent$4("VCard");
  const _component_VDialog = _resolveComponent$4("VDialog");

  return (_openBlock$4(), _createBlock$4(_component_VDialog, {
    modelValue: open.value,
    "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((open).value = $event)),
    "max-width": "900",
    scrollable: ""
  }, {
    default: _withCtx$4(() => [
      _createVNode$4(_component_VCard, null, {
        default: _withCtx$4(() => [
          _createVNode$4(_component_VCardTitle, { class: "d-flex align-center" }, {
            default: _withCtx$4(() => [
              _cache[3] || (_cache[3] = _createTextVNode$4(" 原盘预览 ", -1)),
              _createVNode$4(_component_VSpacer),
              _createVNode$4(_component_VBtn, {
                icon: "mdi-close",
                variant: "text",
                size: "small",
                onClick: _cache[0] || (_cache[0] = $event => (open.value = false))
              })
            ]),
            _: 1
          }),
          (__props.item)
            ? (_openBlock$4(), _createBlock$4(_component_VCardSubtitle, {
                key: 0,
                class: "text-caption"
              }, {
                default: _withCtx$4(() => [
                  _createTextVNode$4(_toDisplayString$4(__props.item.display_title) + " · " + _toDisplayString$4(__props.item.size_text), 1)
                ]),
                _: 1
              }))
            : _createCommentVNode$4("", true),
          _createVNode$4(_component_VDivider),
          _createVNode$4(_component_VCardText, null, {
            default: _withCtx$4(() => [
              (errorMessage.value)
                ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                    key: 0,
                    type: "error",
                    variant: "tonal",
                    density: "compact",
                    class: "mb-2"
                  }, {
                    default: _withCtx$4(() => [
                      _createTextVNode$4(_toDisplayString$4(errorMessage.value), 1)
                    ]),
                    _: 1
                  }))
                : _createCommentVNode$4("", true),
              (dvText.value)
                ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                    key: 1,
                    type: "info",
                    variant: "tonal",
                    density: "compact",
                    class: "mb-2"
                  }, {
                    default: _withCtx$4(() => [
                      _createTextVNode$4(_toDisplayString$4(dvText.value), 1)
                    ]),
                    _: 1
                  }))
                : _createCommentVNode$4("", true),
              (warning.value)
                ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                    key: 2,
                    type: "warning",
                    variant: "tonal",
                    density: "compact",
                    class: "mb-2"
                  }, {
                    default: _withCtx$4(() => [
                      _createTextVNode$4(_toDisplayString$4(warning.value), 1)
                    ]),
                    _: 1
                  }))
                : _createCommentVNode$4("", true),
              (multiDisc.value)
                ? (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 3 }, [
                    _createVNode$4(_component_VAlert, {
                      type: "info",
                      variant: "tonal",
                      density: "compact",
                      class: "mb-2"
                    }, {
                      default: _withCtx$4(() => [
                        _createTextVNode$4(" 该影片为多盘合并（" + _toDisplayString$4(discs.value.length) + " 张盘）：整理时会把各盘正片按顺序拼成一个 MKV，章节按「上 / 中 / 下」篇章组织；可为每张盘分别选择播放列表、要保留的音轨与字幕。 ", 1)
                      ]),
                      _: 1
                    }),
                    (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(discs.value, (disc, discIndex) => {
                      return (_openBlock$4(), _createElementBlock$4("div", {
                        key: discKey(disc, discIndex),
                        class: "disc-block mb-3"
                      }, [
                        _createElementVNode$4("div", _hoisted_1$4, [
                          _createVNode$4(_component_VIcon, {
                            icon: "mdi-disc",
                            size: "16",
                            class: "me-1"
                          }),
                          _createElementVNode$4("span", _hoisted_2$4, _toDisplayString$4(disc.disc_label || ('Disc ' + (disc.disc_number || discIndex + 1))), 1),
                          (disc.parts && disc.parts.length)
                            ? (_openBlock$4(), _createElementBlock$4("span", _hoisted_3$4, _toDisplayString$4(disc.parts.length) + " 段正片", 1))
                            : _createCommentVNode$4("", true),
                          (disc.duration)
                            ? (_openBlock$4(), _createElementBlock$4("span", _hoisted_4$4, _toDisplayString$4(Math.round(disc.duration / 60)) + " 分钟", 1))
                            : _createCommentVNode$4("", true),
                          _createVNode$4(_component_VSpacer),
                          _createElementVNode$4("span", _hoisted_5$4, _toDisplayString$4(disc.image_path || disc.preview?.disc_dir || disc.disc_dir), 1)
                        ]),
                        (disc.preview_error)
                          ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_6$4, _toDisplayString$4(disc.preview_error), 1))
                          : (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 1 }, [
                              _cache[7] || (_cache[7] = _createElementVNode$4("div", { class: "text-caption text-medium-emphasis mb-1" }, "候选播放列表", -1)),
                              ((disc.preview && disc.preview.playlists || []).length)
                                ? (_openBlock$4(), _createBlock$4(_component_VSelect, {
                                    key: 0,
                                    "model-value": discChoice(disc, discIndex).playlist,
                                    items: discPlaylistOptions(disc),
                                    label: "整理时使用的播放列表",
                                    density: "compact",
                                    "hide-details": "",
                                    class: "mb-2",
                                    "onUpdate:modelValue": (v) => onDiscPlaylistChange(disc, discIndex, v)
                                  }, null, 8, ["model-value", "items", "onUpdate:modelValue"]))
                                : (_openBlock$4(), _createElementBlock$4("div", _hoisted_7$4, _toDisplayString$4((disc.preview && disc.preview.warning) || '无候选播放列表'), 1)),
                              (!discChoice(disc, discIndex).playlist && (disc.auto_playlists || []).length)
                                ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_8$4, [
                                    _createTextVNode$4(" 自动：将封装该盘 " + _toDisplayString$4((disc.auto_playlists || []).length) + " 段正片 ", 1),
                                    (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(disc.auto_playlists, (pl) => {
                                      return (_openBlock$4(), _createElementBlock$4("span", {
                                        key: 'ap-' + pl.name,
                                        class: "ms-1"
                                      }, _toDisplayString$4(pl.name) + "（" + _toDisplayString$4(pl.duration) + "）", 1))
                                    }), 128))
                                  ]))
                                : _createCommentVNode$4("", true),
                              _createElementVNode$4("div", _hoisted_9$4, "音轨（勾选要保留的，" + _toDisplayString$4((disc.preview && disc.preview.audio || []).length) + " 条）", 1),
                              (!(disc.preview && disc.preview.audio || []).length)
                                ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                                    key: 3,
                                    type: "info",
                                    variant: "tonal",
                                    density: "compact",
                                    class: "mb-2"
                                  }, {
                                    default: _withCtx$4(() => [...(_cache[4] || (_cache[4] = [
                                      _createTextVNode$4(" 未读取到音轨信息 ", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : (_openBlock$4(true), _createElementBlock$4(_Fragment$3, { key: 4 }, _renderList$3((disc.preview.audio || []), (track) => {
                                    return (_openBlock$4(), _createBlock$4(_component_VCheckboxBtn, {
                                      key: 'da-' + track.index,
                                      "model-value": discChoice(disc, discIndex).audio_tracks.includes(track.index),
                                      label: track.label,
                                      "hide-details": "",
                                      density: "compact",
                                      class: "d-block mb-1",
                                      "onUpdate:modelValue": $event => (toggleDiscAudio(disc, discIndex, track.index))
                                    }, null, 8, ["model-value", "label", "onUpdate:modelValue"]))
                                  }), 128)),
                              _createElementVNode$4("div", _hoisted_10$4, "字幕（勾选要保留的，" + _toDisplayString$4((disc.preview && disc.preview.subtitle || []).length) + " 条）", 1),
                              (!(disc.preview && disc.preview.subtitle || []).length)
                                ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                                    key: 5,
                                    type: "info",
                                    variant: "tonal",
                                    density: "compact"
                                  }, {
                                    default: _withCtx$4(() => [...(_cache[5] || (_cache[5] = [
                                      _createTextVNode$4(" 该片段没有字幕轨，可考虑使用外挂字幕 ", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 6 }, [
                                    (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3((disc.preview.subtitle || []), (track) => {
                                      return (_openBlock$4(), _createBlock$4(_component_VCheckboxBtn, {
                                        key: 'ds-' + track.index,
                                        "model-value": discChoice(disc, discIndex).subtitle_tracks.includes(track.index),
                                        label: track.label,
                                        "hide-details": "",
                                        density: "compact",
                                        class: "d-block mb-1",
                                        "onUpdate:modelValue": $event => (toggleDiscSubtitle(disc, discIndex, track.index))
                                      }, null, 8, ["model-value", "label", "onUpdate:modelValue"]))
                                    }), 128)),
                                    _cache[6] || (_cache[6] = _createElementVNode$4("div", { class: "text-caption text-medium-emphasis mt-1" }, " 一条都不选则输出不含字幕；图形字幕（PGS）会原样搬进 MKV。 ", -1))
                                  ], 64))
                            ], 64))
                      ]))
                    }), 128))
                  ], 64))
                : _createCommentVNode$4("", true),
              (!multiDisc.value)
                ? (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 4 }, [
                    _cache[13] || (_cache[13] = _createElementVNode$4("div", { class: "text-subtitle-2 mb-1" }, "候选播放列表", -1)),
                    _createVNode$4(_component_VSelect, {
                      "model-value": chosenPlaylist.value,
                      items: playlistItems.value,
                      label: "整理时使用的播放列表",
                      density: "compact",
                      "hide-details": "",
                      class: "mb-2",
                      "onUpdate:modelValue": onPlaylistChange
                    }, null, 8, ["model-value", "items"]),
                    _cache[14] || (_cache[14] = _createElementVNode$4("div", { class: "text-caption text-medium-emphasis mb-3" }, " 时长最长的通常就是正片；带“已选中”标记的是自动判定结果。括号里提示“内容相同”的条目指向同一段视频（不同菜单入口），选任一条结果一致。切换后会重新读取该播放列表的音轨与字幕。 ", -1)),
                    _cache[15] || (_cache[15] = _createElementVNode$4("div", { class: "text-subtitle-2 mb-1" }, "视频", -1)),
                    _createElementVNode$4("div", _hoisted_11$4, [
                      (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(videoTracks.value, (track) => {
                        return (_openBlock$4(), _createElementBlock$4("span", {
                          key: `v-${track.index}`,
                          class: "me-3"
                        }, _toDisplayString$4(track.label), 1))
                      }), 128)),
                      (!videoTracks.value.length)
                        ? (_openBlock$4(), _createElementBlock$4("span", _hoisted_12$4, "无"))
                        : _createCommentVNode$4("", true)
                    ]),
                    (dvdNote.value)
                      ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                          key: 0,
                          type: "info",
                          variant: "tonal",
                          density: "compact",
                          class: "mb-2"
                        }, {
                          default: _withCtx$4(() => [
                            _createTextVNode$4(_toDisplayString$4(dvdNote.value), 1)
                          ]),
                          _: 1
                        }))
                      : _createCommentVNode$4("", true),
                    (languageSource.value)
                      ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                          key: 1,
                          type: "success",
                          variant: "tonal",
                          density: "compact",
                          class: "mb-2"
                        }, {
                          default: _withCtx$4(() => [...(_cache[8] || (_cache[8] = [
                            _createTextVNode$4(" 语言来自原盘节目描述（mkvmerge）：音轨与字幕的语言、声道均按实际播放列表读取。 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (audioUnknown.value || subtitleUnknown.value)
                        ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                            key: 2,
                            type: "info",
                            variant: "tonal",
                            density: "compact",
                            class: "mb-2"
                          }, {
                            default: _withCtx$4(() => [...(_cache[9] || (_cache[9] = [
                              _createTextVNode$4(" 原盘没有写入可识别的语言标记（或未安装 mkvmerge），语言显示为“未标注”。可先全部保留，播放器里再切换。 ", -1)
                            ]))]),
                            _: 1
                          }))
                        : _createCommentVNode$4("", true),
                    _cache[16] || (_cache[16] = _createElementVNode$4("div", { class: "text-subtitle-2 mb-1" }, "音轨（勾选要保留的）", -1)),
                    (!audioTracks.value.length)
                      ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                          key: 3,
                          type: "info",
                          variant: "tonal",
                          density: "compact",
                          class: "mb-2"
                        }, {
                          default: _withCtx$4(() => [...(_cache[10] || (_cache[10] = [
                            _createTextVNode$4(" 未读取到音轨信息 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock$4(true), _createElementBlock$4(_Fragment$3, { key: 4 }, _renderList$3(audioTracks.value, (track) => {
                          return (_openBlock$4(), _createBlock$4(_component_VCheckboxBtn, {
                            key: `a-${track.index}`,
                            "model-value": chosenAudio.value.includes(track.index),
                            label: track.label,
                            "hide-details": "",
                            density: "compact",
                            class: "d-block mb-1",
                            "onUpdate:modelValue": $event => (toggleAudio(track.index))
                          }, null, 8, ["model-value", "label", "onUpdate:modelValue"]))
                        }), 128)),
                    _cache[17] || (_cache[17] = _createElementVNode$4("div", { class: "text-subtitle-2 mb-1 mt-3" }, "字幕（勾选要保留的）", -1)),
                    (!subtitleTracks.value.length)
                      ? (_openBlock$4(), _createBlock$4(_component_VAlert, {
                          key: 5,
                          type: "info",
                          variant: "tonal",
                          density: "compact"
                        }, {
                          default: _withCtx$4(() => [...(_cache[11] || (_cache[11] = [
                            _createTextVNode$4(" 该片段没有字幕轨，可考虑使用外挂字幕 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 6 }, [
                          (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(subtitleTracks.value, (track) => {
                            return (_openBlock$4(), _createBlock$4(_component_VCheckboxBtn, {
                              key: `s-${track.index}`,
                              "model-value": chosenSubtitle.value.includes(track.index),
                              label: track.label,
                              "hide-details": "",
                              density: "compact",
                              class: "d-block mb-1",
                              "onUpdate:modelValue": $event => (toggleSubtitle(track.index))
                            }, null, 8, ["model-value", "label", "onUpdate:modelValue"]))
                          }), 128)),
                          _cache[12] || (_cache[12] = _createElementVNode$4("div", { class: "text-caption text-medium-emphasis mt-1" }, " 一条都不选则输出不含字幕；图形字幕（PGS）会原样搬进 MKV。 ", -1))
                        ], 64))
                  ], 64))
                : _createCommentVNode$4("", true)
            ]),
            _: 1
          }),
          _createVNode$4(_component_VDivider),
          _createVNode$4(_component_VCardActions, null, {
            default: _withCtx$4(() => [
              (!multiDisc.value)
                ? (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 0 }, [
                    _createVNode$4(_component_VChip, {
                      size: "small",
                      variant: "tonal",
                      class: "me-2"
                    }, {
                      default: _withCtx$4(() => [
                        _createTextVNode$4("已选音轨 " + _toDisplayString$4(chosenAudio.value.length), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$4(_component_VChip, {
                      size: "small",
                      variant: "tonal"
                    }, {
                      default: _withCtx$4(() => [
                        _createTextVNode$4("已选字幕 " + _toDisplayString$4(chosenSubtitle.value.length), 1)
                      ]),
                      _: 1
                    })
                  ], 64))
                : (_openBlock$4(), _createBlock$4(_component_VChip, {
                    key: 1,
                    size: "small",
                    variant: "tonal",
                    class: "me-2"
                  }, {
                    default: _withCtx$4(() => [
                      _createTextVNode$4("多盘 " + _toDisplayString$4(discs.value.length) + " 张，已选择 " + _toDisplayString$4(discChosenCount.value) + " 张", 1)
                    ]),
                    _: 1
                  })),
              _createVNode$4(_component_VSpacer),
              _createVNode$4(_component_VBtn, {
                variant: "text",
                loading: loading.value,
                "prepend-icon": "mdi-refresh",
                onClick: _cache[1] || (_cache[1] = $event => (refresh(chosenPlaylist.value)))
              }, {
                default: _withCtx$4(() => [...(_cache[18] || (_cache[18] = [
                  _createTextVNode$4(" 重新读取 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode$4(_component_VBtn, {
                color: "primary",
                variant: "flat",
                "prepend-icon": "mdi-check",
                loading: loading.value,
                onClick: apply
              }, {
                default: _withCtx$4(() => [...(_cache[19] || (_cache[19] = [
                  _createTextVNode$4(" 应用选择 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode$4(_component_VBtn, {
                color: "success",
                variant: "flat",
                "prepend-icon": "mdi-play",
                loading: loading.value,
                onClick: startNow
              }, {
                default: _withCtx$4(() => [...(_cache[20] || (_cache[20] = [
                  _createTextVNode$4(" 开始整理 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ]),
            _: 1
          })
        ]),
        _: 1
      })
    ]),
    _: 1
  }, 8, ["modelValue"]))
}
}

};
const PreviewDialog = /*#__PURE__*/_export_sfc(_sfc_main$4, [['__scopeId',"data-v-f8761a16"]]);

const {createElementVNode:_createElementVNode$3,toDisplayString:_toDisplayString$3,resolveComponent:_resolveComponent$3,createVNode:_createVNode$3,createTextVNode:_createTextVNode$3,withCtx:_withCtx$3,openBlock:_openBlock$3,createElementBlock:_createElementBlock$3,createCommentVNode:_createCommentVNode$3,createBlock:_createBlock$3,renderList:_renderList$2,Fragment:_Fragment$2,normalizeClass:_normalizeClass$2,withModifiers:_withModifiers,withKeys:_withKeys$1} = await importShared('vue');


const _hoisted_1$3 = { class: "pane" };
const _hoisted_2$3 = {
  key: 0,
  class: "bulk-bar"
};
const _hoisted_3$3 = { class: "bulk-text" };
const _hoisted_4$3 = { class: "bulk-actions" };
const _hoisted_5$3 = { class: "filter-bar" };
const _hoisted_6$3 = {
  key: 4,
  class: "poster-grid"
};
const _hoisted_7$3 = ["onClick", "onKeyup"];
const _hoisted_8$3 = ["src", "alt"];
const _hoisted_9$3 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_10$3 = { class: "poster-tags" };
const _hoisted_11$3 = {
  key: 0,
  class: "poster-kind"
};
const _hoisted_12$3 = {
  key: 1,
  class: "poster-multi"
};
const _hoisted_13$3 = {
  key: 2,
  class: "poster-progress"
};
const _hoisted_14$2 = ["onClick"];
const _hoisted_15$1 = { class: "poster-meta" };
const _hoisted_16$1 = ["title"];
const _hoisted_17$1 = { class: "poster-sub" };
const _hoisted_18$1 = { class: "text-subtitle-1" };
const _hoisted_19$1 = { class: "detail-top" };
const _hoisted_20$1 = { class: "detail-poster" };
const _hoisted_21$1 = ["src", "alt"];
const _hoisted_22$1 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_23$1 = { class: "detail-head-info" };
const _hoisted_24$1 = { class: "detail-chips" };
const _hoisted_25$1 = {
  key: 0,
  class: "mt-2"
};
const _hoisted_26$1 = { class: "text-caption text-medium-emphasis mt-1" };
const _hoisted_27$1 = {
  key: 1,
  class: "text-caption text-error mt-2"
};
const _hoisted_28$1 = {
  key: 2,
  class: "text-caption text-success mt-2"
};
const _hoisted_29$1 = { class: "detail-grid" };
const _hoisted_30$1 = { class: "detail-row" };
const _hoisted_31$1 = { class: "detail-row" };
const _hoisted_32$1 = { class: "detail-row" };
const _hoisted_33$1 = { class: "detail-row" };
const _hoisted_34$1 = { class: "detail-row detail-row--stack" };
const _hoisted_35$1 = {
  key: 0,
  class: "detail-sub"
};
const _hoisted_36$1 = { class: "detail-row" };
const _hoisted_37$1 = { class: "detail-row" };
const _hoisted_38$1 = { key: 0 };
const _hoisted_39$1 = { class: "detail-row" };
const _hoisted_40$1 = { class: "detail-row" };
const _hoisted_41$1 = {
  key: 0,
  class: "detail-row detail-row--stack"
};
const _hoisted_42$1 = { key: 0 };
const _hoisted_43$1 = { key: 1 };
const _hoisted_44$1 = {
  key: 1,
  class: "detail-row"
};
const _hoisted_45$1 = { class: "detail-row" };
const _hoisted_46$1 = {
  key: 2,
  class: "detail-row"
};
const _hoisted_47$1 = {
  key: 3,
  class: "detail-row"
};
const _hoisted_48$1 = { class: "detail-section-title" };
const _hoisted_49$1 = { class: "disc-list" };
const _hoisted_50$1 = { class: "disc-head" };
const _hoisted_51$1 = { class: "disc-name" };
const _hoisted_52$1 = {
  key: 0,
  class: "disc-meta"
};
const _hoisted_53 = {
  key: 1,
  class: "disc-meta"
};
const _hoisted_54 = { class: "disc-path" };
const _hoisted_55 = {
  key: 0,
  class: "disc-meta"
};
const _hoisted_56 = {
  key: 1,
  class: "disc-parts"
};
const _hoisted_57 = { class: "disc-meta" };
const _hoisted_58 = {
  key: 0,
  class: "disc-meta"
};

const {computed: computed$3,ref: ref$3,watch: watch$2} = await importShared('vue');


const _sfc_main$3 = {
  __name: 'PendingPane',
  props: {
  pending: { type: Array, default: () => [] },
  progress: { type: Object, default: () => ({}) },
  processMode: { type: String, default: 'manual' },
  loading: { type: Boolean, default: false },
  choices: { type: Object, default: () => ({}) },
  refreshTick: { type: Number, default: 0 },
},
  emits: ['refresh', 'notify', 'notify-error', 'choice'],
  setup(__props, { emit: __emit }) {

/**
 * 待整理：海报墙展示待整理（含失败）的原盘；点海报进入详情，可预览选择播放列表/音轨/字幕、
 * 单独或批量开始整理、恢复失败记录、重新检测原盘动态范围。
 */
const props = __props;

const emit = __emit;

const submitting = ref$3(false);
const resetting = ref$3(false);
const rechecking = ref$3(false);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$3(null);
const selectedIds = ref$3([]);
const detail = ref$3(null);
const detailId = ref$3('');
const previewOpen = ref$3(false);
const previewItem = ref$3(null);
const keyword = ref$3('');
const onlyFailed = ref$3(false);
const sortKey = ref$3('time');

const SORT_OPTIONS = [
  { title: '最近检查在前', value: 'time' },
  { title: '原盘体积从大到小', value: 'size' },
  { title: '影片名', value: 'title' },
];

// 按检查时间由近到远，缺时间的排最后
const rows = computed$3(() => {
  const list = [...(props.pending || [])];
  const key = String(keyword.value || '').trim().toLowerCase();
  const filtered = list.filter(row => {
    if (onlyFailed.value && row.status !== 'failed') return false
    if (!key) return true
    const text = `${row.display_title || ''} ${row.title || ''} ${row.movie_dir || ''} ${row.source_name || ''}`.toLowerCase();
    return text.includes(key)
  });
  return filtered.sort((a, b) => {
    if (sortKey.value === 'size') return (Number(b.size) || 0) - (Number(a.size) || 0)
    if (sortKey.value === 'title') return String(a.display_title || '').localeCompare(String(b.display_title || ''), 'zh')
    return String(b.checked_at || '').localeCompare(String(a.checked_at || ''))
  })
});

const failedCount = computed$3(() => (props.pending || []).filter(row => row.status === 'failed').length);

const selectedCount = computed$3(() => selectedIds.value.filter(id => rows.value.some(r => r.id === id)).length);

// 在「全部整理」前提供「整理已选」；按钮排列与样式与批量操作栏一致

/**
 * 勾选/取消海报右下角的选择圆点。
 *
 * @param {object} row 任务
 */
function toggleSelect(row) {
  const id = row && row.id;
  if (!id) return
  const idx = selectedIds.value.indexOf(id);
  if (idx >= 0) selectedIds.value.splice(idx, 1);
  else selectedIds.value.push(id);
}

/**
 * 判断任务是否已被勾选。
 *
 * @param {object} row 任务
 * @returns {boolean} 是否已选
 */
function isSelected(row) {
  return !!(row && row.id && selectedIds.value.includes(row.id))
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

/**
 * 提交整理已勾选的待处理原盘。
 */
function startSelected() {
  const targets = rows.value.filter(row => isSelected(row)).map(row => row.id);
  if (!targets.length) {
    emit('notify-error', '请先勾选要整理的原盘');
    return
  }
  return startProcess(targets, props.choices || null, '')
}

// 点开的详情项目始终取最新列表里的版本，进度会实时变化
const detailRow = computed$3(() => {
  if (!detailId.value) return null
  return (props.pending || []).find(row => row.id === detailId.value) || detail.value || null
});

function openDetail(row) {
  detail.value = row;
  detailId.value = row ? row.id : '';
}

function closeDetail() {
  detailId.value = '';
  detail.value = null;
  previewOpen.value = false;
}

/**
 * 状态颜色。
 * @param {string} status 状态
 */
function statusColor(status) {
  if (status === 'failed') return 'error'
  if (status === 'running') return 'info'
  if (status === 'canceled') return 'deep-orange'
  return 'warning'
}

/**
 * 载体类型。
 * @param {object} row 任务
 */
function discType(row) {
  if (row && row.disc_format === 'dvd') return 'DVD'
  if (row && (row.from_image || row.image_path)) return 'ISO'
  return 'BDMV'
}

function discTypeColor(row) {
  const kind = discType(row);
  if (kind === 'ISO') return 'info'
  if (kind === 'DVD') return 'warning'
  return 'secondary'
}

/**
 * 把动态范围拆成单独的标签（如 "DV + HDR10" → ["DV", "HDR10"]）。
 * @param {string} range 动态范围文本
 * @returns {string[]} 各标签文本
 */
function rangeList(range) {
  return String(range || '')
    .split('+')
    .map(part => part.trim())
    .filter(Boolean)
}

function rangeColor(range) {
  const value = String(range || '').toUpperCase();
  if (value.includes('DV')) return 'deep-purple'
  if (value.includes('HDR') || value.includes('HLG')) return 'amber'
  return 'grey'
}

function sourceText(row) {
  const kind = row.source === 'download' ? '下载' : '媒体库';
  const text = row.source_name ? `${kind}：${row.source_name}` : kind;
  return row.from_image ? `${text} · ISO 镜像` : text
}

/**
 * 判断任务是否为多盘合并（同一部电影多个盘）。
 * @param {object} row 任务
 */
function isMultiDisc(row) {
  return !!(row && row.discs_merged && Array.isArray(row.discs) && row.discs.length > 1)
}

/**
 * 盘的展示名（Disc N）。
 * @param {object} disc 盘信息
 * @param {number} index 序号
 */
function discTitle(disc, index) {
  if (disc && (disc.disc_label || disc.disc_number)) return disc.disc_label || `Disc ${disc.disc_number}`
  return `Disc ${index + 1}`
}

/**
 * 盘的正片段数（多篇时如「2 段」）。
 * @param {object} disc 盘信息
 */
function discPartCount(disc) {
  return (disc && Array.isArray(disc.parts)) ? disc.parts.length : 0
}

/**
 * 盘的总时长文本。
 * @param {object} disc 盘信息
 */
/**
 * 多盘 — 某张盘的手动选择摘要（播放列表 / 音轨数 / 字幕数），未选择时返回空串。
 * @param {object} disc 盘信息
 */
function discChoiceSummary(disc) {
  if (!disc) return ''
  const parts = [];
  if (disc.chosen_playlist) parts.push('播放列表 ' + disc.chosen_playlist);
  if (disc.audio_chosen) parts.push('音轨 ' + ((disc.chosen_audio || []).length || 1) + ' 条');
  if (disc.subtitle_chosen) parts.push('字幕 ' + (disc.chosen_subtitles || []).length + ' 条');
  return parts.join(' / ')
}

function discDuration(disc) {
  const total = Number((disc && disc.duration) || 0);
  if (!total) return ''
  return total >= 3600 ? `${Math.floor(total / 3600)} 小时 ${Math.round((total % 3600) / 60)} 分钟` : `${Math.round(total / 60)} 分钟`
}

function failReason(row) {
  if (!row || row.status !== 'failed') return ''
  const text = String(row.message || '').replace(/^处理失败：/, '').trim();
  return text || '未知原因'
}

/**
 * 提交整理任务。
 * @param {string[]} ids 任务标识列表
 * @param {object|null} choices 逐项选择
 * @param {string} label 确认标题
 */
async function startProcess(ids, choices, label) {
  const targets = (ids || []).filter(Boolean);
  if (!targets.length) {
    emit('notify-error', '没有可整理的待处理原盘');
    return
  }
  if (!(await askConfirm(`确认开始整理${label ? `《${label}》` : ` ${targets.length} 部电影`}？任务将逐部串行执行。`, { title: '开始整理', confirmText: '开始整理' }))) return
  submitting.value = true;
  try {
    const picked = {};
    if (choices && Object.keys(choices).length) {
      targets.forEach(id => { if (choices[id]) picked[id] = choices[id]; });
    } else {
      targets.forEach(id => { if (props.choices && props.choices[id]) picked[id] = props.choices[id]; });
    }
    const data = await processItems(targets, Object.keys(picked).length ? picked : null);
    if (data && data.success === false) {
      emit('notify-error', '提交整理失败：' + ((data && data.message) || '未知原因'));
      return
    }
    emit('notify', (data && data.message) || '已提交整理任务');
    if (targets.length === 1 && detailId.value === targets[0]) closeDetail();
    const submitted = new Set(targets);
    selectedIds.value = selectedIds.value.filter(id => !submitted.has(id));
    emit('refresh');
  } catch (err) {
    emit('notify-error', '提交整理失败：' + (err && err.message ? err.message : err));
  } finally {
    submitting.value = false;
  }
}

function startOne(row) {
  return startProcess([row.id], props.choices || null, row.display_title || row.title || '')
}

/**
 * 重置失败记录为未整理。
 * @param {object|null} row 任务；null 表示重置全部失败
 */
async function resetFailure(row) {
  const payload = row ? { ids: [row.id] } : { all: true };
  const label = row ? `《${row.display_title || row.title || ''}》` : '全部失败记录';
  if (!(await askConfirm(`确认把${label}恢复为未整理？`, { title: '恢复为未整理', confirmText: '恢复' }))) return
  resetting.value = true;
  try {
    const data = await resetFailed(payload);
    if (data && data.success === false) {
      emit('notify-error', '恢复失败：' + ((data && data.message) || '未知原因'));
      return
    }
    emit('notify', (data && data.message) || '已恢复');
    emit('refresh');
  } catch (err) {
    emit('notify-error', '恢复失败：' + (err && err.message ? err.message : err));
  } finally {
    resetting.value = false;
  }
}

/**
 * 重新检测待整理原盘的动态范围与最佳音轨。
 */
async function recheckRanges() {
  rechecking.value = true;
  try {
    const data = await recheckVideo();
    if (data && data.success === false) {
      emit('notify-error', '重检失败：' + ((data && data.message) || '未知原因'));
      return
    }
    emit('notify', `动态范围重检完成：${(data && data.checked) || 0} 部`);
    emit('refresh');
  } catch (err) {
    emit('notify-error', '重检失败：' + (err && err.message ? err.message : err));
  } finally {
    rechecking.value = false;
  }
}

/**
 * 打开原盘预览弹窗。
 * @param {object} row 任务
 */
function openPreview(row) {
  previewItem.value = row;
  previewOpen.value = true;
}

/**
 * 预览里应用选择：记录到 choices。
 * @param {object} choice {id, playlist, audio_tracks, subtitle_tracks}
 */
function applyChoice(choice) {
  if (!choice || !choice.id) return
  emit('choice', { [choice.id]: choice });
  if (choice.discs && Object.keys(choice.discs).length) {
    const selected = Object.values(choice.discs).filter(row => row && (row.playlist || row.audio_tracks || row.subtitle_tracks)).length;
    emit('notify', `已记录多盘选择：${selected} 张盘（共 ${Object.keys(choice.discs).length} 张）`);
    return
  }
  const count = (choice.audio_tracks || []).length;
  const subs = (choice.subtitle_tracks || []).length;
  emit('notify', `已记录选择：${choice.playlist || '自动'} / 音轨 ${count || '全部'} / 字幕 ${subs}`);
}

/**
 * 预览里直接开始整理这一部。
 * @param {object} choice 选择
 */
function startFromPreview(choice) {
  if (!choice || !choice.id) return
  emit('choice', { [choice.id]: choice });
  const title = (previewItem.value && (previewItem.value.display_title || previewItem.value.title)) || '';
  startProcess([choice.id], { [choice.id]: choice }, title);
}

// 列表刷新时同步详情对象（保持打开）
watch$2(() => props.refreshTick, () => {
  if (detailId.value) {
    const fresh = (props.pending || []).find(row => row.id === detailId.value);
    if (fresh) detail.value = fresh;
  }
});

// 待整理列表变化时移除已不存在的勾选项
watch$2(() => props.pending, (list) => {
  const valid = new Set((list || []).map(row => row && row.id).filter(Boolean));
  selectedIds.value = selectedIds.value.filter(id => valid.has(id));
}, { deep: true });

return (_ctx, _cache) => {
  const _component_v_spacer = _resolveComponent$3("v-spacer");
  const _component_v_btn = _resolveComponent$3("v-btn");
  const _component_v_text_field = _resolveComponent$3("v-text-field");
  const _component_v_select = _resolveComponent$3("v-select");
  const _component_v_switch = _resolveComponent$3("v-switch");
  const _component_v_alert = _resolveComponent$3("v-alert");
  const _component_v_icon = _resolveComponent$3("v-icon");
  const _component_v_progress_linear = _resolveComponent$3("v-progress-linear");
  const _component_v_card_title = _resolveComponent$3("v-card-title");
  const _component_v_divider = _resolveComponent$3("v-divider");
  const _component_v_chip = _resolveComponent$3("v-chip");
  const _component_v_card_text = _resolveComponent$3("v-card-text");
  const _component_v_card_actions = _resolveComponent$3("v-card-actions");
  const _component_v_card = _resolveComponent$3("v-card");
  const _component_v_dialog = _resolveComponent$3("v-dialog");

  return (_openBlock$3(), _createElementBlock$3("section", _hoisted_1$3, [
    _cache[40] || (_cache[40] = _createElementVNode$3("div", { class: "pane-head" }, [
      _createElementVNode$3("div", null, [
        _createElementVNode$3("h2", null, "待整理"),
        _createElementVNode$3("p", null, "点海报进入详情，可预览选择播放列表/音轨/字幕，再单部或批量开始整理；失败记录可恢复为未整理")
      ])
    ], -1)),
    (__props.pending.length)
      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_2$3, [
          _createElementVNode$3("span", _hoisted_3$3, "已选 " + _toDisplayString$3(selectedCount.value) + " / " + _toDisplayString$3(rows.value.length), 1),
          _createVNode$3(_component_v_spacer),
          _createElementVNode$3("div", _hoisted_4$3, [
            _createVNode$3(_component_v_btn, {
              variant: "text",
              "prepend-icon": "mdi-refresh",
              loading: __props.loading,
              onClick: _cache[0] || (_cache[0] = $event => (emit('refresh')))
            }, {
              default: _withCtx$3(() => [...(_cache[14] || (_cache[14] = [
                _createTextVNode$3("刷新", -1)
              ]))]),
              _: 1
            }, 8, ["loading"]),
            _createVNode$3(_component_v_btn, {
              color: "primary",
              variant: "flat",
              size: "small",
              "prepend-icon": "mdi-playlist-check",
              loading: submitting.value,
              disabled: !selectedCount.value,
              onClick: startSelected
            }, {
              default: _withCtx$3(() => [...(_cache[15] || (_cache[15] = [
                _createTextVNode$3("整理已选", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"]),
            _createVNode$3(_component_v_btn, {
              color: "primary",
              variant: "tonal",
              size: "small",
              "prepend-icon": "mdi-playlist-play",
              loading: submitting.value,
              disabled: !rows.value.length,
              onClick: _cache[1] || (_cache[1] = $event => (startProcess(rows.value.map(r => r.id), __props.choices, '')))
            }, {
              default: _withCtx$3(() => [...(_cache[16] || (_cache[16] = [
                _createTextVNode$3("全部整理", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"])
          ])
        ]))
      : _createCommentVNode$3("", true),
    _createElementVNode$3("div", _hoisted_5$3, [
      _createVNode$3(_component_v_text_field, {
        modelValue: keyword.value,
        "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((keyword).value = $event)),
        density: "compact",
        variant: "outlined",
        "hide-details": "",
        placeholder: "搜索片名 / 目录 / 来源",
        clearable: "",
        class: "filter-search"
      }, null, 8, ["modelValue"]),
      _createVNode$3(_component_v_select, {
        modelValue: sortKey.value,
        "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((sortKey).value = $event)),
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
        "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((onlyFailed).value = $event)),
        label: "只看失败",
        "hide-details": "",
        inset: "",
        density: "compact",
        color: "primary",
        class: "filter-switch"
      }, null, 8, ["modelValue"]),
      _createVNode$3(_component_v_btn, {
        variant: "text",
        size: "small",
        "prepend-icon": "mdi-text-box-search-outline",
        loading: rechecking.value,
        onClick: recheckRanges
      }, {
        default: _withCtx$3(() => [...(_cache[17] || (_cache[17] = [
          _createTextVNode$3("重检动态范围", -1)
        ]))]),
        _: 1
      }, 8, ["loading"]),
      (failedCount.value)
        ? (_openBlock$3(), _createBlock$3(_component_v_btn, {
            key: 0,
            variant: "text",
            size: "small",
            color: "warning",
            "prepend-icon": "mdi-backup-restore",
            loading: resetting.value,
            onClick: _cache[5] || (_cache[5] = $event => (resetFailure(null)))
          }, {
            default: _withCtx$3(() => [...(_cache[18] || (_cache[18] = [
              _createTextVNode$3("全部失败恢复为未整理", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]))
        : _createCommentVNode$3("", true)
    ]),
    (__props.loading && !__props.pending.length)
      ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
          key: 1,
          type: "info",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$3(() => [...(_cache[19] || (_cache[19] = [
            _createTextVNode$3("加载中…", -1)
          ]))]),
          _: 1
        }))
      : (!__props.pending.length)
        ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
            key: 2,
            type: "info",
            variant: "tonal",
            density: "compact"
          }, {
            default: _withCtx$3(() => [...(_cache[20] || (_cache[20] = [
              _createTextVNode$3(" 没有待整理的原盘。点击「立即扫描」重新检查；自动模式下扫描后会直接开始处理。 ", -1)
            ]))]),
            _: 1
          }))
        : (!rows.value.length)
          ? (_openBlock$3(), _createBlock$3(_component_v_alert, {
              key: 3,
              type: "info",
              variant: "tonal",
              density: "compact"
            }, {
              default: _withCtx$3(() => [...(_cache[21] || (_cache[21] = [
                _createTextVNode$3("没有符合条件的原盘。", -1)
              ]))]),
              _: 1
            }))
          : (_openBlock$3(), _createElementBlock$3("div", _hoisted_6$3, [
              (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(rows.value, (row) => {
                return (_openBlock$3(), _createElementBlock$3("article", {
                  key: row.id,
                  class: _normalizeClass$2(["poster-card", { selected: isSelected(row) }])
                }, [
                  _createElementVNode$3("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (openDetail(row)),
                    onKeyup: _withKeys$1($event => (openDetail(row)), ["enter"])
                  }, [
                    (row.poster_url)
                      ? (_openBlock$3(), _createElementBlock$3("img", {
                          key: 0,
                          src: row.poster_url,
                          alt: row.display_title,
                          loading: "lazy"
                        }, null, 8, _hoisted_8$3))
                      : (_openBlock$3(), _createElementBlock$3("div", _hoisted_9$3, [
                          _createVNode$3(_component_v_icon, {
                            icon: "mdi-disc",
                            size: "34"
                          }),
                          _createElementVNode$3("span", null, _toDisplayString$3(row.display_title), 1)
                        ])),
                    _createElementVNode$3("div", _hoisted_10$3, [
                      _createElementVNode$3("span", {
                        class: _normalizeClass$2(["poster-badge", `badge-${row.status || 'pending'}`])
                      }, _toDisplayString$3(row.status_text || '未整理'), 3),
                      (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(rangeList(row.video_range), (part) => {
                        return (_openBlock$3(), _createElementBlock$3("span", {
                          key: part,
                          class: "poster-range"
                        }, _toDisplayString$3(part), 1))
                      }), 128)),
                      (row.from_image)
                        ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_11$3, "ISO"))
                        : _createCommentVNode$3("", true),
                      (isMultiDisc(row))
                        ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_12$3, "多盘 " + _toDisplayString$3((row.discs || []).length) + " 张", 1))
                        : _createCommentVNode$3("", true)
                    ]),
                    (row.status === 'running')
                      ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_13$3, [
                          _createVNode$3(_component_v_progress_linear, {
                            "model-value": row.progress || 0,
                            color: "info",
                            height: "4"
                          }, null, 8, ["model-value"]),
                          _createElementVNode$3("span", null, _toDisplayString$3(row.progress || 0) + "%", 1)
                        ]))
                      : _createCommentVNode$3("", true),
                    _createElementVNode$3("span", {
                      class: _normalizeClass$2(["poster-check", { on: isSelected(row) }]),
                      onClick: _withModifiers($event => (toggleSelect(row)), ["stop"])
                    }, [
                      _createVNode$3(_component_v_icon, { size: "16" }, {
                        default: _withCtx$3(() => [
                          _createTextVNode$3(_toDisplayString$3(isSelected(row) ? 'mdi-check' : ''), 1)
                        ]),
                        _: 2
                      }, 1024)
                    ], 10, _hoisted_14$2)
                  ], 40, _hoisted_7$3),
                  _createElementVNode$3("div", _hoisted_15$1, [
                    _createElementVNode$3("div", {
                      class: "poster-title",
                      title: row.display_title
                    }, _toDisplayString$3(row.display_title), 9, _hoisted_16$1),
                    _createElementVNode$3("div", _hoisted_17$1, _toDisplayString$3(row.size_text || '-'), 1)
                  ])
                ], 2))
              }), 128))
            ])),
    _createVNode$3(_component_v_dialog, {
      "model-value": !!detailRow.value,
      "max-width": "760",
      scrollable: "",
      "onUpdate:modelValue": _cache[9] || (_cache[9] = (v) => !v && closeDetail())
    }, {
      default: _withCtx$3(() => [
        (detailRow.value)
          ? (_openBlock$3(), _createBlock$3(_component_v_card, { key: 0 }, {
              default: _withCtx$3(() => [
                _createVNode$3(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_icon, {
                      icon: detailRow.value.status === 'failed' ? 'mdi-alert-circle-outline' : 'mdi-disc',
                      class: "me-2",
                      color: statusColor(detailRow.value.status)
                    }, null, 8, ["icon", "color"]),
                    _createElementVNode$3("span", _hoisted_18$1, _toDisplayString$3(detailRow.value.display_title), 1),
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: closeDetail
                    })
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_text, null, {
                  default: _withCtx$3(() => [
                    _createElementVNode$3("div", _hoisted_19$1, [
                      _createElementVNode$3("div", _hoisted_20$1, [
                        (detailRow.value.poster_url)
                          ? (_openBlock$3(), _createElementBlock$3("img", {
                              key: 0,
                              src: detailRow.value.poster_url,
                              alt: detailRow.value.display_title
                            }, null, 8, _hoisted_21$1))
                          : (_openBlock$3(), _createElementBlock$3("div", _hoisted_22$1, [
                              _createVNode$3(_component_v_icon, {
                                icon: "mdi-disc",
                                size: "34"
                              }),
                              _createElementVNode$3("span", null, _toDisplayString$3(detailRow.value.display_title), 1)
                            ]))
                      ]),
                      _createElementVNode$3("div", _hoisted_23$1, [
                        _createElementVNode$3("div", _hoisted_24$1, [
                          _createVNode$3(_component_v_chip, {
                            size: "small",
                            color: statusColor(detailRow.value.status),
                            variant: "flat"
                          }, {
                            default: _withCtx$3(() => [
                              _createTextVNode$3(_toDisplayString$3(detailRow.value.status_text || '未整理'), 1)
                            ]),
                            _: 1
                          }, 8, ["color"]),
                          _createVNode$3(_component_v_chip, {
                            size: "small",
                            color: discTypeColor(detailRow.value),
                            variant: "flat"
                          }, {
                            default: _withCtx$3(() => [
                              _createTextVNode$3(_toDisplayString$3(discType(detailRow.value)), 1)
                            ]),
                            _: 1
                          }, 8, ["color"]),
                          (isMultiDisc(detailRow.value))
                            ? (_openBlock$3(), _createBlock$3(_component_v_chip, {
                                key: 0,
                                size: "small",
                                color: "primary",
                                variant: "tonal"
                              }, {
                                default: _withCtx$3(() => [
                                  _createTextVNode$3("多盘 " + _toDisplayString$3((detailRow.value.discs || []).length) + " 张", 1)
                                ]),
                                _: 1
                              }))
                            : _createCommentVNode$3("", true),
                          (detailRow.value.video_range)
                            ? (_openBlock$3(), _createBlock$3(_component_v_chip, {
                                key: 1,
                                size: "small",
                                color: rangeColor(detailRow.value.video_range),
                                variant: "tonal"
                              }, {
                                default: _withCtx$3(() => [
                                  _createTextVNode$3(_toDisplayString$3(detailRow.value.video_range), 1)
                                ]),
                                _: 1
                              }, 8, ["color"]))
                            : _createCommentVNode$3("", true),
                          (detailRow.value.best_audio)
                            ? (_openBlock$3(), _createBlock$3(_component_v_chip, {
                                key: 2,
                                size: "small",
                                variant: "tonal"
                              }, {
                                default: _withCtx$3(() => [
                                  _createTextVNode$3(_toDisplayString$3(detailRow.value.best_audio), 1)
                                ]),
                                _: 1
                              }))
                            : _createCommentVNode$3("", true)
                        ]),
                        (detailRow.value.status === 'running')
                          ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_25$1, [
                              _createVNode$3(_component_v_progress_linear, {
                                "model-value": detailRow.value.progress || 0,
                                color: "info",
                                height: "6",
                                rounded: ""
                              }, null, 8, ["model-value"]),
                              _createElementVNode$3("div", _hoisted_26$1, _toDisplayString$3(detailRow.value.stage || '处理中') + " · " + _toDisplayString$3(detailRow.value.progress || 0) + "%", 1)
                            ]))
                          : _createCommentVNode$3("", true),
                        (failReason(detailRow.value))
                          ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_27$1, "失败原因：" + _toDisplayString$3(failReason(detailRow.value)), 1))
                          : _createCommentVNode$3("", true),
                        (__props.choices[detailRow.value.id])
                          ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_28$1, [
                              (__props.choices[detailRow.value.id].discs && Object.keys(__props.choices[detailRow.value.id].discs).length)
                                ? (_openBlock$3(), _createElementBlock$3(_Fragment$2, { key: 0 }, [
                                    _createTextVNode$3(" 已记录预览选择：" + _toDisplayString$3(Object.keys(__props.choices[detailRow.value.id].discs).length) + " 张盘（" + _toDisplayString$3(Object.entries(__props.choices[detailRow.value.id].discs).filter(([, v]) => v && (v.playlist || v.audio_tracks || v.subtitle_tracks)).length) + " 张有手动选择） ", 1)
                                  ], 64))
                                : (_openBlock$3(), _createElementBlock$3(_Fragment$2, { key: 1 }, [
                                    _createTextVNode$3(" 已记录预览选择：" + _toDisplayString$3(__props.choices[detailRow.value.id].playlist || '自动') + " · 音轨 " + _toDisplayString$3((__props.choices[detailRow.value.id].audio_tracks || []).length || '全部') + " · 字幕 " + _toDisplayString$3((__props.choices[detailRow.value.id].subtitle_tracks || []).length), 1)
                                  ], 64))
                            ]))
                          : _createCommentVNode$3("", true)
                      ])
                    ]),
                    _createElementVNode$3("div", _hoisted_29$1, [
                      _createElementVNode$3("div", _hoisted_30$1, [
                        _cache[22] || (_cache[22] = _createElementVNode$3("span", null, "文件名", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.output_name || '-'), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_31$1, [
                        _cache[23] || (_cache[23] = _createElementVNode$3("span", null, "来源", -1)),
                        _createTextVNode$3(_toDisplayString$3(sourceText(detailRow.value)), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_32$1, [
                        _cache[24] || (_cache[24] = _createElementVNode$3("span", null, "原盘体积", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.size_text || '-'), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_33$1, [
                        _cache[25] || (_cache[25] = _createElementVNode$3("span", null, "片长", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.duration_text || '-'), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_34$1, [
                        _cache[26] || (_cache[26] = _createElementVNode$3("span", null, "动态范围", -1)),
                        _createElementVNode$3("div", null, [
                          _createTextVNode$3(_toDisplayString$3(detailRow.value.video_range || '-'), 1),
                          (detailRow.value.video_range_text)
                            ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_35$1, _toDisplayString$3(detailRow.value.video_range_text), 1))
                            : _createCommentVNode$3("", true)
                        ])
                      ]),
                      _createElementVNode$3("div", _hoisted_36$1, [
                        _cache[27] || (_cache[27] = _createElementVNode$3("span", null, "最佳音轨", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.best_audio || '-'), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_37$1, [
                        _cache[28] || (_cache[28] = _createElementVNode$3("span", null, "候选播放列表", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.playlist_count || (detailRow.value.playlists || []).length) + " 条", 1),
                        (detailRow.value.playlist_name)
                          ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_38$1, "，已选 " + _toDisplayString$3(detailRow.value.playlist_name), 1))
                          : _createCommentVNode$3("", true)
                      ]),
                      _createElementVNode$3("div", _hoisted_39$1, [
                        _cache[29] || (_cache[29] = _createElementVNode$3("span", null, "原盘目录", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.disc_dir || '-'), 1)
                      ]),
                      _createElementVNode$3("div", _hoisted_40$1, [
                        _cache[30] || (_cache[30] = _createElementVNode$3("span", null, "输出目录", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.output_dir || '-'), 1)
                      ]),
                      (detailRow.value.image_path)
                        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_41$1, [
                            _cache[31] || (_cache[31] = _createElementVNode$3("span", null, "镜像文件", -1)),
                            (isMultiDisc(detailRow.value))
                              ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_42$1, [
                                  (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(detailRow.value.discs, (disc, discIndex) => {
                                    return (_openBlock$3(), _createElementBlock$3("div", {
                                      key: 'img-' + discIndex
                                    }, _toDisplayString$3(disc.image_path || disc.disc_dir || '-'), 1))
                                  }), 128))
                                ]))
                              : (_openBlock$3(), _createElementBlock$3("div", _hoisted_43$1, _toDisplayString$3(detailRow.value.image_path), 1))
                          ]))
                        : _createCommentVNode$3("", true),
                      (detailRow.value.mount_text)
                        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_44$1, [
                            _cache[32] || (_cache[32] = _createElementVNode$3("span", null, "挂载状态", -1)),
                            _createTextVNode$3(_toDisplayString$3(detailRow.value.mount_text), 1)
                          ]))
                        : _createCommentVNode$3("", true),
                      _createElementVNode$3("div", _hoisted_45$1, [
                        _cache[33] || (_cache[33] = _createElementVNode$3("span", null, "检查时间", -1)),
                        _createTextVNode$3(_toDisplayString$3(detailRow.value.checked_at || '-'), 1)
                      ]),
                      (detailRow.value.finished_at)
                        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_46$1, [
                            _cache[34] || (_cache[34] = _createElementVNode$3("span", null, "结束时间", -1)),
                            _createTextVNode$3(_toDisplayString$3(detailRow.value.finished_at), 1)
                          ]))
                        : _createCommentVNode$3("", true),
                      (detailRow.value.message)
                        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_47$1, [
                            _cache[35] || (_cache[35] = _createElementVNode$3("span", null, "说明", -1)),
                            _createTextVNode$3(_toDisplayString$3(detailRow.value.message), 1)
                          ]))
                        : _createCommentVNode$3("", true)
                    ]),
                    (isMultiDisc(detailRow.value))
                      ? (_openBlock$3(), _createElementBlock$3(_Fragment$2, { key: 0 }, [
                          _createElementVNode$3("div", _hoisted_48$1, "多盘（" + _toDisplayString$3((detailRow.value.discs || []).length) + " 张盘，合并封装为一个 MKV）", 1),
                          _createElementVNode$3("div", _hoisted_49$1, [
                            (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(detailRow.value.discs, (disc, discIndex) => {
                              return (_openBlock$3(), _createElementBlock$3("div", {
                                key: discIndex,
                                class: "disc-card"
                              }, [
                                _createElementVNode$3("div", _hoisted_50$1, [
                                  _createVNode$3(_component_v_icon, {
                                    icon: "mdi-disc",
                                    size: "16",
                                    class: "me-1"
                                  }),
                                  _createElementVNode$3("span", _hoisted_51$1, _toDisplayString$3(discTitle(disc, discIndex)), 1),
                                  (discPartCount(disc))
                                    ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_52$1, _toDisplayString$3(discPartCount(disc)) + " 段正片", 1))
                                    : _createCommentVNode$3("", true),
                                  (discDuration(disc))
                                    ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_53, _toDisplayString$3(discDuration(disc)), 1))
                                    : _createCommentVNode$3("", true),
                                  _createVNode$3(_component_v_spacer),
                                  _createVNode$3(_component_v_chip, {
                                    size: "x-small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx$3(() => [
                                      _createTextVNode$3(_toDisplayString$3(disc.from_image ? 'ISO' : 'BDMV'), 1)
                                    ]),
                                    _: 2
                                  }, 1024)
                                ]),
                                _createElementVNode$3("div", _hoisted_54, _toDisplayString$3(disc.image_path || disc.disc_dir), 1),
                                (discChoiceSummary(disc))
                                  ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_55, "已选：" + _toDisplayString$3(discChoiceSummary(disc)), 1))
                                  : _createCommentVNode$3("", true),
                                (disc.parts && disc.parts.length)
                                  ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_56, [
                                      (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(disc.parts, (part, partIndex) => {
                                        return (_openBlock$3(), _createElementBlock$3("div", {
                                          key: partIndex,
                                          class: "disc-part"
                                        }, [
                                          _createVNode$3(_component_v_icon, {
                                            icon: "mdi-filmstrip",
                                            size: "14",
                                            class: "me-1"
                                          }),
                                          _createElementVNode$3("span", null, _toDisplayString$3(part.playlist_name), 1),
                                          _createElementVNode$3("span", _hoisted_57, _toDisplayString$3(part.duration_text), 1),
                                          (part.chapter_count)
                                            ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_58, _toDisplayString$3(part.chapter_count) + " 个章节", 1))
                                            : _createCommentVNode$3("", true)
                                        ]))
                                      }), 128))
                                    ]))
                                  : _createCommentVNode$3("", true)
                              ]))
                            }), 128))
                          ])
                        ], 64))
                      : _createCommentVNode$3("", true)
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_divider),
                _createVNode$3(_component_v_card_actions, {
                  class: "flex-wrap",
                  style: {"gap":"8px"}
                }, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_btn, {
                      variant: "tonal",
                      "prepend-icon": "mdi-eye-outline",
                      disabled: detailRow.value.status === 'running',
                      onClick: _cache[6] || (_cache[6] = $event => (openPreview(detailRow.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[36] || (_cache[36] = [
                        _createTextVNode$3("原盘预览", -1)
                      ]))]),
                      _: 1
                    }, 8, ["disabled"]),
                    (detailRow.value.status === 'failed')
                      ? (_openBlock$3(), _createBlock$3(_component_v_btn, {
                          key: 0,
                          variant: "tonal",
                          color: "warning",
                          "prepend-icon": "mdi-backup-restore",
                          loading: resetting.value,
                          onClick: _cache[7] || (_cache[7] = $event => (resetFailure(detailRow.value)))
                        }, {
                          default: _withCtx$3(() => [...(_cache[37] || (_cache[37] = [
                            _createTextVNode$3("恢复为未整理", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"]))
                      : _createCommentVNode$3("", true),
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      variant: "text",
                      onClick: closeDetail
                    }, {
                      default: _withCtx$3(() => [...(_cache[38] || (_cache[38] = [
                        _createTextVNode$3("关闭", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      color: "primary",
                      variant: "flat",
                      "prepend-icon": "mdi-play-circle-outline",
                      loading: submitting.value,
                      disabled: detailRow.value.status === 'running',
                      onClick: _cache[8] || (_cache[8] = $event => (startOne(detailRow.value)))
                    }, {
                      default: _withCtx$3(() => [...(_cache[39] || (_cache[39] = [
                        _createTextVNode$3("开始整理", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading", "disabled"])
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
    _createVNode$3(PreviewDialog, {
      modelValue: previewOpen.value,
      "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((previewOpen).value = $event)),
      item: previewItem.value,
      onApply: applyChoice,
      onStart: startFromPreview
    }, null, 8, ["modelValue", "item"]),
    _createVNode$3(_component_v_dialog, {
      "model-value": !!confirmState.value,
      "max-width": "420",
      "onUpdate:modelValue": _cache[13] || (_cache[13] = (v) => !v && resolveConfirm(false))
    }, {
      default: _withCtx$3(() => [
        (confirmState.value)
          ? (_openBlock$3(), _createBlock$3(_component_v_card, { key: 0 }, {
              default: _withCtx$3(() => [
                _createVNode$3(_component_v_card_title, { class: "text-subtitle-1" }, {
                  default: _withCtx$3(() => [
                    _createTextVNode$3(_toDisplayString$3(confirmState.value.title), 1)
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_card_text, null, {
                  default: _withCtx$3(() => [
                    _createTextVNode$3(_toDisplayString$3(confirmState.value.message), 1)
                  ]),
                  _: 1
                }),
                _createVNode$3(_component_v_card_actions, null, {
                  default: _withCtx$3(() => [
                    _createVNode$3(_component_v_spacer),
                    _createVNode$3(_component_v_btn, {
                      variant: "text",
                      onClick: _cache[11] || (_cache[11] = $event => (resolveConfirm(false)))
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$3(_toDisplayString$3(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[12] || (_cache[12] = $event => (resolveConfirm(true)))
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$3(_toDisplayString$3(confirmState.value.confirmText), 1)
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
const PendingPane = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-7da1cec5"]]);

const {toDisplayString:_toDisplayString$2,createElementVNode:_createElementVNode$2,createTextVNode:_createTextVNode$2,resolveComponent:_resolveComponent$2,withCtx:_withCtx$2,createVNode:_createVNode$2,renderList:_renderList$1,Fragment:_Fragment$1,openBlock:_openBlock$2,createElementBlock:_createElementBlock$2,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,normalizeClass:_normalizeClass$1,withKeys:_withKeys} = await importShared('vue');


const _hoisted_1$2 = { class: "pane" };
const _hoisted_2$2 = { class: "pane-head" };
const _hoisted_3$2 = { class: "pane-actions" };
const _hoisted_4$2 = { class: "filter-bar" };
const _hoisted_5$2 = { class: "sort-chips" };
const _hoisted_6$2 = {
  key: 3,
  class: "poster-grid"
};
const _hoisted_7$2 = ["onClick", "onKeyup"];
const _hoisted_8$2 = ["src", "alt"];
const _hoisted_9$2 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_10$2 = { class: "poster-tags" };
const _hoisted_11$2 = { class: "poster-meta" };
const _hoisted_12$2 = ["title"];
const _hoisted_13$2 = { class: "poster-sub" };
const _hoisted_14$1 = { key: 0 };
const _hoisted_15 = { class: "text-subtitle-1" };
const _hoisted_16 = {
  key: 0,
  class: "record-switch"
};
const _hoisted_17 = { class: "record-switch-label" };
const _hoisted_18 = { class: "record-list" };
const _hoisted_19 = ["onClick"];
const _hoisted_20 = { class: "record-item-size" };
const _hoisted_21 = {
  key: 0,
  class: "record-item-range"
};
const _hoisted_22 = { class: "detail-top" };
const _hoisted_23 = { class: "detail-poster" };
const _hoisted_24 = ["src", "alt"];
const _hoisted_25 = {
  key: 1,
  class: "poster-placeholder"
};
const _hoisted_26 = { class: "detail-head-info" };
const _hoisted_27 = { class: "detail-chips" };
const _hoisted_28 = { class: "text-caption text-medium-emphasis mt-2" };
const _hoisted_29 = { class: "text-caption text-medium-emphasis" };
const _hoisted_30 = { class: "detail-grid" };
const _hoisted_31 = { class: "detail-row" };
const _hoisted_32 = { class: "detail-row" };
const _hoisted_33 = { class: "detail-row" };
const _hoisted_34 = { class: "detail-row detail-row--stack" };
const _hoisted_35 = {
  key: 0,
  class: "detail-sub"
};
const _hoisted_36 = { class: "detail-row" };
const _hoisted_37 = { class: "detail-row" };
const _hoisted_38 = { class: "detail-row" };
const _hoisted_39 = { class: "detail-row" };
const _hoisted_40 = { class: "detail-row" };
const _hoisted_41 = { class: "detail-row" };
const _hoisted_42 = { class: "detail-row" };
const _hoisted_43 = {
  key: 0,
  class: "detail-row"
};
const _hoisted_44 = {
  key: 1,
  class: "detail-row"
};
const _hoisted_45 = {
  key: 2,
  class: "detail-row"
};
const _hoisted_46 = {
  key: 3,
  class: "detail-row"
};
const _hoisted_47 = { class: "detail-row" };
const _hoisted_48 = { class: "detail-row" };
const _hoisted_49 = {
  key: 4,
  class: "detail-row"
};
const _hoisted_50 = {
  key: 5,
  class: "detail-row"
};
const _hoisted_51 = { key: 0 };
const _hoisted_52 = { key: 1 };

const {computed: computed$2,ref: ref$2,watch: watch$1} = await importShared('vue');


const _sfc_main$2 = {
  __name: 'DetailPane',
  props: {
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  refreshTick: { type: Number, default: 0 },
},
  emits: ['refresh', 'notify', 'notify-error'],
  setup(__props, { emit: __emit }) {

/**
 * 整理明细：海报墙展示已完成/已跳过的原盘；点海报进入详情，查看封装结果，
 * 并可重检成品信息、试算/执行订阅优先级、重检原盘动态范围、从执行历史恢复记录。
 */
const props = __props;

const emit = __emit;

const keyword = ref$2('');
const sortKey = ref$2('time');
const sortDesc = ref$2({ time: true, source: true, size: true });
const detail = ref$2(null);
const detailId = ref$2('');
const busy = ref$2('');
const lockResult = ref$2(null);
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref$2(null);

const SORT_OPTIONS = [
  { title: '整理时间', value: 'time' },
  { title: '原盘体积', value: 'source' },
  { title: '封装体积', value: 'size' },
  { title: '影片名', value: 'title' },
];

const doneItems = computed$2(() => (props.items || []).filter(row => row.status === 'done' || row.status === 'skipped'));

const rows = computed$2(() => {
  const key = String(keyword.value || '').trim().toLowerCase();
  const list = doneItems.value.filter(row => {
    if (!key) return true
    const text = `${row.display_title || ''} ${row.title || ''} ${row.movie_dir || ''} ${row.output_name || ''} ${row.pack_detail || ''}`.toLowerCase();
    return text.includes(key)
  });
  const field = sortKey.value;
  const desc = Boolean(sortDesc.value[field]);
  return list.sort((a, b) => {
    let diff;
    if (field === 'size') diff = outputSizeValue(a) - outputSizeValue(b);
    else if (field === 'source') diff = sourceSizeValue(a) - sourceSizeValue(b);
    else if (field === 'title') diff = String(a.display_title || '').localeCompare(String(b.display_title || ''), 'zh');
    else diff = detailTime(a).localeCompare(detailTime(b));
    return desc ? -diff : diff
  })
});

const detailRow = computed$2(() => {
  if (!detailId.value) return null
  return doneItems.value.find(row => row.id === detailId.value) || detail.value || null
});

// 同片的多条整理记录：以片名/目录为键，组内按整理时间倒序（最新在前）
const detailGroup = computed$2(() => {
  if (!detailRow.value) return []
  const key = groupKey(detailRow.value);
  return doneItems.value
    .filter(row => groupKey(row) === key)
    .sort((a, b) => detailTime(b).localeCompare(detailTime(a)))
});

/**
 * 计算同片分组键：优先电影目录，其次片名。
 * @param {object} row 任务行
 * @returns {string} 分组键
 */
function groupKey(row) {
  return String((row && (row.movie_dir || row.display_title || row.title)) || '')
}

/**
 * 切换到同片的另一条整理记录。
 * @param {object} row 目标记录
 */
function switchRecord(row) {
  if (!row || !row.id) return
  detailId.value = row.id;
  detail.value = row;
  lockResult.value = null;
}

function openDetail(row) {
  // 点开的是同片较早的一条记录时，默认展示同一部片里最新的一条（记录切换条里可切回）
  const key = groupKey(row);
  const group = doneItems.value
    .filter(r => groupKey(r) === key)
    .sort((a, b) => detailTime(b).localeCompare(detailTime(a)));
  const latest = group.length ? group[0] : row;
  detail.value = latest;
  detailId.value = latest ? latest.id : '';
  lockResult.value = null;
}

function closeDetail() {
  detailId.value = '';
  detail.value = null;
  lockResult.value = null;
}

function toggleSort(key) {
  if (sortKey.value === key) {
    sortDesc.value[key] = !sortDesc.value[key];
    return
  }
  sortKey.value = key;
}

function outputSizeValue(row) {
  const size = Number((row && row.output_size) || 0);
  return Number.isFinite(size) && size > 0 ? size : 0
}

function sourceSizeValue(row) {
  const size = Number((row && row.size) || 0);
  return Number.isFinite(size) && size > 0 ? size : 0
}

function detailTime(row) {
  return String((row && (row.finished_at || row.checked_at)) || '')
}

function outputSizeText(row) {
  const size = outputSizeValue(row);
  if (!size) return '-'
  const gb = size / 1024 ** 3;
  if (gb >= 1) return `${gb.toFixed(1)}GB`
  return `${Math.max(1, Math.round(size / 1024 ** 2))}MB`
}

function statusColor(status) {
  if (status === 'done') return 'success'
  if (status === 'skipped') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

/**
 * 把动态范围拆成单独的标签（如 "DV + HDR10" → ["DV", "HDR10"]）。
 * @param {string} range 动态范围文本
 * @returns {string[]} 各标签文本
 */
function rangeList(range) {
  return String(range || '')
    .split('+')
    .map(part => part.trim())
    .filter(Boolean)
}

function rangeColor(range) {
  const value = String(range || '').toUpperCase();
  if (value.includes('DV')) return 'deep-purple'
  if (value.includes('HDR') || value.includes('HLG')) return 'amber'
  return 'grey'
}

function discType(row) {
  if (row && row.disc_format === 'dvd') return 'DVD'
  if (row && (row.from_image || row.image_path)) return 'ISO'
  return 'BDMV'
}

function discTypeColor(row) {
  const kind = discType(row);
  if (kind === 'ISO') return 'info'
  if (kind === 'DVD') return 'warning'
  return 'secondary'
}

function sourceText(row) {
  const kind = row.source === 'download' ? '下载' : '媒体库';
  const text = row.source_name ? `${kind}：${row.source_name}` : kind;
  return row.from_image ? `${text} · 镜像` : text
}

/**
 * 重检全部已完成任务的成品信息（体积、动态范围、最佳音轨）。
 */
async function doRecheckOutput() {
  busy.value = 'recheck-output';
  try {
    const data = await recheckOutput();
    if (data && data.success === false) {
      emit('notify-error', '重检成品失败：' + ((data && data.message) || '未知原因'));
      return
    }
    emit('notify', `成品信息重检完成：${(data && data.checked) || 0} 部`);
    emit('refresh');
  } catch (err) {
    emit('notify-error', '重检成品失败：' + (err && err.message ? err.message : err));
  } finally {
    busy.value = '';
  }
}

/**
 * 从执行历史恢复已完成任务记录。
 */
async function doRestoreDone() {
  busy.value = 'restore';
  try {
    const data = await restoreDone();
    if (data && data.success === false) {
      emit('notify-error', '恢复记录失败：' + ((data && data.message) || '未知原因'));
      return
    }
    emit('notify', (data && data.message) || '已从执行历史恢复记录');
    emit('refresh');
  } catch (err) {
    emit('notify-error', '恢复记录失败：' + (err && err.message ? err.message : err));
  } finally {
    busy.value = '';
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

/**
 * 单部影片试算订阅优先级（只读）。
 * @param {object} row 任务
 */
async function doLockCheck(row) {
  if (!row) return
  busy.value = 'lock-check';
  lockResult.value = null;
  try {
    const data = await lockCheck({ id: row.id });
    if (data && data.success === false) {
      emit('notify-error', '试算失败：' + ((data && data.message) || '未知原因'));
      return
    }
    lockResult.value = data;
  } catch (err) {
    emit('notify-error', '试算失败：' + (err && err.message ? err.message : err));
  } finally {
    busy.value = '';
  }
}

/**
 * 单部影片执行订阅优先级锁定（写库，需确认）。
 * @param {object} row 任务
 */
async function doLockApply(row) {
  if (!row) return
  const label = row.display_title || row.title || '';
  if (!(await askConfirm(`确认对《${label}》写入订阅优先级？该操作会修改该影片订阅的优先级。`, { title: '写入订阅优先级', confirmText: '确认写入', destructive: true }))) return
  busy.value = 'lock-apply';
  try {
    const data = await lockApply({ id: row.id });
    if (data && data.success === false) {
      emit('notify-error', '写入失败：' + ((data && data.message) || '未知原因'));
      return
    }
    lockResult.value = data;
    emit('notify', (data && data.message) || '订阅优先级处理完成');
    emit('refresh');
  } catch (err) {
    emit('notify-error', '写入失败：' + (err && err.message ? err.message : err));
  } finally {
    busy.value = '';
  }
}

watch$1(() => props.refreshTick, () => {
  if (detailId.value) {
    const fresh = doneItems.value.find(row => row.id === detailId.value);
    if (fresh) detail.value = fresh;
  }
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$2("v-btn");
  const _component_v_text_field = _resolveComponent$2("v-text-field");
  const _component_v_icon = _resolveComponent$2("v-icon");
  const _component_v_chip = _resolveComponent$2("v-chip");
  const _component_v_alert = _resolveComponent$2("v-alert");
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
        _createElementVNode$2("h2", null, "整理明细（" + _toDisplayString$2(doneItems.value.length) + "）", 1),
        _cache[8] || (_cache[8] = _createElementVNode$2("p", null, "点海报查看封装结果与刮削/清理情况，可尝试订阅优先级、重检成品信息", -1))
      ]),
      _createElementVNode$2("div", _hoisted_3$2, [
        _createVNode$2(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: __props.loading,
          onClick: _cache[0] || (_cache[0] = $event => (emit('refresh')))
        }, {
          default: _withCtx$2(() => [...(_cache[9] || (_cache[9] = [
            _createTextVNode$2("刷新", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$2(_component_v_btn, {
          variant: "tonal",
          size: "small",
          "prepend-icon": "mdi-text-box-search-outline",
          loading: busy.value === 'recheck-output',
          onClick: doRecheckOutput
        }, {
          default: _withCtx$2(() => [...(_cache[10] || (_cache[10] = [
            _createTextVNode$2("重检成品", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$2(_component_v_btn, {
          variant: "tonal",
          size: "small",
          "prepend-icon": "mdi-backup-restore",
          loading: busy.value === 'restore',
          onClick: doRestoreDone
        }, {
          default: _withCtx$2(() => [...(_cache[11] || (_cache[11] = [
            _createTextVNode$2("从历史恢复", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
      ])
    ]),
    _createElementVNode$2("div", _hoisted_4$2, [
      _createVNode$2(_component_v_text_field, {
        modelValue: keyword.value,
        "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((keyword).value = $event)),
        density: "compact",
        variant: "outlined",
        "hide-details": "",
        placeholder: "搜索片名 / 目录 / 封装明细",
        clearable: "",
        class: "filter-search"
      }, null, 8, ["modelValue"]),
      _createElementVNode$2("div", _hoisted_5$2, [
        (_openBlock$2(), _createElementBlock$2(_Fragment$1, null, _renderList$1(SORT_OPTIONS, (option) => {
          return _createVNode$2(_component_v_chip, {
            key: option.value,
            size: "small",
            variant: sortKey.value === option.value ? 'flat' : 'tonal',
            color: sortKey.value === option.value ? 'primary' : undefined,
            onClick: $event => (toggleSort(option.value))
          }, {
            default: _withCtx$2(() => [
              _createTextVNode$2(_toDisplayString$2(option.title) + " ", 1),
              (sortKey.value === option.value)
                ? (_openBlock$2(), _createBlock$2(_component_v_icon, {
                    key: 0,
                    end: "",
                    size: "14"
                  }, {
                    default: _withCtx$2(() => [
                      _createTextVNode$2(_toDisplayString$2(sortDesc.value[option.value] ? 'mdi-arrow-down' : 'mdi-arrow-up'), 1)
                    ]),
                    _: 2
                  }, 1024))
                : _createCommentVNode$2("", true)
            ]),
            _: 2
          }, 1032, ["variant", "color", "onClick"])
        }), 64))
      ])
    ]),
    (__props.loading && !doneItems.value.length)
      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
          key: 0,
          type: "info",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$2(() => [...(_cache[12] || (_cache[12] = [
            _createTextVNode$2("加载中…", -1)
          ]))]),
          _: 1
        }))
      : (!doneItems.value.length)
        ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
            key: 1,
            type: "info",
            variant: "tonal",
            density: "compact"
          }, {
            default: _withCtx$2(() => [...(_cache[13] || (_cache[13] = [
              _createTextVNode$2(" 暂无已完成整理的影片。完成整理后会在此显示封装结果。 ", -1)
            ]))]),
            _: 1
          }))
        : (!rows.value.length)
          ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
              key: 2,
              type: "info",
              variant: "tonal",
              density: "compact"
            }, {
              default: _withCtx$2(() => [...(_cache[14] || (_cache[14] = [
                _createTextVNode$2("没有符合条件的影片。", -1)
              ]))]),
              _: 1
            }))
          : (_openBlock$2(), _createElementBlock$2("div", _hoisted_6$2, [
              (_openBlock$2(true), _createElementBlock$2(_Fragment$1, null, _renderList$1(rows.value, (row) => {
                return (_openBlock$2(), _createElementBlock$2("article", {
                  key: row.id,
                  class: "poster-card"
                }, [
                  _createElementVNode$2("div", {
                    class: "poster-frame",
                    role: "button",
                    tabindex: "0",
                    onClick: $event => (openDetail(row)),
                    onKeyup: _withKeys($event => (openDetail(row)), ["enter"])
                  }, [
                    (row.poster_url)
                      ? (_openBlock$2(), _createElementBlock$2("img", {
                          key: 0,
                          src: row.poster_url,
                          alt: row.display_title,
                          loading: "lazy"
                        }, null, 8, _hoisted_8$2))
                      : (_openBlock$2(), _createElementBlock$2("div", _hoisted_9$2, [
                          _createVNode$2(_component_v_icon, {
                            icon: "mdi-movie-open",
                            size: "34"
                          }),
                          _createElementVNode$2("span", null, _toDisplayString$2(row.display_title), 1)
                        ])),
                    _createElementVNode$2("div", _hoisted_10$2, [
                      _createElementVNode$2("span", {
                        class: _normalizeClass$1(["poster-badge", `badge-${row.status}`])
                      }, _toDisplayString$2(row.status === 'skipped' ? '已跳过' : '已完成'), 3),
                      (_openBlock$2(true), _createElementBlock$2(_Fragment$1, null, _renderList$1(rangeList(row.output_range), (part) => {
                        return (_openBlock$2(), _createElementBlock$2("span", {
                          key: part,
                          class: _normalizeClass$1(["poster-range", `range-${part}`])
                        }, _toDisplayString$2(part), 3))
                      }), 128))
                    ])
                  ], 40, _hoisted_7$2),
                  _createElementVNode$2("div", _hoisted_11$2, [
                    _createElementVNode$2("div", {
                      class: "poster-title",
                      title: row.display_title
                    }, _toDisplayString$2(row.display_title), 9, _hoisted_12$2),
                    _createElementVNode$2("div", _hoisted_13$2, [
                      _createTextVNode$2(_toDisplayString$2(outputSizeText(row)), 1),
                      (row.output_range_text)
                        ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_14$1, " · " + _toDisplayString$2(row.output_range_text), 1))
                        : _createCommentVNode$2("", true)
                    ])
                  ])
                ]))
              }), 128))
            ])),
    _createVNode$2(_component_v_dialog, {
      "model-value": !!detailRow.value,
      "max-width": "820",
      scrollable: "",
      "onUpdate:modelValue": _cache[4] || (_cache[4] = (v) => !v && closeDetail())
    }, {
      default: _withCtx$2(() => [
        (detailRow.value)
          ? (_openBlock$2(), _createBlock$2(_component_v_card, { key: 0 }, {
              default: _withCtx$2(() => [
                _createVNode$2(_component_v_card_title, { class: "d-flex align-center" }, {
                  default: _withCtx$2(() => [
                    _createVNode$2(_component_v_icon, {
                      icon: "mdi-movie-open-check",
                      class: "me-2",
                      color: detailRow.value.status === 'skipped' ? 'warning' : 'success'
                    }, null, 8, ["color"]),
                    _createElementVNode$2("span", _hoisted_15, _toDisplayString$2(detailRow.value.display_title), 1),
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      icon: "mdi-close",
                      variant: "text",
                      size: "small",
                      onClick: closeDetail
                    })
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_text, null, {
                  default: _withCtx$2(() => [
                    (detailGroup.value.length > 1)
                      ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_16, [
                          _createElementVNode$2("span", _hoisted_17, "本片共 " + _toDisplayString$2(detailGroup.value.length) + " 条整理记录（新在前）", 1),
                          _createElementVNode$2("div", _hoisted_18, [
                            (_openBlock$2(true), _createElementBlock$2(_Fragment$1, null, _renderList$1(detailGroup.value, (rec) => {
                              return (_openBlock$2(), _createElementBlock$2("button", {
                                key: rec.id,
                                type: "button",
                                class: _normalizeClass$1(["record-item", { 'record-item--active': rec.id === detailRow.value.id }]),
                                onClick: $event => (switchRecord(rec))
                              }, [
                                _createElementVNode$2("span", null, _toDisplayString$2(detailTime(rec) || '-'), 1),
                                _createElementVNode$2("span", _hoisted_20, _toDisplayString$2(outputSizeText(rec)), 1),
                                (rec.output_range)
                                  ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_21, _toDisplayString$2(rec.output_range), 1))
                                  : _createCommentVNode$2("", true)
                              ], 10, _hoisted_19))
                            }), 128))
                          ])
                        ]))
                      : _createCommentVNode$2("", true),
                    _createElementVNode$2("div", _hoisted_22, [
                      _createElementVNode$2("div", _hoisted_23, [
                        (detailRow.value.poster_url)
                          ? (_openBlock$2(), _createElementBlock$2("img", {
                              key: 0,
                              src: detailRow.value.poster_url,
                              alt: detailRow.value.display_title
                            }, null, 8, _hoisted_24))
                          : (_openBlock$2(), _createElementBlock$2("div", _hoisted_25, [
                              _createVNode$2(_component_v_icon, {
                                icon: "mdi-movie-open",
                                size: "34"
                              }),
                              _createElementVNode$2("span", null, _toDisplayString$2(detailRow.value.display_title), 1)
                            ]))
                      ]),
                      _createElementVNode$2("div", _hoisted_26, [
                        _createElementVNode$2("div", _hoisted_27, [
                          _createVNode$2(_component_v_chip, {
                            size: "small",
                            color: statusColor(detailRow.value.status),
                            variant: "flat"
                          }, {
                            default: _withCtx$2(() => [
                              _createTextVNode$2(_toDisplayString$2(detailRow.value.status_text), 1)
                            ]),
                            _: 1
                          }, 8, ["color"]),
                          _createVNode$2(_component_v_chip, {
                            size: "small",
                            color: discTypeColor(detailRow.value),
                            variant: "flat"
                          }, {
                            default: _withCtx$2(() => [
                              _createTextVNode$2(_toDisplayString$2(discType(detailRow.value)), 1)
                            ]),
                            _: 1
                          }, 8, ["color"]),
                          (detailRow.value.output_range)
                            ? (_openBlock$2(), _createBlock$2(_component_v_chip, {
                                key: 0,
                                size: "small",
                                color: rangeColor(detailRow.value.output_range),
                                variant: "tonal"
                              }, {
                                default: _withCtx$2(() => [
                                  _createTextVNode$2(_toDisplayString$2(detailRow.value.output_range), 1)
                                ]),
                                _: 1
                              }, 8, ["color"]))
                            : _createCommentVNode$2("", true),
                          (detailRow.value.output_audio)
                            ? (_openBlock$2(), _createBlock$2(_component_v_chip, {
                                key: 1,
                                size: "small",
                                variant: "tonal"
                              }, {
                                default: _withCtx$2(() => [
                                  _createTextVNode$2(_toDisplayString$2(detailRow.value.output_audio), 1)
                                ]),
                                _: 1
                              }))
                            : _createCommentVNode$2("", true)
                        ]),
                        _createElementVNode$2("div", _hoisted_28, "成品：" + _toDisplayString$2(detailRow.value.output_name || '-'), 1),
                        _createElementVNode$2("div", _hoisted_29, _toDisplayString$2(outputSizeText(detailRow.value)) + " · " + _toDisplayString$2(detailRow.value.duration_text || '-') + " · 原盘 " + _toDisplayString$2(detailRow.value.size_text || '-'), 1)
                      ])
                    ]),
                    _createElementVNode$2("div", _hoisted_30, [
                      _createElementVNode$2("div", _hoisted_31, [
                        _cache[15] || (_cache[15] = _createElementVNode$2("span", null, "成品文件", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.output_name || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_32, [
                        _cache[16] || (_cache[16] = _createElementVNode$2("span", null, "成品体积", -1)),
                        _createTextVNode$2(_toDisplayString$2(outputSizeText(detailRow.value)), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_33, [
                        _cache[17] || (_cache[17] = _createElementVNode$2("span", null, "原盘体积", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.size_text || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_34, [
                        _cache[18] || (_cache[18] = _createElementVNode$2("span", null, "封装后动态范围", -1)),
                        _createElementVNode$2("div", null, [
                          _createTextVNode$2(_toDisplayString$2(detailRow.value.output_range || '-'), 1),
                          (detailRow.value.output_range_text)
                            ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_35, _toDisplayString$2(detailRow.value.output_range_text), 1))
                            : _createCommentVNode$2("", true)
                        ])
                      ]),
                      _createElementVNode$2("div", _hoisted_36, [
                        _cache[19] || (_cache[19] = _createElementVNode$2("span", null, "封装后最佳音轨", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.output_audio || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_37, [
                        _cache[20] || (_cache[20] = _createElementVNode$2("span", null, "主播放列表", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.playlist_name || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_38, [
                        _cache[21] || (_cache[21] = _createElementVNode$2("span", null, "片长", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.duration_text || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_39, [
                        _cache[22] || (_cache[22] = _createElementVNode$2("span", null, "来源", -1)),
                        _createTextVNode$2(_toDisplayString$2(sourceText(detailRow.value)), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_40, [
                        _cache[23] || (_cache[23] = _createElementVNode$2("span", null, "整理时间", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.finished_at || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_41, [
                        _cache[24] || (_cache[24] = _createElementVNode$2("span", null, "检查时间", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.checked_at || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_42, [
                        _cache[25] || (_cache[25] = _createElementVNode$2("span", null, "整理结果", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.message || '-'), 1)
                      ]),
                      (detailRow.value.scrape_text)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_43, [
                            _cache[26] || (_cache[26] = _createElementVNode$2("span", null, "刮削", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.scrape_text), 1)
                          ]))
                        : _createCommentVNode$2("", true),
                      (detailRow.value.cleaned_text)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_44, [
                            _cache[27] || (_cache[27] = _createElementVNode$2("span", null, "清理", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.cleaned_text), 1)
                          ]))
                        : _createCommentVNode$2("", true),
                      (detailRow.value.lock_text)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_45, [
                            _cache[28] || (_cache[28] = _createElementVNode$2("span", null, "订阅优先级", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.lock_text), 1)
                          ]))
                        : _createCommentVNode$2("", true),
                      (detailRow.value.pack_detail)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_46, [
                            _cache[29] || (_cache[29] = _createElementVNode$2("span", null, "封装明细", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.pack_detail), 1)
                          ]))
                        : _createCommentVNode$2("", true),
                      _createElementVNode$2("div", _hoisted_47, [
                        _cache[30] || (_cache[30] = _createElementVNode$2("span", null, "电影目录", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.movie_dir || '-'), 1)
                      ]),
                      _createElementVNode$2("div", _hoisted_48, [
                        _cache[31] || (_cache[31] = _createElementVNode$2("span", null, "输出目录", -1)),
                        _createTextVNode$2(_toDisplayString$2(detailRow.value.output_dir || '-'), 1)
                      ]),
                      (detailRow.value.image_path)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_49, [
                            _cache[32] || (_cache[32] = _createElementVNode$2("span", null, "镜像文件", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.image_path), 1)
                          ]))
                        : _createCommentVNode$2("", true),
                      (detailRow.value.mount_text)
                        ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_50, [
                            _cache[33] || (_cache[33] = _createElementVNode$2("span", null, "挂载状态", -1)),
                            _createTextVNode$2(_toDisplayString$2(detailRow.value.mount_text), 1)
                          ]))
                        : _createCommentVNode$2("", true)
                    ]),
                    (lockResult.value)
                      ? (_openBlock$2(), _createBlock$2(_component_v_alert, {
                          key: 1,
                          type: "info",
                          variant: "tonal",
                          density: "compact",
                          class: "mt-3"
                        }, {
                          default: _withCtx$2(() => [
                            _createElementVNode$2("div", null, "订阅：" + _toDisplayString$2(lockResult.value.subscribe_name || '-'), 1),
                            _createElementVNode$2("div", null, "原始优先级 → 目标：" + _toDisplayString$2(lockResult.value.old_priority ?? '-') + " → " + _toDisplayString$2(lockResult.value.new_priority ?? '-'), 1),
                            (lockResult.value.target_rule)
                              ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_51, "目标规则：" + _toDisplayString$2(lockResult.value.target_rule), 1))
                              : _createCommentVNode$2("", true),
                            (lockResult.value.message)
                              ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_52, _toDisplayString$2(lockResult.value.message), 1))
                              : _createCommentVNode$2("", true)
                          ]),
                          _: 1
                        }))
                      : _createCommentVNode$2("", true)
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_divider),
                _createVNode$2(_component_v_card_actions, {
                  class: "flex-wrap",
                  style: {"gap":"8px"}
                }, {
                  default: _withCtx$2(() => [
                    _createVNode$2(_component_v_btn, {
                      variant: "tonal",
                      "prepend-icon": "mdi-calculator",
                      loading: busy.value === 'lock-check',
                      onClick: _cache[2] || (_cache[2] = $event => (doLockCheck(detailRow.value)))
                    }, {
                      default: _withCtx$2(() => [...(_cache[34] || (_cache[34] = [
                        _createTextVNode$2("试算订阅优先级", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"]),
                    _createVNode$2(_component_v_btn, {
                      variant: "tonal",
                      color: "warning",
                      "prepend-icon": "mdi-lock-plus",
                      loading: busy.value === 'lock-apply',
                      onClick: _cache[3] || (_cache[3] = $event => (doLockApply(detailRow.value)))
                    }, {
                      default: _withCtx$2(() => [...(_cache[35] || (_cache[35] = [
                        _createTextVNode$2("执行订阅优先级", -1)
                      ]))]),
                      _: 1
                    }, 8, ["loading"]),
                    _createVNode$2(_component_v_spacer),
                    _createVNode$2(_component_v_btn, {
                      variant: "text",
                      onClick: closeDetail
                    }, {
                      default: _withCtx$2(() => [...(_cache[36] || (_cache[36] = [
                        _createTextVNode$2("关闭", -1)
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
                    _createTextVNode$2(_toDisplayString$2(confirmState.value.title), 1)
                  ]),
                  _: 1
                }),
                _createVNode$2(_component_v_card_text, null, {
                  default: _withCtx$2(() => [
                    _createTextVNode$2(_toDisplayString$2(confirmState.value.message), 1)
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
                        _createTextVNode$2(_toDisplayString$2(confirmState.value.cancelText), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode$2(_component_v_btn, {
                      color: confirmState.value.destructive ? 'error' : 'primary',
                      variant: "flat",
                      onClick: _cache[6] || (_cache[6] = $event => (resolveConfirm(true)))
                    }, {
                      default: _withCtx$2(() => [
                        _createTextVNode$2(_toDisplayString$2(confirmState.value.confirmText), 1)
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
const DetailPane = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-36ca97af"]]);

const {createElementVNode:_createElementVNode$1,createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$1,toDisplayString:_toDisplayString$1,openBlock:_openBlock$1,createBlock:_createBlock$1,createCommentVNode:_createCommentVNode$1,createElementBlock:_createElementBlock$1} = await importShared('vue');


const _hoisted_1$1 = { class: "pane" };
const _hoisted_2$1 = { class: "pane-head" };
const _hoisted_3$1 = { class: "pane-actions" };
const _hoisted_4$1 = {
  key: 1,
  class: "loading"
};
const _hoisted_5$1 = { class: "cron-wrap" };
const _hoisted_6$1 = { class: "text-caption mb-2" };
const _hoisted_7$1 = { class: "mt-1 text-medium-emphasis" };
const _hoisted_8$1 = {
  key: 0,
  class: "text-medium-emphasis mkv-path"
};
const _hoisted_9$1 = {
  class: "d-flex flex-wrap align-center mb-2",
  style: {"gap":"8px"}
};
const _hoisted_10$1 = { class: "text-caption text-medium-emphasis" };
const _hoisted_11$1 = { class: "font-weight-medium mb-1" };
const _hoisted_12$1 = { class: "cap-snippet" };
const _hoisted_13$1 = {
  class: "mt-3 d-flex flex-wrap",
  style: {"gap":"8px"}
};

const {computed: computed$1,onMounted: onMounted$1,ref: ref$1,watch} = await importShared('vue');


const _sfc_main$1 = {
  __name: 'SettingsPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
},
  emits: ['notify', 'notify-error'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const tab = ref$1('basic');
const loading = ref$1(true);
const saving = ref$1(false);

const libraries = ref$1([]);
const downloadDirs = ref$1([]);
const loadError = ref$1('');
const cronOpen = ref$1(false);

// 挂载能力检测（ISO 扫描需要 CAP_SYS_ADMIN 与 /dev/loop*）
const mountCapability = ref$1(null);
const capabilityLoading = ref$1(false);

async function refreshCapability() {
  capabilityLoading.value = true;
  try {
    const data = await loadMountCapability();
    if (data && data.success !== false) mountCapability.value = data;
    else mountCapability.value = null;
  } catch (err) {
    mountCapability.value = null;
  } finally {
    capabilityLoading.value = false;
  }
}

// MKVToolNix 状态与安装
const mkvtoolnix = ref$1({ available: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '' });
const mkvtoolnixLoading = ref$1(false);
const mkvtoolnixMessage = ref$1('');

async function refreshMkvToolnix() {
  try {
    const data = await loadMkvToolnix();
    if (data && data.success !== false) mkvtoolnix.value = data;
  } catch (err) {
    // 状态读取失败不影响其它设置项
  }
}

async function doInstallMkvToolnix(mode) {
  mkvtoolnixLoading.value = true;
  mkvtoolnixMessage.value = mode === 'offline' ? '正在解包离线包…' : '正在下载安装（走 MoviePilot 代理），请稍候…';
  try {
    const data = await installMkvToolnix(mode);
    if (data && data.status) mkvtoolnix.value = data.status;
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '完成';
    if (data && data.success) await refreshMkvToolnix();
  } catch (err) {
    mkvtoolnixMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    mkvtoolnixLoading.value = false;
  }
}

// 表单默认值
const defaults = {
  enabled: false,
  onlyonce: false,
  notify: true,
  process_mode: 'auto',
  show_sidebar_nav: true,
  clean_library: true,
  clean_download: false,
  scan_iso: false,
  clean_library_iso: true,
  clean_iso: true,
  lock_subscribe_priority: false,
  cron: '0 3 * * *',
  libraries: [],
  download_paths: [],
  ffmpeg_path: 'ffmpeg',
  timeout_hours: 6,
  track_index: 0,
  audio_mode: 'all',
  keep_disc_subtitles: true,
  enable_mkvtoolnix: false,
  mkvtoolnix_dir: '/config/tools/mkvtoolnix',
};

// 深拷贝配置，避免直接修改宿主传入对象
function cloneConfig(source) {
  if (!source || typeof source !== 'object') return {}
  return JSON.parse(JSON.stringify(source))
}

const form = ref$1(cloneConfig(defaults));

// 打开 ISO 扫描时自动检测挂载能力；关闭时清空提示（必须定义在 form 之后）
watch(() => form.value.scan_iso, (enabled) => {
  if (enabled) refreshCapability();
  else mountCapability.value = null;
});

const cronLocale = {
  '*': { day: { value: { text: '{{value.alt}}号' }, range: { text: '{{start.alt}}号-{{end.alt}}号' } },
        dayOfWeek: { empty: { text: '一周的每一天' } }, hour: { empty: { text: '每小时' } },
        minute: { empty: { text: '每分钟' } } },
  week: { text: '周' },
  'q-minute': { text: '分钟' },
  'q-hour': { text: '小时' },
};

const priorityModeItems = [
  { title: '不进行任何操作（保持订阅原有优先级）', value: 'off' },
  { title: '赋分 +1 档（仍可继续参与洗版）', value: 'bump' },
  { title: '直接赋分 100（停止洗版，视为最佳版本）', value: 'lock' },
];

const modeItems = [
  { title: '手动整理（进入待整理的影视由我在待整理页面确认整理）', value: 'manual' },
  { title: '自动整理（进入待整理的影视自动开始整理，失败继续下一部）', value: 'auto' },
];

// 自动整理的音轨保留策略
const audioModeOptions = [
  { title: '全部音轨（推荐）', value: 'all' },
  { title: '只留第一条音轨', value: 'first' },
  { title: '保留主音轨（优先无损）', value: 'main' },
];

// 字幕轨保留策略：0 表示全部保留；其余为第几条字幕轨，顺序与常见原盘一致
const subtitleTrackOptions = [
  { title: '全部字幕（推荐）', value: 0 },
  { title: '第 1 条（常见正片中文字幕）', value: 1 },
  { title: '第 2 条', value: 2 },
  { title: '第 3 条', value: 3 },
  { title: '第 4 条', value: 4 },
];

const libraryValues = computed$1(() => (form.value.libraries || []).map(item => item.name));
const downloadValues = computed$1(() => (form.value.download_paths || []).map(item => item.name));

// 读取宿主「设定-目录」中的媒体库目录与下载目录
async function fetchOptions() {
  try {
    const data = await loadOptions();
    libraries.value = (data && data.libraries) || [];
    downloadDirs.value = (data && data.download_dirs) || [];
    if (!libraries.value.length && !downloadDirs.value.length) {
      loadError.value = '未读取到本地媒体库目录，请先在“设定-目录”中添加并保存本地目录';
    }
  } catch (err) {
    loadError.value = '读取目录失败：' + (err && err.message ? err.message : err);
  }
}


// 把选中的目录名转换为 {name, path}，路径以宿主当前配置为准
function toRows(names, options) {
  return (names || []).map(name => {
    const hit = (options || []).find(item => item.value === name);
    return { name, path: hit ? hit.path : '' }
  })
}

// 由下拉选择生成扫描目录
function onLibraryChange(values) {
  form.value.libraries = toRows(values, libraries.value);
}

// 由下拉选择生成下载目录
function onDownloadChange(values) {
  form.value.download_paths = toRows(values, downloadDirs.value);
}

// 接收可视化 cron 选择结果，统一保存为“分 时 日 月 周”
function onCronChange(value) {
  const next = String(value || '').trim();
  if (next) form.value.cron = next;
}

/**
 * 读取已保存配置并重建表单。
 */
async function loadConfigFromServer() {
  loading.value = true;
  try {
    const data = await loadConfig();
    const model = (data && (data.model || data)) || {};
    resetForm(model);
  } catch (err) {
    emit('notify-error', '读取配置失败：' + (err && err.message ? err.message : err));
  } finally {
    loading.value = false;
  }
}

/**
 * 保存整份设置。
 */
async function saveAll() {
  if (saving.value) return
  saving.value = true;
  try {
    const data = await saveConfig(cloneConfig(form.value));
    if (data && data.success === false) {
      emit('notify-error', (data && data.message) || '保存设置失败');
      return
    }
    if (data && data.model) resetForm(data.model);
    emit('notify', (data && data.message) || '设置已保存');
  } catch (err) {
    emit('notify-error', '保存设置失败：' + (err && err.message ? err.message : err));
  } finally {
    saving.value = false;
  }
}

/**
 * 仅应用扫描目录（同样保存整份配置，因为宿主配置接口按整份提交）。
 */
async function applyScanDirs() {
  await saveAll();
}

/**
 * 用宿主已保存配置重建表单。
 * @param {object} source 配置
 */
function resetForm(source) {
  form.value = Object.assign(cloneConfig(defaults), cloneConfig(source));
  if (!Array.isArray(form.value.libraries)) form.value.libraries = [];
  if (!Array.isArray(form.value.download_paths)) form.value.download_paths = [];
}

onMounted$1(() => {
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api);
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  refreshMkvToolnix();
  loadConfigFromServer();
  fetchOptions();
});


return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent$1("v-btn");
  const _component_v_alert = _resolveComponent$1("v-alert");
  const _component_v_tab = _resolveComponent$1("v-tab");
  const _component_v_tabs = _resolveComponent$1("v-tabs");
  const _component_v_divider = _resolveComponent$1("v-divider");
  const _component_VCardTitle = _resolveComponent$1("VCardTitle");
  const _component_VSwitch = _resolveComponent$1("VSwitch");
  const _component_VCol = _resolveComponent$1("VCol");
  const _component_VTextField = _resolveComponent$1("VTextField");
  const _component_VCronVuetify = _resolveComponent$1("VCronVuetify");
  const _component_VCardText = _resolveComponent$1("VCardText");
  const _component_VCard = _resolveComponent$1("VCard");
  const _component_VExpandTransition = _resolveComponent$1("VExpandTransition");
  const _component_VRow = _resolveComponent$1("VRow");
  const _component_VSelect = _resolveComponent$1("VSelect");
  const _component_VCardSubtitle = _resolveComponent$1("VCardSubtitle");
  const _component_VChip = _resolveComponent$1("VChip");
  const _component_VAlert = _resolveComponent$1("VAlert");
  const _component_VBtn = _resolveComponent$1("VBtn");
  const _component_VExpansionPanelTitle = _resolveComponent$1("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent$1("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent$1("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent$1("VExpansionPanels");
  const _component_VWindowItem = _resolveComponent$1("VWindowItem");
  const _component_VWindow = _resolveComponent$1("VWindow");

  return (_openBlock$1(), _createElementBlock$1("section", _hoisted_1$1, [
    _createElementVNode$1("div", _hoisted_2$1, [
      _cache[30] || (_cache[30] = _createElementVNode$1("div", null, [
        _createElementVNode$1("h2", null, "设置"),
        _createElementVNode$1("p", null, "基本开关、媒体目录与媒体扫描；所有字段与「我的插件-设置」共用同一份配置")
      ], -1)),
      _createElementVNode$1("div", _hoisted_3$1, [
        _createVNode$1(_component_v_btn, {
          variant: "text",
          "prepend-icon": "mdi-refresh",
          loading: loading.value,
          onClick: loadConfigFromServer
        }, {
          default: _withCtx$1(() => [...(_cache[28] || (_cache[28] = [
            _createTextVNode$1("重新读取", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode$1(_component_v_btn, {
          color: "success",
          variant: "flat",
          "prepend-icon": "mdi-content-save",
          loading: saving.value,
          onClick: saveAll
        }, {
          default: _withCtx$1(() => [...(_cache[29] || (_cache[29] = [
            _createTextVNode$1("保存", -1)
          ]))]),
          _: 1
        }, 8, ["loading"])
      ])
    ]),
    (loadError.value)
      ? (_openBlock$1(), _createBlock$1(_component_v_alert, {
          key: 0,
          type: "warning",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx$1(() => [
            _createTextVNode$1(_toDisplayString$1(loadError.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode$1("", true),
    _createVNode$1(_component_v_tabs, {
      modelValue: tab.value,
      "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
      density: "compact",
      "show-arrows": ""
    }, {
      default: _withCtx$1(() => [
        _createVNode$1(_component_v_tab, { value: "basic" }, {
          default: _withCtx$1(() => [...(_cache[31] || (_cache[31] = [
            _createTextVNode$1("基本", -1)
          ]))]),
          _: 1
        }),
        _createVNode$1(_component_v_tab, { value: "library" }, {
          default: _withCtx$1(() => [...(_cache[32] || (_cache[32] = [
            _createTextVNode$1("媒体目录", -1)
          ]))]),
          _: 1
        }),
        _createVNode$1(_component_v_tab, { value: "scan" }, {
          default: _withCtx$1(() => [...(_cache[33] || (_cache[33] = [
            _createTextVNode$1("媒体扫描", -1)
          ]))]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode$1(_component_v_divider),
    (loading.value)
      ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_4$1, "加载中…"))
      : (_openBlock$1(), _createBlock$1(_component_VWindow, {
          key: 2,
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[27] || (_cache[27] = $event => ((tab).value = $event)),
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
                      default: _withCtx$1(() => [...(_cache[34] || (_cache[34] = [
                        _createTextVNode$1("基本开关", -1)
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
                                _createElementVNode$1("div", _hoisted_5$1, [
                                  _createVNode$1(_component_VTextField, {
                                    "model-value": form.value.cron,
                                    label: "检查周期",
                                    readonly: "",
                                    density: "comfortable",
                                    "hide-details": "",
                                    "append-inner-icon": "mdi-clock-outline",
                                    "onClick:control": _cache[4] || (_cache[4] = $event => (cronOpen.value = !cronOpen.value)),
                                    "onClick:appendInner": _cache[5] || (_cache[5] = $event => (cronOpen.value = !cronOpen.value))
                                  }, null, 8, ["model-value"]),
                                  _createVNode$1(_component_VExpandTransition, null, {
                                    default: _withCtx$1(() => [
                                      (cronOpen.value)
                                        ? (_openBlock$1(), _createBlock$1(_component_VCard, {
                                            key: 0,
                                            variant: "tonal",
                                            class: "mt-2 cron-panel"
                                          }, {
                                            default: _withCtx$1(() => [
                                              _createVNode$1(_component_VCardText, { class: "pa-2" }, {
                                                default: _withCtx$1(() => [
                                                  _createVNode$1(_component_VCronVuetify, {
                                                    "model-value": form.value.cron,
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
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSelect, {
                                  modelValue: form.value.process_mode,
                                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.process_mode) = $event)),
                                  label: "整理模式",
                                  items: modeItems,
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.show_sidebar_nav,
                                  "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((form.value.show_sidebar_nav) = $event)),
                                  label: "在侧边栏“整理”下显示插件入口",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.use_tmdb_poster,
                                  "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.use_tmdb_poster) = $event)),
                                  label: "本地找不到海报时从 TMDB 取海报",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[35] || (_cache[35] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 复用 MoviePilot 已配置的 TMDB：媒体目录里没有 poster.jpg / folder.jpg / cover.jpg 等本地海报时， 按片名与年份查询 TMDB，把海报下载到插件缓存目录后显示在海报墙上 ", -1))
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
                      default: _withCtx$1(() => [...(_cache[36] || (_cache[36] = [
                        _createTextVNode$1("转封装参数", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardSubtitle, { class: "text-caption" }, {
                      default: _withCtx$1(() => [...(_cache[37] || (_cache[37] = [
                        _createTextVNode$1(" 以下参数在自动整理时生效；预览里手动选定的音轨、字幕优先于这里的设置。 ", -1)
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
                                _createVNode$1(_component_VTextField, {
                                  modelValue: form.value.ffmpeg_path,
                                  "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((form.value.ffmpeg_path) = $event)),
                                  label: "ffmpeg 路径",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[38] || (_cache[38] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 调用 ffmpeg 的程序名或完整路径。容器自带 ffmpeg，保持默认 ffmpeg 即可； 换成自定义镜像后找不到命令时，可填写绝对路径。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VTextField, {
                                  modelValue: form.value.timeout_hours,
                                  "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((form.value.timeout_hours) = $event)),
                                  modelModifiers: { number: true },
                                  label: "单部超时（小时）",
                                  type: "number",
                                  min: "1",
                                  max: "48",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[39] || (_cache[39] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 单部电影的超时上限，范围 1 到 48 小时。超时即终止该部并记为失败，不会留下半成品文件。 转封装是流复制、不重新编码，一般几十分钟内完成；超大原盘或慢速网络存储才需要调大。 ", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSelect, {
                                  modelValue: form.value.audio_mode,
                                  "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((form.value.audio_mode) = $event)),
                                  label: "自动整理音轨保留",
                                  items: audioModeOptions,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[40] || (_cache[40] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 自动整理时保留哪些音轨。全部音轨最稳妥；只留第一条体积最小； 保留主音轨会优先选无损格式（TrueHD、DTS-HD MA、LPCM）中声道最多的一条。 也可以在预览中逐条点选需要的音轨，预览的选择优先于这里。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.keep_disc_subtitles,
                                  "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((form.value.keep_disc_subtitles) = $event)),
                                  label: "保留原盘字幕",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[41] || (_cache[41] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 关闭后输出的 MKV 不含原盘字幕，适合统一使用外挂字幕。 原盘字幕多为图形字幕（PGS），无法转成文本字幕，只能原样搬进 MKV。 ", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSelect, {
                                  modelValue: form.value.track_index,
                                  "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((form.value.track_index) = $event)),
                                  modelModifiers: { number: true },
                                  label: "自动整理字幕轨保留",
                                  items: subtitleTrackOptions,
                                  disabled: !form.value.keep_disc_subtitles,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[42] || (_cache[42] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 自动整理时保留哪条字幕轨。不确定哪条是中文时选全部字幕，播放器里再切换； 也可以在预览中逐条点选需要的字幕，预览的选择优先于这里。 ", -1))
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
                      default: _withCtx$1(() => [...(_cache[43] || (_cache[43] = [
                        _createTextVNode$1("转封装完成后的订阅优先级处理", -1)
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
                                _createVNode$1(_component_VSelect, {
                                  modelValue: form.value.subscribe_priority_mode,
                                  "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((form.value.subscribe_priority_mode) = $event)),
                                  label: "转封装完成后的订阅优先级处理",
                                  items: priorityModeItems,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[44] || (_cache[44] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 只作用于已存在且开启洗版的电影订阅；没有订阅或未开启洗版的不会处理。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [...(_cache[45] || (_cache[45] = [
                                _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, [
                                  _createElementVNode$1("div", null, [
                                    _createElementVNode$1("strong", null, "赋分 +1 档"),
                                    _createTextVNode$1("：按规则组向上找最近的一档 REMUX（通常 +1 分），能被更高档位继续洗版，不会被低优先组洗掉。")
                                  ]),
                                  _createElementVNode$1("div", { class: "mt-1" }, [
                                    _createElementVNode$1("strong", null, "直接赋分 100"),
                                    _createTextVNode$1("：标记为已完成，MoviePilot 不再为它洗版；以后即使出现更高版本也不会自动替换。")
                                  ]),
                                  _createElementVNode$1("div", { class: "mt-1" }, "原盘无有效分数时，按成品分辨率取该分辨率下最低的 REMUX 档；该分辨率没有 REMUX 档（如 720P/480P）则跳过。")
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
                        _cache[47] || (_cache[47] = _createElementVNode$1("span", { class: "me-auto" }, "MKVToolNix", -1)),
                        (form.value.enable_mkvtoolnix)
                          ? (_openBlock$1(), _createBlock$1(_component_VChip, {
                              key: 0,
                              size: "small",
                              color: mkvtoolnix.value.available ? 'success' : 'warning',
                              variant: "tonal"
                            }, {
                              default: _withCtx$1(() => [
                                _createTextVNode$1(_toDisplayString$1(mkvtoolnix.value.available ? '已就绪' : '未安装'), 1)
                              ]),
                              _: 1
                            }, 8, ["color"]))
                          : (_openBlock$1(), _createBlock$1(_component_VChip, {
                              key: 1,
                              size: "small",
                              variant: "tonal"
                            }, {
                              default: _withCtx$1(() => [...(_cache[46] || (_cache[46] = [
                                _createTextVNode$1("使用 ffmpeg", -1)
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
                          "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((form.value.enable_mkvtoolnix) = $event)),
                          label: "启用 MKVToolNix（可选）",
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
                          default: _withCtx$1(() => [...(_cache[48] || (_cache[48] = [
                            _createTextVNode$1(" 未启用时全程只用 ffmpeg 转封装：普通蓝光与 HDR10 不受影响； ", -1),
                            _createElementVNode$1("strong", null, "双层杜比视界会退化为 HDR10", -1),
                            _createTextVNode$1("，DVD 分卷的字幕也可能丢失。 需要这两项能力时再打开此开关。 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock$1(), _createBlock$1(_component_VCardText, { key: 1 }, {
                          default: _withCtx$1(() => [
                            _createElementVNode$1("div", _hoisted_6$1, [
                              _cache[49] || (_cache[49] = _createElementVNode$1("div", { class: "font-weight-medium mb-1" }, "作用（不装也能用，但两项能力会受影响）", -1)),
                              _cache[50] || (_cache[50] = _createElementVNode$1("div", null, [
                                _createTextVNode$1("· "),
                                _createElementVNode$1("strong", null, "双层杜比视界（Profile 7）"),
                                _createTextVNode$1("：ffmpeg 流复制会丢弃增强层，只有 mkvmerge 能合并 RPU。缺失时成品会退化成 HDR10。")
                              ], -1)),
                              _cache[51] || (_cache[51] = _createElementVNode$1("div", null, [
                                _createTextVNode$1("· "),
                                _createElementVNode$1("strong", null, "DVD 分卷拼接的字幕保留"),
                                _createTextVNode$1("：需要 mkvextract 导出占位字幕轨。缺失时 DVD 字幕可能丢失。")
                              ], -1)),
                              _createElementVNode$1("div", _hoisted_7$1, " 当前：" + _toDisplayString$1(mkvtoolnix.value.version || '未安装'), 1),
                              (mkvtoolnix.value.mkvmerge)
                                ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_8$1, _toDisplayString$1(mkvtoolnix.value.mkvmerge), 1))
                                : _createCommentVNode$1("", true)
                            ]),
                            _createVNode$1(_component_VTextField, {
                              modelValue: form.value.mkvtoolnix_dir,
                              "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((form.value.mkvtoolnix_dir) = $event)),
                              label: "MKVToolNix 安装目录",
                              density: "compact",
                              "hide-details": "",
                              class: "mb-1",
                              placeholder: "/config/tools/mkvtoolnix",
                              onBlur: refreshMkvToolnix
                            }, null, 8, ["modelValue"]),
                            _cache[59] || (_cache[59] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mb-2" }, [
                              _createTextVNode$1(" 默认 "),
                              _createElementVNode$1("code", null, "/config/tools/mkvtoolnix"),
                              _createTextVNode$1("（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别。 在线安装与离线解包都会装到这里。 ")
                            ], -1)),
                            (mkvtoolnixMessage.value)
                              ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                  key: 0,
                                  type: "info",
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mb-2"
                                }, {
                                  default: _withCtx$1(() => [
                                    _createTextVNode$1(_toDisplayString$1(mkvtoolnixMessage.value), 1)
                                  ]),
                                  _: 1
                                }))
                              : _createCommentVNode$1("", true),
                            _createElementVNode$1("div", _hoisted_9$1, [
                              (mkvtoolnix.value.x86_64)
                                ? (_openBlock$1(), _createBlock$1(_component_VBtn, {
                                    key: 0,
                                    size: "small",
                                    color: "primary",
                                    variant: "flat",
                                    "prepend-icon": "mdi-download",
                                    loading: mkvtoolnixLoading.value,
                                    onClick: _cache[17] || (_cache[17] = $event => (doInstallMkvToolnix('online')))
                                  }, {
                                    default: _withCtx$1(() => [...(_cache[52] || (_cache[52] = [
                                      _createTextVNode$1(" 在线安装 ", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["loading"]))
                                : _createCommentVNode$1("", true),
                              _createVNode$1(_component_VBtn, {
                                size: "small",
                                variant: "tonal",
                                "prepend-icon": "mdi-package-variant",
                                loading: mkvtoolnixLoading.value,
                                onClick: _cache[18] || (_cache[18] = $event => (doInstallMkvToolnix('offline')))
                              }, {
                                default: _withCtx$1(() => [...(_cache[53] || (_cache[53] = [
                                  _createTextVNode$1(" 从安装目录解包安装 ", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode$1(_component_VBtn, {
                                size: "small",
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                onClick: refreshMkvToolnix
                              }, {
                                default: _withCtx$1(() => [...(_cache[54] || (_cache[54] = [
                                  _createTextVNode$1(" 刷新状态 ", -1)
                                ]))]),
                                _: 1
                              }),
                              _createElementVNode$1("span", _hoisted_10$1, "架构：" + _toDisplayString$1(mkvtoolnix.value.arch || '未知'), 1)
                            ]),
                            _createVNode$1(_component_VExpansionPanels, {
                              variant: "accordion",
                              flat: ""
                            }, {
                              default: _withCtx$1(() => [
                                (mkvtoolnix.value.x86_64)
                                  ? (_openBlock$1(), _createBlock$1(_component_VExpansionPanel, { key: 0 }, {
                                      default: _withCtx$1(() => [
                                        _createVNode$1(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                          default: _withCtx$1(() => [...(_cache[55] || (_cache[55] = [
                                            _createTextVNode$1("在线安装（仅 x86_64）", -1)
                                          ]))]),
                                          _: 1
                                        }),
                                        _createVNode$1(_component_VExpansionPanelText, { class: "text-caption" }, {
                                          default: _withCtx$1(() => [...(_cache[56] || (_cache[56] = [
                                            _createElementVNode$1("div", null, "1. 点上面的「在线安装」，插件会通过 MoviePilot 设置里的代理下载官方 AppImage。", -1),
                                            _createElementVNode$1("div", null, [
                                              _createTextVNode$1("2. 下载地址："),
                                              _createElementVNode$1("code", null, "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                              _createTextVNode$1("（默认尝试 104.0、103.0）。")
                                            ], -1),
                                            _createElementVNode$1("div", null, [
                                              _createTextVNode$1("3. 下载后自动解包到 "),
                                              _createElementVNode$1("code", null, "/config/tools/mkvtoolnix"),
                                              _createTextVNode$1("，该目录在持久化卷上，容器重建不会丢失。")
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
                                      default: _withCtx$1(() => [...(_cache[57] || (_cache[57] = [
                                        _createTextVNode$1("离线安装（x86_64 / ARM 通用）", -1)
                                      ]))]),
                                      _: 1
                                    }),
                                    _createVNode$1(_component_VExpansionPanelText, { class: "text-caption" }, {
                                      default: _withCtx$1(() => [...(_cache[58] || (_cache[58] = [
                                        _createElementVNode$1("div", { class: "font-weight-medium mb-1" }, "x86_64", -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("在能上网的电脑打开 "),
                                          _createElementVNode$1("a", {
                                            href: "https://mkvtoolnix.download/downloads.html",
                                            target: "_blank",
                                            rel: "noopener"
                                          }, "mkvtoolnix.download/downloads.html"),
                                          _createTextVNode$1("，")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("下载 “Linux AppImage” 的 "),
                                          _createElementVNode$1("code", null, "MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                          _createTextVNode$1("，")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("把它放进 "),
                                          _createElementVNode$1("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode$1("，再点上面的「从安装目录解包安装」。")
                                        ], -1),
                                        _createElementVNode$1("div", { class: "font-weight-medium mt-2 mb-1" }, "ARM（aarch64 / armv7）", -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("官方"),
                                          _createElementVNode$1("strong", null, "不提供"),
                                          _createTextVNode$1(" ARM 的 AppImage，需要下载发行版软件包：")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("· Debian / Ubuntu："),
                                          _createElementVNode$1("code", null, "pkgs.org"),
                                          _createTextVNode$1(" 搜 mkvtoolnix，下载 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix_*_arm64.deb"),
                                          _createTextVNode$1("（或 armhf）")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("· Alpine："),
                                          _createElementVNode$1("code", null, "dl-cdn.alpinelinux.org"),
                                          _createTextVNode$1(" 对应版本目录下取 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix-*.apk")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("· Arch Linux ARM："),
                                          _createElementVNode$1("code", null, "archlinuxarm.org"),
                                          _createTextVNode$1(" 的 "),
                                          _createElementVNode$1("code", null, "mkvtoolnix-*.pkg.tar.*")
                                        ], -1),
                                        _createElementVNode$1("div", null, [
                                          _createTextVNode$1("解包 deb："),
                                          _createElementVNode$1("code", null, "ar x 包.deb && tar -xf data.tar.*"),
                                          _createTextVNode$1("，把 "),
                                          _createElementVNode$1("code", null, "usr/bin/mkvmerge"),
                                          _createTextVNode$1("、"),
                                          _createElementVNode$1("code", null, "mkvextract"),
                                          _createTextVNode$1(" 和 "),
                                          _createElementVNode$1("code", null, "usr/lib/*"),
                                          _createTextVNode$1(" 里的 "),
                                          _createElementVNode$1("code", null, "lib*.so*"),
                                          _createTextVNode$1(" 复制到 "),
                                          _createElementVNode$1("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode$1("（库放 "),
                                          _createElementVNode$1("code", null, "lib/"),
                                          _createTextVNode$1(" 子目录）。")
                                        ], -1),
                                        _createElementVNode$1("div", { class: "mt-2 text-medium-emphasis" }, [
                                          _createTextVNode$1(" 也可以直接在容器里用发行版包管理器安装（如 "),
                                          _createElementVNode$1("code", null, "apk add mkvtoolnix"),
                                          _createTextVNode$1("），插件会自动回退到系统 PATH 里的 mkvmerge；但容器重建后需要重装。 ")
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
            _createVNode$1(_component_VWindowItem, { value: "library" }, {
              default: _withCtx$1(() => [
                (loadError.value)
                  ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                      key: 0,
                      type: "warning",
                      variant: "tonal",
                      class: "mb-3",
                      density: "compact"
                    }, {
                      default: _withCtx$1(() => [
                        _createTextVNode$1(_toDisplayString$1(loadError.value), 1)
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
                      default: _withCtx$1(() => [...(_cache[60] || (_cache[60] = [
                        _createTextVNode$1("扫描范围", -1)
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
                                _createVNode$1(_component_VSelect, {
                                  "model-value": libraryValues.value,
                                  items: libraries.value,
                                  label: "媒体库目录（可多选）",
                                  multiple: "",
                                  chips: "",
                                  "closable-chips": "",
                                  density: "compact",
                                  "hide-details": "",
                                  "onUpdate:modelValue": onLibraryChange
                                }, null, 8, ["model-value", "items"])
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSelect, {
                                  "model-value": downloadValues.value,
                                  items: downloadDirs.value,
                                  label: "下载目录（可多选，需开启“清理下载目录BDMV文件”）",
                                  multiple: "",
                                  chips: "",
                                  "closable-chips": "",
                                  density: "compact",
                                  "hide-details": "",
                                  "onUpdate:modelValue": onDownloadChange
                                }, null, 8, ["model-value", "items"])
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _cache[61] || (_cache[61] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-2" }, " 目录选项来自“设定-目录”中的本地目录；只处理含 BDMV/PLAYLIST 的蓝光原盘目录。 ", -1))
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
                      default: _withCtx$1(() => [...(_cache[62] || (_cache[62] = [
                        _createTextVNode$1("扫描与清理", -1)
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
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.clean_library,
                                  "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((form.value.clean_library) = $event)),
                                  label: "清理媒体库BDMV文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[63] || (_cache[63] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后删除媒体库原盘目录中的 BDMV/CERTIFICATE 等原盘文件", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.clean_download,
                                  "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((form.value.clean_download) = $event)),
                                  label: "清理下载目录BDMV文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[64] || (_cache[64] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, "同时处理下载目录中的原盘；关闭时下载目录中的原盘保持不动", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.scan_iso,
                                  "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((form.value.scan_iso) = $event)),
                                  label: "扫描 ISO 蓝光镜像（.iso）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[65] || (_cache[65] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, " 扫描媒体库与下载目录中的 .iso 镜像，挂载后按 BDMV 原盘转封装；需要容器可挂载 loop 镜像（CAP_SYS_ADMIN 与可见的 /dev/loop*） ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [...(_cache[66] || (_cache[66] = [
                                _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 镜像清理与 BDMV 目录清理相互独立，按设置分别执行；关闭时只卸载挂载点，镜像文件保留 ", -1)
                              ]))]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        (form.value.scan_iso && mountCapability.value && !mountCapability.value.ok)
                          ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                              key: 0,
                              type: "warning",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-2"
                            }, {
                              default: _withCtx$1(() => [
                                _createElementVNode$1("div", _hoisted_11$1, "当前容器无法挂载 ISO：" + _toDisplayString$1(mountCapability.value.problems.join('、')), 1),
                                _cache[68] || (_cache[68] = _createElementVNode$1("div", { class: "text-caption" }, " 插件无法自行提升权限（这是容器的安全边界），需要修改容器配置后重建容器。docker-compose 在服务下加入： ", -1)),
                                _createElementVNode$1("pre", _hoisted_12$1, _toDisplayString$1(mountCapability.value.compose_snippet), 1),
                                _cache[69] || (_cache[69] = _createElementVNode$1("div", { class: "text-caption" }, [
                                  _createTextVNode$1(" 或改用 "),
                                  _createElementVNode$1("code", null, "privileged: true"),
                                  _createTextVNode$1("。改完执行 "),
                                  _createElementVNode$1("code", null, "docker compose up -d"),
                                  _createTextVNode$1("。 在此之前，ISO 会被跳过，BDMV 目录不受影响。 ")
                                ], -1)),
                                _createVNode$1(_component_VBtn, {
                                  size: "x-small",
                                  variant: "text",
                                  class: "mt-1",
                                  loading: capabilityLoading.value,
                                  onClick: refreshCapability
                                }, {
                                  default: _withCtx$1(() => [...(_cache[67] || (_cache[67] = [
                                    _createTextVNode$1(" 重新检测 ", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["loading"])
                              ]),
                              _: 1
                            }))
                          : (form.value.scan_iso && mountCapability.value && mountCapability.value.ok)
                            ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                key: 1,
                                type: "success",
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2"
                              }, {
                                default: _withCtx$1(() => [
                                  _createTextVNode$1(" 挂载能力正常，可见 loop 设备 " + _toDisplayString$1(mountCapability.value.loop_count) + " 个，ISO 镜像可以正常处理。 ", 1)
                                ]),
                                _: 1
                              }))
                            : (form.value.scan_iso && capabilityLoading.value)
                              ? (_openBlock$1(), _createBlock$1(_component_VAlert, {
                                  key: 2,
                                  type: "info",
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mt-2"
                                }, {
                                  default: _withCtx$1(() => [...(_cache[70] || (_cache[70] = [
                                    _createTextVNode$1(" 正在检测容器挂载能力… ", -1)
                                  ]))]),
                                  _: 1
                                }))
                              : _createCommentVNode$1("", true),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.clean_library_iso,
                                  "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((form.value.clean_library_iso) = $event)),
                                  label: "清理媒体库ISO镜像（转封装后删除 .iso）",
                                  "hide-details": "",
                                  class: "mt-1",
                                  disabled: !form.value.scan_iso
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[71] || (_cache[71] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后卸载并删除媒体库中的 .iso 镜像；与“清理媒体库BDMV文件”互不影响", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.clean_iso,
                                  "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((form.value.clean_iso) = $event)),
                                  label: "清理下载目录ISO镜像（转封装后删除 .iso）",
                                  "hide-details": "",
                                  class: "mt-1",
                                  disabled: !form.value.scan_iso
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[72] || (_cache[72] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后卸载并删除下载目录中的 .iso 镜像；与“清理下载目录BDMV文件”互不影响", -1))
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
                      default: _withCtx$1(() => [...(_cache[73] || (_cache[73] = [
                        _createTextVNode$1("发现与自动整理", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx$1(() => [
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.watch_library,
                                  "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((form.value.watch_library) = $event)),
                                  label: "实时监控媒体库目录（发现新原盘立即加入待整理）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[74] || (_cache[74] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, " 按下面的间隔扫描「扫描范围」勾选的目录，只要出现新的蓝光原盘（BDMV 目录）或 ISO 镜像， 就立即加入待整理。覆盖手动拷贝、其它工具写入等所有途径，不需要经过 MoviePilot 整理 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VTextField, {
                                  modelValue: form.value.watch_interval,
                                  "onUpdate:modelValue": _cache[25] || (_cache[25] = $event => ((form.value.watch_interval) = $event)),
                                  modelModifiers: { number: true },
                                  label: "监控间隔（分钟）",
                                  type: "number",
                                  min: "1",
                                  max: "120",
                                  density: "compact",
                                  "hide-details": "",
                                  class: "mt-1",
                                  disabled: !form.value.watch_library
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[75] || (_cache[75] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, "1 至 120 分钟，默认 5 分钟；启用时首次运行只建立基线，不会把已有原盘重复入队", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode$1(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx$1(() => [
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [
                                _createVNode$1(_component_VSwitch, {
                                  modelValue: form.value.auto_enqueue,
                                  "onUpdate:modelValue": _cache[26] || (_cache[26] = $event => ((form.value.auto_enqueue) = $event)),
                                  label: "入库即整理（新原盘入库后自动加入待整理）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[76] || (_cache[76] = _createElementVNode$1("div", { class: "text-caption text-medium-emphasis" }, " 开启后，MoviePilot 每次整理入库完成都会检查落点：若是蓝光原盘（BDMV 目录）或 ISO 镜像， 立即加入待整理；自动模式下会紧接着开始转封装。普通单文件入库直接忽略 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode$1(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx$1(() => [...(_cache[77] || (_cache[77] = [
                                _createElementVNode$1("div", { class: "text-caption text-medium-emphasis mt-1" }, " 只处理上面「扫描范围」里勾选的目录内的入库；未勾选任何目录时，按扫描默认规则只覆盖本地电影/电视剧媒体库。 其它库（如音乐视频库）的原盘不会被接管。清理仍按上面的原盘清理开关执行。 ", -1)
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
        }, 8, ["modelValue"])),
    _createElementVNode$1("div", _hoisted_13$1, [
      _createVNode$1(_component_VBtn, {
        color: "success",
        variant: "flat",
        "prepend-icon": "mdi-content-save",
        loading: saving.value,
        onClick: saveAll
      }, {
        default: _withCtx$1(() => [...(_cache[78] || (_cache[78] = [
          _createTextVNode$1(" 保存设置 ", -1)
        ]))]),
        _: 1
      }, 8, ["loading"]),
      _createVNode$1(_component_VBtn, {
        color: "secondary",
        variant: "outlined",
        "prepend-icon": "mdi-folder-check",
        loading: saving.value,
        onClick: applyScanDirs
      }, {
        default: _withCtx$1(() => [...(_cache[79] || (_cache[79] = [
          _createTextVNode$1(" 应用扫描目录 ", -1)
        ]))]),
        _: 1
      }, 8, ["loading"])
    ])
  ]))
}
}

};
const SettingsPane = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-fcc5b0c8"]]);

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,mergeProps:_mergeProps,toDisplayString:_toDisplayString,withCtx:_withCtx,renderList:_renderList,Fragment:_Fragment,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,normalizeClass:_normalizeClass,createTextVNode:_createTextVNode,createBlock:_createBlock} = await importShared('vue');


const _hoisted_1 = { class: "bdmv-page" };
const _hoisted_2 = { class: "bdmv-header" };
const _hoisted_3 = { class: "bdmv-identity" };
const _hoisted_4 = { class: "bdmv-mobile-selected" };
const _hoisted_5 = { class: "bdmv-layout" };
const _hoisted_6 = { class: "bdmv-rail" };
const _hoisted_7 = { class: "bdmv-rail-list" };
const _hoisted_8 = ["aria-pressed", "onClick"];
const _hoisted_9 = {
  key: 0,
  class: "bdmv-badge"
};
const _hoisted_10 = {
  key: 1,
  class: "bdmv-count"
};
const _hoisted_11 = { class: "bdmv-rail-foot" };
const _hoisted_12 = { class: "bdmv-foot-value" };
const _hoisted_13 = { class: "bdmv-foot-value" };
const _hoisted_14 = { class: "bdmv-workspace" };

const {computed,onMounted,onUnmounted,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'AppPage',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
  navKey: { type: String, default: 'main' },
},
  setup(__props) {

/**
 * 原盘封装侧栏入口：桌面左侧分区导航，手机折叠为顶部下拉。
 * 分区：总览、待整理、整理明细、设置。
 */
const props = __props;

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'pending', title: '待整理', icon: 'mdi-disc-alert' },
  { key: 'detail', title: '整理明细', icon: 'mdi-movie-open-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
];

const active = ref('overview');
const loading = ref(false);
const submitting = ref(false);
const stopping = ref(false);
const errorMessage = ref('');
const successMessage = ref('');
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null);
const report = ref({});
const items = ref([]);
const pending = ref([]);
const summary = ref({});
const processMode = ref('manual');
const progress = ref({ running: false, percent: 0, done: 0, success: 0, failed: 0, total: 0, item_percent: 0, current: '', stage: '', current_id: '' });
const choices = ref({});
// 是否已提醒过「任务结束」，用于刷新列表时触发子组件更新
const refreshTick = ref(0);
// 记录扫描阶段进度：扫描与整理展示不同按钮
let timer = null;
let pollIdle = false;
// 防止进度数据变化过快时频繁刷新页面
const pendingCount = computed(() => (pending.value || []).length);
const doneCount = computed(() => (items.value || []).filter(row => row.status === 'done' || row.status === 'skipped').length);

const isScanning = computed(() => {
  const p = progress.value || {};
  const stage = String(p.stage || '');
  const current = String(p.current || '');
  return stage.includes('扫描') || stage.includes('检查') || current.includes('扫描')
});

/**
 * 读取页面数据。
 *
 * @param {boolean} quiet 是否静默刷新（不显示加载状态）
 */
async function refresh(quiet = false) {
  if (!quiet) loading.value = true;
  errorMessage.value = '';
  try {
    const data = await loadPageData();
    report.value = (data && data.report) || {};
    items.value = (data && data.items) || [];
    pending.value = (data && data.pending) || [];
    summary.value = (data && data.summary) || {};
    processMode.value = (data && data.process_mode) || 'manual';
    progress.value = (data && data.progress) || progress.value;
    refreshTick.value += 1;
    if (progress.value.running) startPolling();
    else if (pollIdle) stopPolling();
  } catch (err) {
    errorMessage.value = '读取数据失败：' + (err && err.message ? err.message : err);
    if (progress.value.running) startPolling();
  } finally {
    loading.value = false;
  }
}

/**
 * 启动轮询：进度运行时每 3 秒刷新一次。
 */
function startPolling() {
  if (timer) return
  pollIdle = false;
  timer = window.setInterval(async () => {
    try {
      await refresh(true);
      if (!progress.value.running) {
        pollIdle = true;
        window.clearInterval(timer);
        timer = null;
      }
    } catch (err) {
      // 单次读取失败不中断轮询
      pollIdle = false;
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
  pollIdle = true;
}

/**
 * 提交扫描任务。
 */
async function startScan() {
  submitting.value = true;
  errorMessage.value = '';
  successMessage.value = '';
  try {
    const data = await scan();
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '提交扫描失败';
      return
    }
    successMessage.value = (data && data.message) || '已提交扫描任务';
    await refresh(true);
    startPolling();
  } catch (err) {
    errorMessage.value = '提交扫描失败：' + (err && err.message ? err.message : err);
  } finally {
    submitting.value = false;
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

/**
 * 停止当前影片的整理。
 */
async function stopCurrent() {
  if (!(await askConfirm('停止当前影片的整理？会清理已生成的临时文件，原盘保持不动。', { title: '停止当前任务', confirmText: '停止', destructive: true }))) return
  stopping.value = true;
  try {
    const data = await stopCurrentTask();
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '停止失败';
    } else {
      successMessage.value = (data && data.message) || '已请求停止当前影片';
      await refresh(true);
    }
  } catch (err) {
    errorMessage.value = '停止失败：' + (err && err.message ? err.message : err);
  } finally {
    stopping.value = false;
  }
}

/**
 * 停止全部任务（扫描阶段无需确认）。
 */
async function stopAll() {
  if (!isScanning.value && !(await askConfirm('停止全部整理任务？已完成的影片不受影响，未开始的会标记为手动停止。', { title: '停止全部任务', confirmText: '全部停止', destructive: true }))) return
  stopping.value = true;
  try {
    const data = await stopAllTasks();
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '停止失败';
    } else {
      successMessage.value = (data && data.message) || '已请求停止全部任务';
      await refresh(true);
    }
  } catch (err) {
    errorMessage.value = '停止失败：' + (err && err.message ? err.message : err);
  } finally {
    stopping.value = false;
  }
}

/**
 * 收到子页面操作结果提示。
 *
 * @param {string} text 提示文案
 */
function notify(text) {
  successMessage.value = text || '';
  refresh(true);
}

/**
 * 收到子页面错误提示。
 *
 * @param {string} text 错误文案
 */
function notifyError(text) {
  errorMessage.value = text || '';
}

onMounted(async () => {
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api);
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  await refresh();
});

onUnmounted(stopPolling);

return (_ctx, _cache) => {
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_list_item = _resolveComponent("v-list-item");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_card_title = _resolveComponent("v-card-title");
  const _component_v_card_text = _resolveComponent("v-card-text");
  const _component_v_spacer = _resolveComponent("v-spacer");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_card_actions = _resolveComponent("v-card-actions");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_dialog = _resolveComponent("v-dialog");

  return (_openBlock(), _createBlock(PluginBoundary, null, {
    default: _withCtx(() => [
      _createElementVNode("div", _hoisted_1, [
        _createElementVNode("header", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _createVNode(_component_v_icon, {
              icon: "mdi-disc",
              color: "primary",
              size: "28"
            }),
            _cache[11] || (_cache[11] = _createElementVNode("div", null, [
              _createElementVNode("h1", null, "原盘封装"),
              _createElementVNode("p", null, "扫描媒体库中的蓝光原盘电影，逐部无损转封装为MKV并整理刮削，完成后删除原盘文件")
            ], -1))
          ])
        ]),
        _createVNode(_component_v_select, {
          class: "bdmv-mobile-select",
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
            _cache[14] || (_cache[14] = _createElementVNode("div", { class: "bdmv-rail-head" }, [
              _createElementVNode("span", { class: "text-subtitle-2" }, "分区")
            ], -1)),
            _createElementVNode("div", _hoisted_7, [
              (_openBlock(), _createElementBlock(_Fragment, null, _renderList(SECTIONS, (section) => {
                return _createElementVNode("button", {
                  key: section.key,
                  type: "button",
                  class: _normalizeClass(["bdmv-rail-item", { 'bdmv-rail-item--active': section.key === active.value }]),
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
                    : (section.key === 'detail' && doneCount.value)
                      ? (_openBlock(), _createElementBlock("span", _hoisted_10, _toDisplayString(doneCount.value), 1))
                      : _createCommentVNode("", true)
                ], 10, _hoisted_8)
              }), 64))
            ]),
            _createElementVNode("div", _hoisted_11, [
              _cache[12] || (_cache[12] = _createElementVNode("div", { class: "bdmv-foot-label" }, "最近检查", -1)),
              _createElementVNode("div", _hoisted_12, _toDisplayString(summary.value.last_check || '尚未扫描'), 1),
              _cache[13] || (_cache[13] = _createElementVNode("div", { class: "bdmv-foot-label mt-1" }, "运行状态", -1)),
              _createElementVNode("div", _hoisted_13, _toDisplayString(progress.value.running ? (isScanning.value ? '扫描中' : '整理中') : '空闲'), 1)
            ])
          ]),
          _createElementVNode("main", _hoisted_14, [
            (errorMessage.value)
              ? (_openBlock(), _createBlock(_component_v_alert, {
                  key: 0,
                  type: "error",
                  variant: "tonal",
                  density: "compact",
                  closable: "",
                  class: "mb-2",
                  "onClick:close": _cache[1] || (_cache[1] = $event => (errorMessage.value = ''))
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(errorMessage.value), 1)
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true),
            (successMessage.value)
              ? (_openBlock(), _createBlock(_component_v_alert, {
                  key: 1,
                  type: "success",
                  variant: "tonal",
                  density: "compact",
                  closable: "",
                  class: "mb-2",
                  "onClick:close": _cache[2] || (_cache[2] = $event => (successMessage.value = ''))
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(successMessage.value), 1)
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true),
            (active.value === 'overview')
              ? (_openBlock(), _createBlock(OverviewPane, {
                  key: 2,
                  report: report.value,
                  items: items.value,
                  pending: pending.value,
                  summary: summary.value,
                  progress: progress.value,
                  "process-mode": processMode.value,
                  loading: loading.value,
                  stopping: stopping.value,
                  "is-scanning": isScanning.value,
                  onRefresh: _cache[3] || (_cache[3] = $event => (refresh())),
                  onScan: startScan,
                  onStopCurrent: stopCurrent,
                  onStopAll: stopAll,
                  onGoto: _cache[4] || (_cache[4] = (key) => (active.value = key)),
                  onNotify: notify,
                  onNotifyError: notifyError
                }, null, 8, ["report", "items", "pending", "summary", "progress", "process-mode", "loading", "stopping", "is-scanning"]))
              : (active.value === 'pending')
                ? (_openBlock(), _createBlock(PendingPane, {
                    key: 3,
                    pending: pending.value,
                    progress: progress.value,
                    "process-mode": processMode.value,
                    loading: loading.value,
                    choices: choices.value,
                    "refresh-tick": refreshTick.value,
                    onRefresh: _cache[5] || (_cache[5] = $event => (refresh(true))),
                    onNotify: notify,
                    onNotifyError: notifyError,
                    onChoice: _cache[6] || (_cache[6] = (payload) => (choices.value = { ...choices.value, ...payload }))
                  }, null, 8, ["pending", "progress", "process-mode", "loading", "choices", "refresh-tick"]))
                : (active.value === 'detail')
                  ? (_openBlock(), _createBlock(DetailPane, {
                      key: 4,
                      items: items.value,
                      loading: loading.value,
                      "refresh-tick": refreshTick.value,
                      onRefresh: _cache[7] || (_cache[7] = $event => (refresh(true))),
                      onNotify: notify,
                      onNotifyError: notifyError
                    }, null, 8, ["items", "loading", "refresh-tick"]))
                  : (_openBlock(), _createBlock(SettingsPane, {
                      key: 5,
                      api: __props.api,
                      "plugin-id": __props.pluginId,
                      onNotify: notify,
                      onNotifyError: notifyError
                    }, null, 8, ["api", "plugin-id"]))
          ])
        ]),
        _createVNode(_component_v_dialog, {
          "model-value": !!confirmState.value,
          "max-width": "420",
          "onUpdate:modelValue": _cache[10] || (_cache[10] = (v) => !v && resolveConfirm(false))
        }, {
          default: _withCtx(() => [
            (confirmState.value)
              ? (_openBlock(), _createBlock(_component_v_card, { key: 0 }, {
                  default: _withCtx(() => [
                    _createVNode(_component_v_card_title, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(confirmState.value.title), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_card_text, null, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(confirmState.value.message), 1)
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_card_actions, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_spacer),
                        _createVNode(_component_v_btn, {
                          variant: "text",
                          onClick: _cache[8] || (_cache[8] = $event => (resolveConfirm(false)))
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(confirmState.value.cancelText), 1)
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_v_btn, {
                          color: confirmState.value.destructive ? 'error' : 'primary',
                          variant: "flat",
                          onClick: _cache[9] || (_cache[9] = $event => (resolveConfirm(true)))
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(confirmState.value.confirmText), 1)
                          ]),
                          _: 1
                        }, 8, ["color"])
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true)
          ]),
          _: 1
        }, 8, ["model-value"])
      ])
    ]),
    _: 1
  }))
}
}

};
const AppPage = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-c9088154"]]);

export { AppPage as default };
