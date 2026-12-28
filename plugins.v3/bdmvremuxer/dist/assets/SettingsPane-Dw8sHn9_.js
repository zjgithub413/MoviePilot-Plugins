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
 * 优先使用宿主注入的 api 客户端（自动带登录态）；宿主未注入时直接同源请求插件接口。
 * 插件接口在后端使用「软鉴权」（allow_anonymous），拿不到身份也会返回 200，
 * 因此这里不携带任何凭据，也绝不主动制造 401（宿主前端收到 401 会清登录态并踢回登录页）。
 */

const PLUGIN_ID = 'BDmvRemuxer';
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
 * 生成插件 API 的基地址，兼容反向代理的子路径部署。
 *
 * @returns {string} 例如 /api/v1/plugin/BDmvRemuxer
 */
function apiBase() {
  const marker = '#/';
  const hashIndex = window.location.pathname.indexOf(marker);
  const prefix = hashIndex >= 0 ? window.location.pathname.slice(0, hashIndex) : window.location.pathname;
  const base = prefix.endsWith('/') ? prefix : `${prefix}/`;
  return `${base}api/v1/plugin/${PLUGIN_ID}`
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
 * @param {string} path 插件内路径
 * @param {string} method 请求方法
 * @param {object} body 请求体
 * @returns {Promise<any>} 响应数据
 */
async function callPlugin(path, method = 'GET', body) {
  const relative = String(path).replace(/^\/+/, '');
  if (injectedApi) {
    try {
      if (method === 'GET') return unwrap(await injectedApi.get(`plugin/${PLUGIN_ID}/${relative}`))
      return unwrap(await injectedApi.post(`plugin/${PLUGIN_ID}/${relative}`, body || {}))
    } catch (err) {
      const message = String(err && err.message ? err.message : err);
      if (!/401|403|404|not a function|undefined/i.test(message)) throw err
    }
  }
  const url = `${apiBase()}/${relative}`;
  const init = { method, credentials: 'same-origin', headers: { Accept: 'application/json' } };
  if (body !== undefined && body !== null && method !== 'GET') {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  const response = await fetch(url, init);
  if (response.status === 401 || response.status === 403) {
    throw new Error('插件接口拒绝了请求（鉴权未通过），请检查 MoviePilot 的插件路由配置。')
  }
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return unwrap(await response.json())
}

/**
 * 读取媒体库目录与下载目录下拉选项。
 *
 * @returns {Promise<object>} { libraries, download_dirs }
 */
function loadOptions() {
  return callPlugin('options')
}

/**
 * 读取侧栏页面数据。
 *
 * @returns {Promise<object>} 报告、待整理与历史
 */
function loadPageData() {
  return callPlugin('page_data')
}

/**
 * 提交扫描任务。
 *
 * @returns {Promise<object>} 提交结果
 */
function scan() {
  return callPlugin('scan', 'POST', {})
}

/**
 * 提交手动整理任务。
 *
 * @param {string[]|null} ids 指定任务，为空时整理全部待处理
 * @param {object|null} choices 逐项选择 {任务标识: {playlist, audio_tracks, subtitle_tracks}}
 * @returns {Promise<object>} 提交结果
 */
function processItems(ids, choices) {
  const body = {};
  if (ids) body.ids = ids;
  if (choices && Object.keys(choices).length) body.choices = choices;
  return callPlugin('process', 'POST', body)
}

/**
 * 停止当前影片的整理。
 *
 * @returns {Promise<object>} 提交结果
 */
function stopCurrentTask() {
  return callPlugin('stop-current', 'POST', {})
}

/**
 * 停止全部整理任务。
 *
 * @returns {Promise<object>} 提交结果
 */
function stopAllTasks() {
  return callPlugin('stop-all', 'POST', {})
}

/**
 * 读取原盘预览：候选播放列表、音轨与字幕。
 *
 * @param {string} id 任务标识
 * @param {object} options 可选参数 {playlist, audio_tracks, subtitle_track}
 * @returns {Promise<object>} 预览数据
 */
function loadPreview(id, options) {
  return callPlugin('preview', 'POST', Object.assign({ id }, options || {}))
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
 * @returns {Promise<object>} 状态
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
function installMkvToolnix(mode) {
  return callPlugin('mkvtoolnix_install', 'POST', { mode })
}

/**
 * 卸载 MKVToolNix（删除安装目录里的可执行文件与库）。
 *
 * @returns {Promise<object>} 卸载结果
 */
function uninstallMkvToolnix() {
  return callPlugin('mkvtoolnix_uninstall', 'POST', {})
}

/**
 * 检测容器挂载 ISO 所需的能力。
 *
 * @returns {Promise<object>} 能力检测结果
 */
function loadMountCapability() {
  return callPlugin('mount_capability')
}

/**
 * 把失败记录恢复为未整理。
 *
 * @param {object} payload { ids, match, all }
 * @returns {Promise<object>} 恢复结果
 */
function resetFailed(payload) {
  return callPlugin('reset-failed', 'POST', payload || {})
}

/**
 * 依据执行历史恢复已完成任务记录。
 *
 * @returns {Promise<object>} 恢复结果
 */
function restoreDone() {
  return callPlugin('restore-done', 'POST', {})
}

/**
 * 强制重新检测已完成任务的成品信息。
 *
 * @returns {Promise<object>} 结果
 */
function recheckOutput() {
  return callPlugin('recheck-output', 'POST', {})
}

/**
 * 强制重新检测待整理任务的原盘动态范围。
 *
 * @returns {Promise<object>} 结果
 */
function recheckVideo() {
  return callPlugin('recheck-video', 'POST', {})
}

/**
 * 试算某部影片的订阅优先级（只读）。
 *
 * @param {object} payload { id, mode }
 * @returns {Promise<object>} 试算结果
 */
function lockCheck(payload) {
  return callPlugin('lock_check', 'POST', payload || {})
}

/**
 * 对指定影片执行一次订阅优先级锁定。
 *
 * @param {object} payload { id, mode }
 * @returns {Promise<object>} 处理结果
 */
function lockApply(payload) {
  return callPlugin('lock_apply', 'POST', payload || {})
}

const {createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createBlock:_createBlock} = await importShared('vue');


const _hoisted_1 = { class: "pane" };
const _hoisted_2 = { class: "pane-head" };
const _hoisted_3 = {
  key: 0,
  class: "pane-actions"
};
const _hoisted_4 = {
  key: 1,
  class: "loading"
};
const _hoisted_5 = { class: "cron-wrap" };
const _hoisted_6 = { class: "text-caption mb-2" };
const _hoisted_7 = { class: "mt-1 text-medium-emphasis" };
const _hoisted_8 = {
  key: 0,
  class: "text-medium-emphasis mkv-path"
};
const _hoisted_9 = {
  class: "d-flex flex-wrap align-center mb-2",
  style: {"gap":"8px"}
};
const _hoisted_10 = { class: "text-caption text-medium-emphasis" };
const _hoisted_11 = { class: "font-weight-medium mb-1" };
const _hoisted_12 = { class: "cap-snippet" };

const {computed,onMounted,ref,watch} = await importShared('vue');


const _sfc_main = {
  __name: 'SettingsPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
  // 弹窗场景（「我的插件-设置」）由外层顶部栏提供保存/关闭按钮，这里隐藏自带的动作按钮
  hideActions: { type: Boolean, default: false },
},
  emits: ['notify', 'notify-error'],
  setup(__props, { expose: __expose, emit: __emit }) {

const props = __props;

const emit = __emit;

const tab = ref('basic');
const loading = ref(true);
const saving = ref(false);

const libraries = ref([]);
const downloadDirs = ref([]);
const loadError = ref('');
const cronOpen = ref(false);

// 挂载能力检测（ISO 扫描需要 CAP_SYS_ADMIN 与 /dev/loop*）
const mountCapability = ref(null);
const capabilityLoading = ref(false);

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
const mkvtoolnix = ref({ available: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '' });
const mkvtoolnixLoading = ref(false);
const mkvtoolnixMessage = ref('');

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

// 卸载 MKVToolNix：只删安装目录里装的可执行文件与 lib/，不动离线安装包
async function doUninstallMkvToolnix() {
  mkvtoolnixLoading.value = true;
  mkvtoolnixMessage.value = '正在卸载 MKVToolNix…';
  try {
    const data = await uninstallMkvToolnix();
    if (data && data.status) mkvtoolnix.value = data.status;
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '已卸载';
    await refreshMkvToolnix();
  } catch (err) {
    mkvtoolnixMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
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

const form = ref(cloneConfig(defaults));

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

const libraryValues = computed(() => (form.value.libraries || []).map(item => item.name));
const downloadValues = computed(() => (form.value.download_paths || []).map(item => item.name));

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
 * 用宿主已保存配置重建表单。
 * @param {object} source 配置
 */
function resetForm(source) {
  form.value = Object.assign(cloneConfig(defaults), cloneConfig(source));
  if (!Array.isArray(form.value.libraries)) form.value.libraries = [];
  if (!Array.isArray(form.value.download_paths)) form.value.download_paths = [];
}

onMounted(() => {
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api);
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  refreshMkvToolnix();
  loadConfigFromServer();
  fetchOptions();
});

// 「我的插件-设置」弹窗的顶部栏通过 ref 调用保存，与页头保存按钮走同一段逻辑
__expose({ save: saveAll, saving });


return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_tab = _resolveComponent("v-tab");
  const _component_v_tabs = _resolveComponent("v-tabs");
  const _component_v_divider = _resolveComponent("v-divider");
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VCronVuetify = _resolveComponent("VCronVuetify");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VExpandTransition = _resolveComponent("VExpandTransition");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VCardSubtitle = _resolveComponent("VCardSubtitle");
  const _component_VChip = _resolveComponent("VChip");
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VExpansionPanelTitle = _resolveComponent("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent("VExpansionPanels");
  const _component_VWindowItem = _resolveComponent("VWindowItem");
  const _component_VWindow = _resolveComponent("VWindow");

  return (_openBlock(), _createElementBlock("section", _hoisted_1, [
    _createElementVNode("div", _hoisted_2, [
      _cache[29] || (_cache[29] = _createElementVNode("div", null, [
        _createElementVNode("h2", null, "设置"),
        _createElementVNode("p", null, "基本开关、媒体目录与媒体扫描；所有字段与「我的插件-设置」共用同一份配置")
      ], -1)),
      (!__props.hideActions)
        ? (_openBlock(), _createElementBlock("div", _hoisted_3, [
            _createVNode(_component_v_btn, {
              color: "success",
              variant: "flat",
              "prepend-icon": "mdi-content-save",
              loading: saving.value,
              onClick: saveAll
            }, {
              default: _withCtx(() => [...(_cache[28] || (_cache[28] = [
                _createTextVNode("保存", -1)
              ]))]),
              _: 1
            }, 8, ["loading"])
          ]))
        : _createCommentVNode("", true)
    ]),
    (loadError.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 0,
          type: "warning",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(loadError.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    _createVNode(_component_v_tabs, {
      modelValue: tab.value,
      "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
      density: "compact",
      "show-arrows": ""
    }, {
      default: _withCtx(() => [
        _createVNode(_component_v_tab, { value: "basic" }, {
          default: _withCtx(() => [...(_cache[30] || (_cache[30] = [
            _createTextVNode("基本", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_tab, { value: "library" }, {
          default: _withCtx(() => [...(_cache[31] || (_cache[31] = [
            _createTextVNode("媒体目录", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_tab, { value: "scan" }, {
          default: _withCtx(() => [...(_cache[32] || (_cache[32] = [
            _createTextVNode("媒体扫描", -1)
          ]))]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"]),
    _createVNode(_component_v_divider),
    (loading.value)
      ? (_openBlock(), _createElementBlock("div", _hoisted_4, "加载中…"))
      : (_openBlock(), _createBlock(_component_VWindow, {
          key: 2,
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[27] || (_cache[27] = $event => ((tab).value = $event)),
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
                      default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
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
                                _createElementVNode("div", _hoisted_5, [
                                  _createVNode(_component_VTextField, {
                                    "model-value": form.value.cron,
                                    label: "检查周期",
                                    readonly: "",
                                    density: "comfortable",
                                    "hide-details": "",
                                    "append-inner-icon": "mdi-clock-outline",
                                    "onClick:control": _cache[4] || (_cache[4] = $event => (cronOpen.value = !cronOpen.value)),
                                    "onClick:appendInner": _cache[5] || (_cache[5] = $event => (cronOpen.value = !cronOpen.value))
                                  }, null, 8, ["model-value"]),
                                  _createVNode(_component_VExpandTransition, null, {
                                    default: _withCtx(() => [
                                      (cronOpen.value)
                                        ? (_openBlock(), _createBlock(_component_VCard, {
                                            key: 0,
                                            variant: "tonal",
                                            class: "mt-2 cron-panel"
                                          }, {
                                            default: _withCtx(() => [
                                              _createVNode(_component_VCardText, { class: "pa-2" }, {
                                                default: _withCtx(() => [
                                                  _createVNode(_component_VCronVuetify, {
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
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSelect, {
                                  modelValue: form.value.process_mode,
                                  "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.process_mode) = $event)),
                                  label: "整理模式",
                                  items: modeItems,
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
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
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.use_tmdb_poster,
                                  "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.use_tmdb_poster) = $event)),
                                  label: "本地找不到海报时从 TMDB 取海报",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[34] || (_cache[34] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 复用 MoviePilot 已配置的 TMDB：媒体目录里没有 poster.jpg / folder.jpg / cover.jpg 等本地海报时， 按片名与年份查询 TMDB，把海报下载到插件缓存目录后显示在海报墙上 ", -1))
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
                      default: _withCtx(() => [...(_cache[35] || (_cache[35] = [
                        _createTextVNode("转封装参数", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardSubtitle, { class: "text-caption" }, {
                      default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                        _createTextVNode(" 以下参数在自动整理时生效；预览里手动选定的音轨、字幕优先于这里的设置。 ", -1)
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
                                _createVNode(_component_VTextField, {
                                  modelValue: form.value.ffmpeg_path,
                                  "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((form.value.ffmpeg_path) = $event)),
                                  label: "ffmpeg 路径",
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[37] || (_cache[37] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 调用 ffmpeg 的程序名或完整路径。容器自带 ffmpeg，保持默认 ffmpeg 即可； 换成自定义镜像后找不到命令时，可填写绝对路径。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VTextField, {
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
                                _cache[38] || (_cache[38] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 单部电影的超时上限，范围 1 到 48 小时。超时即终止该部并记为失败，不会留下半成品文件。 转封装是流复制、不重新编码，一般几十分钟内完成；超大原盘或慢速网络存储才需要调大。 ", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSelect, {
                                  modelValue: form.value.audio_mode,
                                  "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((form.value.audio_mode) = $event)),
                                  label: "自动整理音轨保留",
                                  items: audioModeOptions,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[39] || (_cache[39] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 自动整理时保留哪些音轨。全部音轨最稳妥；只留第一条体积最小； 保留主音轨会优先选无损格式（TrueHD、DTS-HD MA、LPCM）中声道最多的一条。 也可以在预览中逐条点选需要的音轨，预览的选择优先于这里。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.keep_disc_subtitles,
                                  "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((form.value.keep_disc_subtitles) = $event)),
                                  label: "保留原盘字幕",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[40] || (_cache[40] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 关闭后输出的 MKV 不含原盘字幕，适合统一使用外挂字幕。 原盘字幕多为图形字幕（PGS），无法转成文本字幕，只能原样搬进 MKV。 ", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSelect, {
                                  modelValue: form.value.track_index,
                                  "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((form.value.track_index) = $event)),
                                  modelModifiers: { number: true },
                                  label: "自动整理字幕轨保留",
                                  items: subtitleTrackOptions,
                                  disabled: !form.value.keep_disc_subtitles,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[41] || (_cache[41] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 自动整理时保留哪条字幕轨。不确定哪条是中文时选全部字幕，播放器里再切换； 也可以在预览中逐条点选需要的字幕，预览的选择优先于这里。 ", -1))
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
                      default: _withCtx(() => [...(_cache[42] || (_cache[42] = [
                        _createTextVNode("转封装完成后的订阅优先级处理", -1)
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
                                _createVNode(_component_VSelect, {
                                  modelValue: form.value.subscribe_priority_mode,
                                  "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((form.value.subscribe_priority_mode) = $event)),
                                  label: "转封装完成后的订阅优先级处理",
                                  items: priorityModeItems,
                                  density: "compact",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _cache[43] || (_cache[43] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 只作用于已存在且开启洗版的电影订阅；没有订阅或未开启洗版的不会处理。 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [...(_cache[44] || (_cache[44] = [
                                _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, [
                                  _createElementVNode("div", null, [
                                    _createElementVNode("strong", null, "赋分 +1 档"),
                                    _createTextVNode("：按规则组向上找最近的一档 REMUX（通常 +1 分），能被更高档位继续洗版，不会被低优先组洗掉。")
                                  ]),
                                  _createElementVNode("div", { class: "mt-1" }, [
                                    _createElementVNode("strong", null, "直接赋分 100"),
                                    _createTextVNode("：标记为已完成，MoviePilot 不再为它洗版；以后即使出现更高版本也不会自动替换。")
                                  ]),
                                  _createElementVNode("div", { class: "mt-1" }, "原盘无有效分数时，按成品分辨率取该分辨率下最低的 REMUX 档；该分辨率没有 REMUX 档（如 720P/480P）则跳过。")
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
                        _cache[46] || (_cache[46] = _createElementVNode("span", { class: "me-auto" }, "MKVToolNix", -1)),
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
                              default: _withCtx(() => [...(_cache[45] || (_cache[45] = [
                                _createTextVNode("使用 ffmpeg", -1)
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
                      ? (_openBlock(), _createBlock(_component_VCardText, {
                          key: 0,
                          class: "text-caption text-medium-emphasis"
                        }, {
                          default: _withCtx(() => [...(_cache[47] || (_cache[47] = [
                            _createTextVNode(" 未启用时全程只用 ffmpeg 转封装：普通蓝光与 HDR10 不受影响； ", -1),
                            _createElementVNode("strong", null, "双层杜比视界会退化为 HDR10", -1),
                            _createTextVNode("，DVD 分卷的字幕也可能丢失。 需要这两项能力时再打开此开关。 ", -1)
                          ]))]),
                          _: 1
                        }))
                      : (_openBlock(), _createBlock(_component_VCardText, { key: 1 }, {
                          default: _withCtx(() => [
                            _createElementVNode("div", _hoisted_6, [
                              _cache[48] || (_cache[48] = _createElementVNode("div", { class: "font-weight-medium mb-1" }, "作用（不装也能用，但两项能力会受影响）", -1)),
                              _cache[49] || (_cache[49] = _createElementVNode("div", null, [
                                _createTextVNode("· "),
                                _createElementVNode("strong", null, "双层杜比视界（Profile 7）"),
                                _createTextVNode("：ffmpeg 流复制会丢弃增强层，只有 mkvmerge 能合并 RPU。缺失时成品会退化成 HDR10。")
                              ], -1)),
                              _cache[50] || (_cache[50] = _createElementVNode("div", null, [
                                _createTextVNode("· "),
                                _createElementVNode("strong", null, "DVD 分卷拼接的字幕保留"),
                                _createTextVNode("：需要 mkvextract 导出占位字幕轨。缺失时 DVD 字幕可能丢失。")
                              ], -1)),
                              _createElementVNode("div", _hoisted_7, " 当前：" + _toDisplayString(mkvtoolnix.value.version || '未安装'), 1),
                              (mkvtoolnix.value.mkvmerge)
                                ? (_openBlock(), _createElementBlock("div", _hoisted_8, _toDisplayString(mkvtoolnix.value.mkvmerge), 1))
                                : _createCommentVNode("", true)
                            ]),
                            _createVNode(_component_VTextField, {
                              modelValue: form.value.mkvtoolnix_dir,
                              "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((form.value.mkvtoolnix_dir) = $event)),
                              label: "MKVToolNix 安装目录",
                              density: "compact",
                              "hide-details": "",
                              class: "mb-1",
                              placeholder: "/config/tools/mkvtoolnix",
                              onBlur: refreshMkvToolnix
                            }, null, 8, ["modelValue"]),
                            _cache[59] || (_cache[59] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mb-2" }, [
                              _createTextVNode(" 默认 "),
                              _createElementVNode("code", null, "/config/tools/mkvtoolnix"),
                              _createTextVNode("（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别。 在线安装与离线解包都会装到这里。 ")
                            ], -1)),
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
                            _createElementVNode("div", _hoisted_9, [
                              (mkvtoolnix.value.x86_64)
                                ? (_openBlock(), _createBlock(_component_VBtn, {
                                    key: 0,
                                    size: "small",
                                    color: "primary",
                                    variant: "flat",
                                    "prepend-icon": "mdi-download",
                                    loading: mkvtoolnixLoading.value,
                                    onClick: _cache[17] || (_cache[17] = $event => (doInstallMkvToolnix('online')))
                                  }, {
                                    default: _withCtx(() => [...(_cache[51] || (_cache[51] = [
                                      _createTextVNode(" 在线安装 ", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["loading"]))
                                : _createCommentVNode("", true),
                              _createVNode(_component_VBtn, {
                                size: "small",
                                variant: "tonal",
                                "prepend-icon": "mdi-package-variant",
                                loading: mkvtoolnixLoading.value,
                                onClick: _cache[18] || (_cache[18] = $event => (doInstallMkvToolnix('offline')))
                              }, {
                                default: _withCtx(() => [...(_cache[52] || (_cache[52] = [
                                  _createTextVNode(" 从安装目录解包安装 ", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode(_component_VBtn, {
                                size: "small",
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                onClick: refreshMkvToolnix
                              }, {
                                default: _withCtx(() => [...(_cache[53] || (_cache[53] = [
                                  _createTextVNode(" 刷新状态 ", -1)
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
                                default: _withCtx(() => [...(_cache[54] || (_cache[54] = [
                                  _createTextVNode(" 卸载 ", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"]),
                              _createElementVNode("span", _hoisted_10, "架构：" + _toDisplayString(mkvtoolnix.value.arch || '未知'), 1)
                            ]),
                            _createVNode(_component_VExpansionPanels, {
                              variant: "accordion",
                              flat: ""
                            }, {
                              default: _withCtx(() => [
                                (mkvtoolnix.value.x86_64)
                                  ? (_openBlock(), _createBlock(_component_VExpansionPanel, { key: 0 }, {
                                      default: _withCtx(() => [
                                        _createVNode(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                          default: _withCtx(() => [...(_cache[55] || (_cache[55] = [
                                            _createTextVNode("在线安装（仅 x86_64）", -1)
                                          ]))]),
                                          _: 1
                                        }),
                                        _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                          default: _withCtx(() => [...(_cache[56] || (_cache[56] = [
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
                                      default: _withCtx(() => [...(_cache[57] || (_cache[57] = [
                                        _createTextVNode("离线安装（x86_64 / ARM 通用）", -1)
                                      ]))]),
                                      _: 1
                                    }),
                                    _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                      default: _withCtx(() => [...(_cache[58] || (_cache[58] = [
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
            _createVNode(_component_VWindowItem, { value: "library" }, {
              default: _withCtx(() => [
                (loadError.value)
                  ? (_openBlock(), _createBlock(_component_VAlert, {
                      key: 0,
                      type: "warning",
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
                      default: _withCtx(() => [...(_cache[60] || (_cache[60] = [
                        _createTextVNode("扫描范围", -1)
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
                                _createVNode(_component_VSelect, {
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
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSelect, {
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
                        _cache[61] || (_cache[61] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-2" }, " 目录选项来自“设定-目录”中的本地目录；只处理含 BDMV/PLAYLIST 的蓝光原盘目录。 ", -1))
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
                      default: _withCtx(() => [...(_cache[62] || (_cache[62] = [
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
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.clean_library,
                                  "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((form.value.clean_library) = $event)),
                                  label: "清理媒体库BDMV文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[63] || (_cache[63] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后删除媒体库原盘目录中的 BDMV/CERTIFICATE 等原盘文件", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.clean_download,
                                  "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((form.value.clean_download) = $event)),
                                  label: "清理下载目录BDMV文件",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[64] || (_cache[64] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "同时处理下载目录中的原盘；关闭时下载目录中的原盘保持不动", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.scan_iso,
                                  "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((form.value.scan_iso) = $event)),
                                  label: "扫描 ISO 蓝光镜像（.iso）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[65] || (_cache[65] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, " 扫描媒体库与下载目录中的 .iso 镜像，挂载后按 BDMV 原盘转封装；需要容器可挂载 loop 镜像（CAP_SYS_ADMIN 与可见的 /dev/loop*） ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [...(_cache[66] || (_cache[66] = [
                                _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 镜像清理与 BDMV 目录清理相互独立，按设置分别执行；关闭时只卸载挂载点，镜像文件保留 ", -1)
                              ]))]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        (form.value.scan_iso && mountCapability.value && !mountCapability.value.ok)
                          ? (_openBlock(), _createBlock(_component_VAlert, {
                              key: 0,
                              type: "warning",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-2"
                            }, {
                              default: _withCtx(() => [
                                _createElementVNode("div", _hoisted_11, "当前容器无法挂载 ISO：" + _toDisplayString(mountCapability.value.problems.join('、')), 1),
                                _cache[68] || (_cache[68] = _createElementVNode("div", { class: "text-caption" }, " 插件无法自行提升权限（这是容器的安全边界），需要修改容器配置后重建容器。docker-compose 在服务下加入： ", -1)),
                                _createElementVNode("pre", _hoisted_12, _toDisplayString(mountCapability.value.compose_snippet), 1),
                                _cache[69] || (_cache[69] = _createElementVNode("div", { class: "text-caption" }, [
                                  _createTextVNode(" 或改用 "),
                                  _createElementVNode("code", null, "privileged: true"),
                                  _createTextVNode("。改完执行 "),
                                  _createElementVNode("code", null, "docker compose up -d"),
                                  _createTextVNode("。 在此之前，ISO 会被跳过，BDMV 目录不受影响。 ")
                                ], -1)),
                                _createVNode(_component_VBtn, {
                                  size: "x-small",
                                  variant: "text",
                                  class: "mt-1",
                                  loading: capabilityLoading.value,
                                  onClick: refreshCapability
                                }, {
                                  default: _withCtx(() => [...(_cache[67] || (_cache[67] = [
                                    _createTextVNode(" 重新检测 ", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["loading"])
                              ]),
                              _: 1
                            }))
                          : (form.value.scan_iso && mountCapability.value && mountCapability.value.ok)
                            ? (_openBlock(), _createBlock(_component_VAlert, {
                                key: 1,
                                type: "success",
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2"
                              }, {
                                default: _withCtx(() => [
                                  _createTextVNode(" 挂载能力正常，可见 loop 设备 " + _toDisplayString(mountCapability.value.loop_count) + " 个，ISO 镜像可以正常处理。 ", 1)
                                ]),
                                _: 1
                              }))
                            : (form.value.scan_iso && capabilityLoading.value)
                              ? (_openBlock(), _createBlock(_component_VAlert, {
                                  key: 2,
                                  type: "info",
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mt-2"
                                }, {
                                  default: _withCtx(() => [...(_cache[70] || (_cache[70] = [
                                    _createTextVNode(" 正在检测容器挂载能力… ", -1)
                                  ]))]),
                                  _: 1
                                }))
                              : _createCommentVNode("", true),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.clean_library_iso,
                                  "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((form.value.clean_library_iso) = $event)),
                                  label: "清理媒体库ISO镜像（转封装后删除 .iso）",
                                  "hide-details": "",
                                  class: "mt-1",
                                  disabled: !form.value.scan_iso
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[71] || (_cache[71] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后卸载并删除媒体库中的 .iso 镜像；与“清理媒体库BDMV文件”互不影响", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.clean_iso,
                                  "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((form.value.clean_iso) = $event)),
                                  label: "清理下载目录ISO镜像（转封装后删除 .iso）",
                                  "hide-details": "",
                                  class: "mt-1",
                                  disabled: !form.value.scan_iso
                                }, null, 8, ["modelValue", "disabled"]),
                                _cache[72] || (_cache[72] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "转封装成功后卸载并删除下载目录中的 .iso 镜像；与“清理下载目录BDMV文件”互不影响", -1))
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
                      default: _withCtx(() => [...(_cache[73] || (_cache[73] = [
                        _createTextVNode("发现与自动整理", -1)
                      ]))]),
                      _: 1
                    }),
                    _createVNode(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.watch_library,
                                  "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((form.value.watch_library) = $event)),
                                  label: "实时监控媒体库目录（发现新原盘立即加入待整理）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[74] || (_cache[74] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, " 按下面的间隔扫描「扫描范围」勾选的目录，只要出现新的蓝光原盘（BDMV 目录）或 ISO 镜像， 就立即加入待整理。覆盖手动拷贝、其它工具写入等所有途径，不需要经过 MoviePilot 整理 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VTextField, {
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
                                _cache[75] || (_cache[75] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "1 至 120 分钟，默认 5 分钟；启用时首次运行只建立基线，不会把已有原盘重复入队", -1))
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }),
                        _createVNode(_component_VRow, { class: "mt-2" }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VSwitch, {
                                  modelValue: form.value.auto_enqueue,
                                  "onUpdate:modelValue": _cache[26] || (_cache[26] = $event => ((form.value.auto_enqueue) = $event)),
                                  label: "入库即整理（新原盘入库后自动加入待整理）",
                                  "hide-details": "",
                                  class: "mt-1"
                                }, null, 8, ["modelValue"]),
                                _cache[76] || (_cache[76] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, " 开启后，MoviePilot 每次整理入库完成都会检查落点：若是蓝光原盘（BDMV 目录）或 ISO 镜像， 立即加入待整理；自动模式下会紧接着开始转封装。普通单文件入库直接忽略 ", -1))
                              ]),
                              _: 1
                            }),
                            _createVNode(_component_VCol, {
                              cols: "12",
                              md: "6"
                            }, {
                              default: _withCtx(() => [...(_cache[77] || (_cache[77] = [
                                _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " 只处理上面「扫描范围」里勾选的目录内的入库；未勾选任何目录时，按扫描默认规则只覆盖本地电影/电视剧媒体库。 其它库（如音乐视频库）的原盘不会被接管。清理仍按上面的原盘清理开关执行。 ", -1)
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
        }, 8, ["modelValue"]))
  ]))
}
}

};
const SettingsPane = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-24689c39"]]);

export { SettingsPane as S, _export_sfc as _, resetFailed as a, recheckOutput as b, restoreDone as c, lockCheck as d, lockApply as e, loadPageData as f, stopAllTasks as g, stopCurrentTask as h, scan as i, loadPreview as l, processItems as p, recheckVideo as r, setApi as s };
