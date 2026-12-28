import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

/**
 * 插件前端的插件 API 访问封装。
 *
 * 优先使用宿主注入的 api 客户端（自动带登录态）；宿主未注入时退回到同源相对路径请求。
 */

const PLUGIN_ID = 'MovieDuplicateLimiter';
let injectedApi = null;

/**
 * 记录宿主注入的 api 客户端。
 *
 * @param {object} api 宿主客户端
 */
function setApi(api) {
  if (api && typeof api.get === 'function') injectedApi = api;
}

/**
 * 规整宿主客户端返回值。
 *
 * @param {any} payload 响应
 * @returns {any} 业务数据
 */
function unwrap(payload) {
  if (payload && payload.success === false) {
    throw new Error(payload.message || '接口返回失败')
  }
  if (payload && payload.data !== undefined && payload.data !== null) return payload.data
  return payload
}

/**
 * 调用插件自身的 API。
 *
 * @param {string} path 插件内路径，例如 options
 * @param {string} method 请求方法
 * @param {object} body 请求体
 * @returns {Promise<any>} 响应数据
 */
async function callPlugin(path, method = 'GET', body) {
  const relative = `${PLUGIN_ID}/${String(path).replace(/^\/+/, '')}`;
  if (injectedApi) {
    if (method === 'GET') return unwrap(await injectedApi.get(`plugin/${relative}`))
    return unwrap(await injectedApi.post(`plugin/${relative}`, body || {}))
  }
  const url = `/api/v1/plugin/${relative}`;
  const init = { method, credentials: 'include', headers: {} };
  if (body !== undefined && body !== null) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  const response = await fetch(url, init);
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return unwrap(await response.json())
}

/**
 * 读取规则组与媒体库目录下拉选项。
 *
 * @returns {Promise<object>} { rule_groups, libraries }
 */
function loadOptions() {
  return callPlugin('options')
}

/**
 * 读取侧栏页面数据。
 *
 * @returns {Promise<object>} 报告、待清理项与历史
 */
function loadPageData() {
  return callPlugin('page_data')
}

/**
 * 提交扫描任务。
 *
 * @returns {Promise<object>} 提交结果
 */
function rescan() {
  return callPlugin('rescan', 'POST', {})
}

/**
 * 执行清理。
 *
 * @param {string[]|null} ids 指定待清理项，为空时清理全部
 * @returns {Promise<object>} 清理结果
 */
function clean(ids) {
  return callPlugin('clean', 'POST', ids ? { ids } : {})
}

/**
 * 在待人工对比中指定保留版本，其余版本转入待清理。
 *
 * @param {string} title 影片标题（含年份）
 * @param {string} keepPath 保留版本路径
 * @returns {Promise<object>} 处理结果
 */
function reviewChoose(title, keepPath) {
  return callPlugin('review_choose', 'POST', { title, keep_path: keepPath })
}

/**
 * 跳过某部电影的重复对比，后续扫描不再提示。
 *
 * @param {string} title 影片标题（含年份）
 * @returns {Promise<object>} 处理结果
 */
function reviewSkip(title) {
  return callPlugin('review_skip', 'POST', { title })
}

/**
 * 把待清理项目转入待人工对比，由人工选择要保留的文件。
 *
 * @param {Array<{title: string, id: string}>} items 待对比的影片
 * @returns {Promise<object>} 处理结果
 */
function reviewConvert(items) {
  return callPlugin('review_convert', 'POST', { items })
}

/**
 * 读取插件当前配置。
 *
 * @returns {Promise<object>} 配置模型
 */
function loadConfig() {
  return callPlugin('config')
}

/**
 * 保存插件配置。
 *
 * @param {object} config 配置模型
 * @returns {Promise<any>} 保存结果
 */
function saveConfig(config) {
  return callPlugin('config', 'POST', config)
}

/**
 * 读取 MKVToolNix 状态。
 *
 * @returns {Promise<object>} 架构、版本、是否可用等
 */
function loadMkvToolnix() {
  return callPlugin('mkvtoolnix_status')
}

/**
 * 安装 MKVToolNix。
 *
 * @param {string} mode online / offline / auto
 * @returns {Promise<object>} 安装结果
 */
function installMkvToolnix(mode, directory) {
  return callPlugin('mkvtoolnix_install', 'POST', { mode, directory })
}

/**
 * 卸载 MKVToolNix（删除安装目录里的可执行文件与库）。
 *
 * @returns {Promise<object>} 卸载结果
 */
function uninstallMkvToolnix() {
  return callPlugin('mkvtoolnix_uninstall', 'POST', {})
}

const {createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = { class: "mdl-settings" };
const _hoisted_2 = { class: "pane-head" };
const _hoisted_3 = {
  key: 0,
  class: "pane-actions"
};
const _hoisted_4 = { class: "text-caption mb-2" };
const _hoisted_5 = { class: "mt-1 text-medium-emphasis" };
const _hoisted_6 = {
  key: 0,
  class: "text-warning mt-1"
};
const _hoisted_7 = {
  class: "d-flex flex-wrap align-center mb-2",
  style: {"gap":"8px"}
};
const _hoisted_8 = { class: "text-caption text-medium-emphasis" };
const _hoisted_9 = { class: "text-caption" };
const _hoisted_10 = {
  class: "d-flex flex-wrap mt-3",
  style: {"gap":"8px"}
};
const _hoisted_11 = { class: "cron-block" };

const {computed,onMounted,ref} = await importShared('vue');


const _sfc_main = {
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
  // 弹窗场景（「我的插件-设置」）由外层顶部栏提供保存/关闭按钮，这里隐藏自带的动作按钮
  hideActions: { type: Boolean, default: false },
},
  setup(__props, { expose: __expose }) {

const props = __props;


const ruleGroups = ref([]);
const libraries = ref([]);
const loadError = ref('');
const cronOpen = ref(false);
const tab = ref('basic');
const saving = ref(false);
const statusMessage = ref('');
const statusError = ref('');
const loading = ref(true);

// MKVToolNix 状态与安装
const mkvtoolnix = ref({ available: false, installed: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '', hint: '', hint: '' });
const mkvtoolnixLoading = ref(false);
const mkvtoolnixMessage = ref('');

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

// 卸载 MKVToolNix：只删安装目录里装的可执行文件与 lib/，不动离线安装包
async function doUninstallMkvToolnix() {
  mkvtoolnixLoading.value = true;
  mkvtoolnixMessage.value = '正在卸载 MKVToolNix…';
  try {
    const data = await uninstallMkvToolnix();
    if (data && data.status) mkvtoolnix.value = { ...mkvtoolnix.value, ...data.status };
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '已卸载';
    await refreshMkvToolnix();
  } catch (err) {
    mkvtoolnixMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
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

const form = ref({
  enabled: false,
  onlyonce: false,
  notify: false,
  realtime: false,
  show_sidebar_nav: false,
  read_remux_records: true,
  clean_orphan_nfo: false,
  use_tmdb_poster: true,
  enable_mkvtoolnix: false,
  mkvtoolnix_dir: '/config/tools/mkvtoolnix',
  clean_mode: 'auto',
  delete_loser_torrent: false,
  delete_winner_source: false,
  cron: '0 3 * * *',
  mappings: [],
  exclude_paths: '',
});

// 检查周期：宿主全局注册的 VCronVuetify 需要 5 段表达式，这里做 6 段（秒）与 5 段的兼容转换。
const cronParts = computed(() => String(form.value.cron || '').trim().split(/\s+/).filter(Boolean));

const cronValue5 = computed(() => {
  const parts = cronParts.value;
  if (parts.length === 6) return parts.slice(1).join(' ')
  if (parts.length === 5) return parts.join(' ')
  return '0 3 * * *'
});

const cronText = computed(() => cronValue5.value);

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

const mappingCount = computed(() => (form.value.mappings || []).length);

onMounted(async () => {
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

// 「我的插件-设置」弹窗的顶部栏通过 ref 调用保存，与页头保存按钮走同一段逻辑
__expose({ save: saveAllSettings, saving });

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_VTab = _resolveComponent("VTab");
  const _component_VTabs = _resolveComponent("VTabs");
  const _component_VDivider = _resolveComponent("VDivider");
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VChip = _resolveComponent("VChip");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VExpansionPanelTitle = _resolveComponent("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent("VExpansionPanels");
  const _component_VWindowItem = _resolveComponent("VWindowItem");
  const _component_VSpacer = _resolveComponent("VSpacer");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VTextarea = _resolveComponent("VTextarea");
  const _component_VCronVuetify = _resolveComponent("VCronVuetify");
  const _component_VExpandTransition = _resolveComponent("VExpandTransition");
  const _component_VWindow = _resolveComponent("VWindow");
  const _component_VForm = _resolveComponent("VForm");

  return (_openBlock(), _createElementBlock("section", _hoisted_1, [
    _createElementVNode("div", _hoisted_2, [
      _cache[21] || (_cache[21] = _createElementVNode("div", null, [
        _createElementVNode("h2", null, "设置"),
        _createElementVNode("p", null, "基本开关、媒体目录映射、媒体扫描与清理规则；所有字段与「我的插件-设置」共用同一份配置")
      ], -1)),
      (!__props.hideActions)
        ? (_openBlock(), _createElementBlock("div", _hoisted_3, [
            _createVNode(_component_v_btn, {
              color: "success",
              variant: "flat",
              "prepend-icon": "mdi-content-save",
              loading: saving.value,
              onClick: saveAllSettings
            }, {
              default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
                _createTextVNode("保存设置", -1)
              ]))]),
              _: 1
            }, 8, ["loading"])
          ]))
        : _createCommentVNode("", true)
    ]),
    (statusError.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(statusError.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    (statusMessage.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(statusMessage.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    _createVNode(_component_VForm, { class: "mdl-config" }, {
      default: _withCtx(() => [
        _createVNode(_component_VTabs, {
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
          density: "compact",
          "show-arrows": ""
        }, {
          default: _withCtx(() => [
            _createVNode(_component_VTab, { value: "basic" }, {
              default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
                _createTextVNode("基本", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_VTab, { value: "media" }, {
              default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
                _createTextVNode("媒体目录", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_VTab, { value: "scan" }, {
              default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                _createTextVNode("媒体扫描", -1)
              ]))]),
              _: 1
            })
          ]),
          _: 1
        }, 8, ["modelValue"]),
        _createVNode(_component_VDivider, { class: "mb-3" }),
        _createVNode(_component_VWindow, {
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((tab).value = $event)),
          touch: false
        }, {
          default: _withCtx(() => [
            _createVNode(_component_VWindowItem, { value: "basic" }, {
              default: _withCtx(() => [
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                        _createTextVNode("基本开关", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_VRow, { dense: "" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.enabled,
                                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((form.value.enabled) = $event)),
                                  label: "启用插件",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.onlyonce,
                                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((form.value.onlyonce) = $event)),
                                  label: "立即运行一次",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.notify,
                                  "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((form.value.notify) = $event)),
                                  label: "发送通知",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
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
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[26] || (_cache[26] = [
                        _createTextVNode("记录与资源", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_VRow, null, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, { cols: "12" }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.read_remux_records,
                                  "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((form.value.read_remux_records) = $event)),
                                  label: "读取原盘转封装插件（BDmvRemuxer）的记录",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[27] || (_cache[27] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, [
                                  _createTextVNode(" 开启后读取「原盘转封装」插件已完成任务的记录，用于两件事："),
                                  _createElementVNode("br"),
                                  _createTextVNode(" 1. 补全该版本的实际规格——杜比视界 Profile、HDR 范围、最佳音轨、时长，这些信息目录名和下载记录里常常没有；"),
                                  _createElementVNode("br"),
                                  _createTextVNode(" 2. 把它转封装产出的成品 MKV 排除在重复比对之外：这个文件是原盘的直拷产物， 与原盘规格同源，原盘的去留由转封装插件自己决定，本插件不再判它重复，也不抢先清理源盘。"),
                                  _createElementVNode("br"),
                                  _createTextVNode(" 关闭或未安装该插件时本插件照常工作，只是上面两项信息缺失：判定改用下载/整理记录与实测探测。 每次成功读取后会在本地保存一份记录快照，对方插件临时不可用时自动改用快照。 ")
                                ], -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, { cols: "12" }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.use_tmdb_poster,
                                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.use_tmdb_poster) = $event)),
                                  label: "本地找不到海报时从 TMDB 取海报",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[28] || (_cache[28] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 复用 MoviePilot 已配置的 TMDB：媒体目录里没有 poster.jpg / folder.jpg / cover.jpg 等本地海报时， 按片名与年份查询 TMDB，把海报下载到插件缓存目录后显示在海报墙上。 ", -1))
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
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, {
                      class: "text-subtitle-1 d-flex flex-wrap align-center",
                      style: {"gap":"4px 8px"}
                    }, {
                      default: _withCtx(() => [
                        _cache[30] || (_cache[30] = _createElementVNode("span", { class: "me-auto" }, "MKVToolNix（可选）", -1)),
                        (form.value.enable_mkvtoolnix)
                          ? (_openBlock(), _createBlock(_component_VChip, {
                              key: 0,
                              size: "small",
                              color: mkvtoolnix.value.installed ? 'success' : 'warning',
                              variant: "tonal"
                            }, {
                              default: _withCtx(() => [
                                _createTextVNode(_toDisplayString(mkvtoolnix.value.installed ? '已就绪' : '未安装'), 1)
                              ]),
                              _: 1
                            }, 8, ["color"]))
                          : (_openBlock(), _createBlock(_component_VChip, {
                              key: 1,
                              size: "small",
                              variant: "tonal"
                            }, {
                              default: _withCtx(() => [...(_cache[29] || (_cache[29] = [
                                _createTextVNode("仅用 ffprobe", -1)
                              ]))]),
                              _: 1
                            }))
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, { class: "pb-0 pt-0" }, {
                      default: _withCtx(() => [
                        _createVNode(_component_VSwitch, {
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
                      ? (_openBlock(), _createBlock(_component_VCardText, {
                          key: 0,
                          class: "text-caption text-medium-emphasis"
                        }, {
                          default: _withCtx(() => [...(_cache[31] || (_cache[31] = [
                            _createTextVNode(" 未启用时只用 ffprobe 探测：编码、分辨率、码率、HDR 与 REMUX 判定都不受影响； ", -1),
                            _createElementVNode("strong", null, "但蓝光原盘的字幕与音轨语言识别不出来", -1),
                            _createTextVNode("， CNSUB（中字）与国配相关规则层会缺一半依据，判定可能退化为“需人工确认”。 需要区分中字/国配时再打开此开关。 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock(), _createBlock(_component_VCardText, { key: 1 }, {
                          default: _withCtx(() => [
                            _createElementVNode("div", _hoisted_4, [
                              _cache[32] || (_cache[32] = _createElementVNode("div", { class: "font-weight-medium mb-1" }, "作用（不装也能用，但字幕与音轨语言会缺）", -1)),
                              _cache[33] || (_cache[33] = _createElementVNode("div", null, [
                                _createTextVNode("· "),
                                _createElementVNode("strong", null, "蓝光 m2ts 的轨道语言"),
                                _createTextVNode("：ffprobe 不解析蓝光 PMT 语言描述符（实测语言字段全为空）， 只有 mkvmerge 能读出 "),
                                _createElementVNode("code", null, "sub chi"),
                                _createTextVNode("、"),
                                _createElementVNode("code", null, "dts hd ma chi"),
                                _createTextVNode(" 这类信息。")
                              ], -1)),
                              _cache[34] || (_cache[34] = _createElementVNode("div", null, "· 拿不到语言时，规则组里的 CNSUB（中字）、SPECSUB（特效字幕）与国配层都无法判定， 带有中字的版本可能被当作“无中字”处理。", -1)),
                              _createElementVNode("div", _hoisted_5, " 当前版本：" + _toDisplayString(mkvtoolnix.value.version || '未安装'), 1),
                              (mkvtoolnix.value.hint)
                                ? (_openBlock(), _createElementBlock("div", _hoisted_6, _toDisplayString(mkvtoolnix.value.hint), 1))
                                : _createCommentVNode("", true)
                            ]),
                            _createVNode(_component_VTextField, {
                              modelValue: form.value.mkvtoolnix_dir,
                              "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.mkvtoolnix_dir) = $event)),
                              label: "MKVToolNix 安装目录",
                              density: "compact",
                              "hide-details": "",
                              placeholder: "/config/tools/mkvtoolnix",
                              class: "mb-1",
                              onBlur: refreshMkvToolnix
                            }, null, 8, ["modelValue"]),
                            _cache[43] || (_cache[43] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mb-2" }, [
                              _createTextVNode(" 默认 "),
                              _createElementVNode("code", null, "/config/tools/mkvtoolnix"),
                              _createTextVNode("（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别； 在线安装与离线解包都会装到这里。改成其他路径需先保存设置才会生效。 ")
                            ], -1)),
                            _createElementVNode("div", _hoisted_7, [
                              (mkvtoolnix.value.x86_64)
                                ? (_openBlock(), _createBlock(_component_VBtn, {
                                    key: 0,
                                    size: "small",
                                    color: "primary",
                                    variant: "flat",
                                    "prepend-icon": "mdi-download",
                                    loading: mkvtoolnixLoading.value,
                                    onClick: _cache[9] || (_cache[9] = $event => (doInstallMkvToolnix('online')))
                                  }, {
                                    default: _withCtx(() => [...(_cache[35] || (_cache[35] = [
                                      _createTextVNode("在线安装", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["loading"]))
                                : _createCommentVNode("", true),
                              _createVNode(_component_VBtn, {
                                size: "small",
                                variant: "tonal",
                                "prepend-icon": "mdi-package-variant",
                                loading: mkvtoolnixLoading.value,
                                onClick: _cache[10] || (_cache[10] = $event => (doInstallMkvToolnix('offline')))
                              }, {
                                default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                                  _createTextVNode("从安装目录解包安装", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode(_component_VBtn, {
                                size: "small",
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                onClick: refreshMkvToolnix
                              }, {
                                default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_VBtn, {
                                size: "x-small",
                                variant: "text",
                                color: "error",
                                disabled: mkvtoolnixLoading.value || !mkvtoolnix.value.installed,
                                onClick: doUninstallMkvToolnix
                              }, {
                                default: _withCtx(() => [...(_cache[38] || (_cache[38] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"]),
                              _createElementVNode("span", _hoisted_8, "架构：" + _toDisplayString(mkvtoolnix.value.arch || '未知'), 1)
                            ]),
                            (mkvtoolnixMessage.value)
                              ? (_openBlock(), _createBlock(_component_VAlert, {
                                  key: 0,
                                  type: "info",
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mb-2"
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(mkvtoolnixMessage.value), 1)
                                  ]),
                                  _: 1
                                }))
                              : _createCommentVNode("", true),
                            _createVNode(_component_VExpansionPanels, {
                              variant: "accordion",
                              flat: ""
                            }, {
                              default: _withCtx(() => [
                                (mkvtoolnix.value.x86_64)
                                  ? (_openBlock(), _createBlock(_component_VExpansionPanel, { key: 0 }, {
                                      default: _withCtx(() => [
                                        _createVNode(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                          default: _withCtx(() => [...(_cache[39] || (_cache[39] = [
                                            _createTextVNode("在线安装（仅 x86_64）", -1)
                                          ]))]),
                                          _: 1
                                        }),
                                        _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                          default: _withCtx(() => [...(_cache[40] || (_cache[40] = [
                                            _createElementVNode("div", null, "1. 点上面的「在线安装」，插件会通过 MoviePilot 设置里的代理下载官方 AppImage。", -1),
                                            _createElementVNode("div", null, [
                                              _createTextVNode("2. 下载地址："),
                                              _createElementVNode("code", null, "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                              _createTextVNode("（默认尝试 104.0、103.0）。")
                                            ], -1),
                                            _createElementVNode("div", null, [
                                              _createTextVNode("3. 下载后自动解包到 "),
                                              _createElementVNode("code", null, "/config/tools/mkvtoolnix"),
                                              _createTextVNode("，该目录在持久化卷上，容器重建不会丢失。")
                                            ], -1),
                                            _createElementVNode("div", { class: "text-medium-emphasis mt-1" }, "直连官方源通常只有十几 KB/s，务必确认 MoviePilot 已配置代理，否则会非常慢。", -1)
                                          ]))]),
                                          _: 1
                                        })
                                      ]),
                                      _: 1
                                    }))
                                  : _createCommentVNode("", true),
                                _createVNode(_component_VExpansionPanel, null, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                      default: _withCtx(() => [...(_cache[41] || (_cache[41] = [
                                        _createTextVNode("离线安装（x86_64 / ARM 通用）", -1)
                                      ]))]),
                                      _: 1
                                    }),
                                    _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                      default: _withCtx(() => [...(_cache[42] || (_cache[42] = [
                                        _createElementVNode("div", { class: "font-weight-medium mb-1" }, "x86_64", -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("在能上网的电脑打开 "),
                                          _createElementVNode("a", {
                                            href: "https://mkvtoolnix.download/downloads.html",
                                            target: "_blank",
                                            rel: "noopener"
                                          }, "mkvtoolnix.download/downloads.html"),
                                          _createTextVNode("，")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("下载 “Linux AppImage” 的 "),
                                          _createElementVNode("code", null, "MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                          _createTextVNode("，")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("把它放进 "),
                                          _createElementVNode("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode("，再点上面的「从安装目录解包安装」。")
                                        ], -1),
                                        _createElementVNode("div", { class: "font-weight-medium mt-2 mb-1" }, "ARM（aarch64 / armv7）", -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("官方"),
                                          _createElementVNode("strong", null, "不提供"),
                                          _createTextVNode(" ARM 的 AppImage，需要下载发行版软件包：")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("· Debian / Ubuntu："),
                                          _createElementVNode("code", null, "pkgs.org"),
                                          _createTextVNode(" 搜 mkvtoolnix，下载 "),
                                          _createElementVNode("code", null, "mkvtoolnix_*_arm64.deb"),
                                          _createTextVNode("（或 armhf）")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("· Alpine："),
                                          _createElementVNode("code", null, "dl-cdn.alpinelinux.org"),
                                          _createTextVNode(" 对应版本目录下取 "),
                                          _createElementVNode("code", null, "mkvtoolnix-*.apk")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("· Arch Linux ARM："),
                                          _createElementVNode("code", null, "archlinuxarm.org"),
                                          _createTextVNode(" 的 "),
                                          _createElementVNode("code", null, "mkvtoolnix-*.pkg.tar.*")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("解包 deb："),
                                          _createElementVNode("code", null, "ar x 包.deb && tar -xf data.tar.*"),
                                          _createTextVNode("，把 "),
                                          _createElementVNode("code", null, "usr/bin/mkvmerge"),
                                          _createTextVNode("、"),
                                          _createElementVNode("code", null, "mkvextract"),
                                          _createTextVNode(" 和 "),
                                          _createElementVNode("code", null, "usr/lib/*"),
                                          _createTextVNode(" 里的 "),
                                          _createElementVNode("code", null, "lib*.so*"),
                                          _createTextVNode(" 复制到 "),
                                          _createElementVNode("code", null, "/config/tools/mkvtoolnix/"),
                                          _createTextVNode("（库放 "),
                                          _createElementVNode("code", null, "lib/"),
                                          _createTextVNode(" 子目录）。")
                                        ], -1),
                                        _createElementVNode("div", { class: "mt-2 text-medium-emphasis" }, [
                                          _createTextVNode(" 也可以直接在容器里用发行版包管理器安装（如 "),
                                          _createElementVNode("code", null, "apk add mkvtoolnix"),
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
            _createVNode(_component_VWindowItem, { value: "media" }, {
              default: _withCtx(() => [
                (loadError.value)
                  ? (_openBlock(), _createBlock(_component_VAlert, {
                      key: 0,
                      type: "error",
                      variant: "tonal",
                      class: "mb-3",
                      density: "compact"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(loadError.value), 1)
                      ]),
                      _: 1
                    }))
                  : _createCommentVNode("", true),
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[44] || (_cache[44] = [
                        _createTextVNode("扫描范围", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _cache[50] || (_cache[50] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mb-2" }, " 每个映射组把「设定-规则-优先级规则组」里的一个规则组与「设定-目录」里的一个媒体库目录绑定； 同一部电影的原盘（BDMV 原盘目录或 ISO 镜像）与单文件按该规则组层级比对。 规则组或目录变化后重新打开本页即可看到最新选项。 ", -1)),
                        _createVNode(_component_VCard, {
                          variant: "outlined",
                          class: "mapping-card"
                        }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCardTitle, { class: "text-subtitle-2 d-flex align-center" }, {
                              default: _withCtx(() => [
                                _cache[45] || (_cache[45] = _createTextVNode(" 规则组 ↔ 媒体库目录 映射 ", -1)),
                                _createVNode(_component_VSpacer),
                                _createElementVNode("span", _hoisted_9, "共 " + _toDisplayString(mappingCount.value) + " 组", 1)
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCardText, null, {
                              default: _withCtx(() => [
                                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(form.value.mappings, (row, index) => {
                                  return (_openBlock(), _createBlock(_component_VRow, {
                                    key: index,
                                    align: "center"
                                  }, {
                                    default: _withCtx(() => [
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        md: "2"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSwitch, {
                                            modelValue: row.enabled,
                                            "onUpdate:modelValue": $event => ((row.enabled) = $event),
                                            label: "启用",
                                            "hide-details": "",
                                            density: "compact"
                                          }, null, 8, ["modelValue", "onUpdate:modelValue"])
                                        ]),
                                        _: 2
                                      }, 1024),
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        md: "5"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSelect, {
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
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        md: "4"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VSelect, {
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
                                      _createVNode(_component_VCol, {
                                        cols: "12",
                                        md: "1"
                                      }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VBtn, {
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
                                  ? (_openBlock(), _createBlock(_component_VAlert, {
                                      key: 0,
                                      type: "warning",
                                      variant: "tonal",
                                      density: "compact",
                                      class: "mt-2"
                                    }, {
                                      default: _withCtx(() => [...(_cache[46] || (_cache[46] = [
                                        _createTextVNode(" 尚未配置映射组：点击“生成映射组”按现有电影类媒体库目录生成。 ", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : _createCommentVNode("", true)
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createElementVNode("div", _hoisted_10, [
                          _createVNode(_component_VBtn, {
                            color: "primary",
                            variant: "tonal",
                            size: "small",
                            "prepend-icon": "mdi-plus",
                            onClick: addMapping
                          }, {
                            default: _withCtx(() => [...(_cache[47] || (_cache[47] = [
                              _createTextVNode("添加映射组", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode(_component_VBtn, {
                            color: "secondary",
                            variant: "tonal",
                            size: "small",
                            "prepend-icon": "mdi-auto-fix",
                            onClick: generateMappings
                          }, {
                            default: _withCtx(() => [...(_cache[48] || (_cache[48] = [
                              _createTextVNode("生成映射组", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode(_component_VBtn, {
                            color: "secondary",
                            variant: "outlined",
                            size: "small",
                            "prepend-icon": "mdi-link-variant",
                            onClick: applyMappings
                          }, {
                            default: _withCtx(() => [...(_cache[49] || (_cache[49] = [
                              _createTextVNode("应用映射组", -1)
                            ]))]),
                            _: 1
                          })
                        ]),
                        _cache[51] || (_cache[51] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " “应用映射组”只提交映射组表格；其余开关、清理模式、周期与排除路径请用“保存设置”一并保存。 ", -1)),
                        _createVNode(_component_VRow, { class: "mt-3" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, { cols: "12" }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VTextarea, {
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
            _createVNode(_component_VWindowItem, { value: "scan" }, {
              default: _withCtx(() => [
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "block"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[52] || (_cache[52] = [
                        _createTextVNode("检查周期", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createElementVNode("div", _hoisted_11, [
                          _createVNode(_component_VTextField, {
                            "model-value": cronText.value,
                            readonly: "",
                            density: "comfortable",
                            "hide-details": "",
                            "append-inner-icon": "mdi-clock-outline",
                            "onClick:control": _cache[12] || (_cache[12] = $event => (cronOpen.value = !cronOpen.value)),
                            "onClick:appendInner": _cache[13] || (_cache[13] = $event => (cronOpen.value = !cronOpen.value))
                          }, null, 8, ["model-value"]),
                          _createVNode(_component_VExpandTransition, null, {
                            default: _withCtx(() => [
                              (cronOpen.value)
                                ? (_openBlock(), _createBlock(_component_VCard, {
                                    key: 0,
                                    variant: "outlined",
                                    class: "mt-2 cron-panel"
                                  }, {
                                    default: _withCtx(() => [
                                      _createVNode(_component_VCardText, { class: "pa-2" }, {
                                        default: _withCtx(() => [
                                          _createVNode(_component_VCronVuetify, {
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
                                : _createCommentVNode("", true)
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
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[53] || (_cache[53] = [
                        _createTextVNode("扫描与清理", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_VRow, { dense: "" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSelect, {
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
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.delete_loser_torrent,
                                  "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((form.value.delete_loser_torrent) = $event)),
                                  label: "清理淘汰版本源文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "3"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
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
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, { cols: "12" }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.clean_orphan_nfo,
                                  "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((form.value.clean_orphan_nfo) = $event)),
                                  label: "扫描时删除没有对应视频的冗余 NFO",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[54] || (_cache[54] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, [
                                  _createTextVNode(" 同一部电影换版本后，旧版本的 NFO 常留在目录里，例如目录中已有 "),
                                  _createElementVNode("code", null, "下水道 (1957).mkv"),
                                  _createTextVNode("，旁边还躺着 "),
                                  _createElementVNode("code", null, "下水道 (1957) 1080p PCM.nfo"),
                                  _createTextVNode("。 这类文件已经不对应任何视频，却会让按文件名识别版本的插件误以为存在第二个版本， 从而出现“重复”误报。"),
                                  _createElementVNode("br"),
                                  _createTextVNode(" 开启后，每次扫描会检查每个电影目录：以正片文件名为基准，把“去掉 1080p/2160p、H.265、 DTSHD-MA、TrueHD、Atmos 等规格后缀后与正片同名”的多余 NFO 视为残留并删除。"),
                                  _createElementVNode("br"),
                                  _createTextVNode(" 保护规则：与正片同名的 NFO 始终保留；目录里没有任何正片、或只有原盘结构时不做处理； 无关的 NFO（片名不同）不会被删除；字幕与图片一律不动。"),
                                  _createElementVNode("br"),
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
                _createVNode(_component_VCard, {
                  variant: "tonal",
                  class: "mt-3"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCardTitle, { class: "text-subtitle-1" }, {
                      default: _withCtx(() => [...(_cache[55] || (_cache[55] = [
                        _createTextVNode("实时监控与自动执行", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_VRow, null, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.realtime,
                                  "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((form.value.realtime) = $event)),
                                  label: "实时监控新入库电影",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[56] || (_cache[56] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 开启后 MoviePilot 整理入库完成会立即检查该电影目录是否同时存在原盘（含 ISO 镜像）与单文件， 并每分钟扫描映射组目录中刚有写入变化的电影目录兜底；只检查单个目录，不会触发全库扫描。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [...(_cache[57] || (_cache[57] = [
                                _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 监控到重复后通知沿用「扫描完成」与「自动/手动整理完成」模板； 刚写入或有转封装中间文件的目录会等稳定后再判断，避免误判。 ", -1)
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
const SettingsPane = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-6a50a7c7"]]);

export { SettingsPane as S, _export_sfc as _, reviewConvert as a, reviewSkip as b, clean as c, reviewChoose as d, loadPageData as l, rescan as r, setApi as s };
