import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

/**
 * 插件前端 API 封装。
 *
 * 插件接口由后端「软鉴权」保护：拿不到宿主身份也不返回 401，而是以 200 返回内存快照。
 * 所以前端不需要任何凭据，也不需要 API 密钥——直接同源请求即可。
 *
 * 唯一要注意的是绝不能主动制造 401：宿主前端有全局 401 拦截器，收到 401 会清掉登录态
 * 并把用户踢回登录页。这里把 401/403 统一翻译成插件内的普通错误。
 */

const PLUGIN_ID = 'SubtitleGapFiller';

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
 * 规整返回值：插件接口直接返回业务对象，宿主代理接口才带 {success,data}。
 *
 * @param {any} payload 响应
 * @returns {any} 业务数据
 */
function unwrap(payload) {
  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (payload.success === false) throw new Error(payload.message || '接口返回失败')
    return payload.data !== undefined ? payload.data : payload
  }
  return payload
}

/**
 * 读取响应；401/403 转成插件内错误，不向宿主暴露。
 *
 * @param {Response} response 响应
 * @returns {Promise<any>} 解析结果
 */
async function readResponse(response) {
  if (response.status === 401 || response.status === 403) {
    throw new Error('插件接口拒绝了请求（鉴权未通过），请检查 MoviePilot 的插件路由配置。')
  }
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return unwrap(await response.json())
}

/**
 * 调用插件接口。
 *
 * @param {string} path 插件内路径
 * @param {string} method 请求方法
 * @param {object|Array} body 请求体
 * @returns {Promise<any>} 响应
 */
async function callPlugin(path, method = 'GET', body) {
  const relative = String(path).replace(/^\/+/, '');
  if (injectedApi) {
    try {
      const target = `plugin/${PLUGIN_ID}/${relative}`;
      if (method === 'GET') return unwrap(await injectedApi.get(target))
      return unwrap(await injectedApi.post(target, body || {}))
    } catch (err) {
      const message = String((err && err.message) || '');
      if (!/401|403|404|not a function|undefined/i.test(message)) throw err
    }
  }
  const init = { method, credentials: 'include', headers: { Accept: 'application/json' } };
  if (body !== undefined && body !== null) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  return readResponse(await fetch(`/api/v1/plugin/${PLUGIN_ID}/${relative}`, init))
}
const getBootstrap = (path) => callPlugin(`bootstrap${''}`);
const getOverview = () => callPlugin('overview');
const getMedia = (params) => callPlugin(`media?${new URLSearchParams(params || {}).toString()}`);
const getMediaDetail = (key) => callPlugin(`media_detail?key=${encodeURIComponent(key)}`);
const getQueue = () => callPlugin('queue');
const getConfig = () => callPlugin('config');
const saveConfig = (config) => callPlugin('config', 'POST', config);
const getOptions = () => callPlugin('options');
// mode 与 path 走查询参数：宿主注入的 api 客户端在 POST 时请求体可能被中间件消费，
// 只放 body 会读不到，导致 mode 永远回落成 full。
const startScan = (path, mode = 'full') => callPlugin(
  `scan?path=${encodeURIComponent('')}&mode=${encodeURIComponent(mode)}`,
  'POST',
  {});
const startFill = (payload) => callPlugin('fill', 'POST', payload || {});
const stopTask = () => callPlugin('stop', 'POST', {});
const testProvider = (provider) => callPlugin('test_provider', 'POST', { provider });
const fixTimeline = (payload) => callPlugin('fix_timeline', 'POST', payload || {});
const getTimelineStatus = () => callPlugin('timeline_status');
// 调轴第三方依赖（pysubs2 / webrtcvad-wheels / numpy）：状态、安装、卸载
const getTimelibStatus = () => callPlugin('timelib_status');
const getSevenZipStatus = () => callPlugin('sevenzip_status');

const queueAction = (payload) => callPlugin('queue_action', 'POST', payload || {});
const queueTask = (path) => callPlugin('queue_task?path=' + encodeURIComponent(path));

const {createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createBlock:_createBlock,normalizeClass:_normalizeClass,vShow:_vShow,withDirectives:_withDirectives,Fragment:_Fragment,renderList:_renderList} = await importShared('vue');


const _hoisted_1 = { class: "pane" };
const _hoisted_2 = { class: "pane-head" };
const _hoisted_3 = {
  key: 0,
  class: "pane-actions"
};
const _hoisted_4 = {
  key: 2,
  class: "loading"
};
const _hoisted_5 = { class: "tab-body" };
const _hoisted_6 = { class: "switch-grid" };
const _hoisted_7 = { class: "dry-run-field" };
const _hoisted_8 = { class: "dry-run-hint" };
const _hoisted_9 = { class: "switch-item" };
const _hoisted_10 = { class: "switch-item" };
const _hoisted_11 = {
  key: 0,
  class: "cell-hint mt-2"
};
const _hoisted_12 = { class: "switch-item" };
const _hoisted_13 = { class: "switch-item mt-1" };
const _hoisted_14 = {
  key: 0,
  class: "cell-hint mt-1"
};
const _hoisted_15 = { class: "dep-list mt-3" };
const _hoisted_16 = { class: "dep-row dep-row--head" };
const _hoisted_17 = { class: "dep-actions" };
const _hoisted_18 = { class: "dep-row" };
const _hoisted_19 = { class: "dep-hint" };
const _hoisted_20 = { class: "dep-row" };
const _hoisted_21 = { class: "dep-hint" };
const _hoisted_22 = { class: "cell-hint mt-1" };
const _hoisted_23 = { class: "tool-block" };
const _hoisted_24 = { class: "tool-block__title" };
const _hoisted_25 = { class: "field-cell" };
const _hoisted_26 = { class: "cell-hint" };
const _hoisted_27 = { class: "install-actions" };
const _hoisted_28 = { class: "install-guide mt-2" };
const _hoisted_29 = { class: "install-guide__acc" };
const _hoisted_30 = { class: "install-guide__acc-body" };
const _hoisted_31 = { class: "install-guide__acc" };
const _hoisted_32 = { class: "install-guide__acc-body" };
const _hoisted_33 = { class: "install-guide__list" };
const _hoisted_34 = { class: "tool-block mt-3" };
const _hoisted_35 = { class: "tool-block__title" };
const _hoisted_36 = { class: "field-cell" };
const _hoisted_37 = { class: "cell-hint" };
const _hoisted_38 = { class: "install-actions" };
const _hoisted_39 = { class: "install-guide mt-2" };
const _hoisted_40 = { class: "install-guide__acc" };
const _hoisted_41 = { class: "install-guide__acc-body" };
const _hoisted_42 = { class: "install-guide__acc" };
const _hoisted_43 = { class: "install-guide__acc-body" };
const _hoisted_44 = { class: "switch-item" };
const _hoisted_45 = {
  key: 0,
  class: "switch-item mt-1"
};
const _hoisted_46 = {
  key: 1,
  class: "field-grid two-col mt-2"
};
const _hoisted_47 = { class: "field-cell" };
const _hoisted_48 = { class: "field-cell" };
const _hoisted_49 = { class: "dep-list mt-3" };
const _hoisted_50 = { class: "dep-row dep-row--head" };
const _hoisted_51 = { class: "dep-actions" };
const _hoisted_52 = { class: "dep-row" };
const _hoisted_53 = { class: "dep-hint" };
const _hoisted_54 = { class: "cell-hint mt-1" };
const _hoisted_55 = {
  key: 2,
  class: "field-cell"
};
const _hoisted_56 = { class: "cell-label" };
const _hoisted_57 = { class: "cell-hint" };
const _hoisted_58 = {
  key: 3,
  class: "install-actions"
};
const _hoisted_59 = {
  key: 5,
  class: "switch-hint"
};
const _hoisted_60 = {
  key: 6,
  class: "install-guide"
};
const _hoisted_61 = { class: "install-guide__acc" };
const _hoisted_62 = { class: "install-guide__acc-body" };
const _hoisted_63 = { class: "install-guide__list" };
const _hoisted_64 = { class: "install-guide__acc" };
const _hoisted_65 = { class: "install-guide__acc-body" };
const _hoisted_66 = { class: "install-guide__list" };
const _hoisted_67 = { class: "switch-item" };
const _hoisted_68 = { class: "field-grid three-col mt-2" };
const _hoisted_69 = { class: "field-cell" };
const _hoisted_70 = { class: "field-cell" };
const _hoisted_71 = { class: "field-cell" };
const _hoisted_72 = { class: "field-cell" };
const _hoisted_73 = { class: "dep-list mt-3" };
const _hoisted_74 = { class: "dep-row dep-row--head" };
const _hoisted_75 = { class: "dep-actions" };
const _hoisted_76 = { class: "dep-name" };
const _hoisted_77 = { class: "dep-hint" };
const _hoisted_78 = { class: "cell-hint mt-1" };
const _hoisted_79 = { class: "tool-block mt-3" };
const _hoisted_80 = { class: "tool-block__title" };
const _hoisted_81 = { class: "field-cell" };
const _hoisted_82 = { class: "cell-hint" };
const _hoisted_83 = { class: "install-actions" };
const _hoisted_84 = { class: "install-guide mt-2" };
const _hoisted_85 = { class: "install-guide__acc" };
const _hoisted_86 = { class: "install-guide__acc-body" };
const _hoisted_87 = { class: "install-guide__acc" };
const _hoisted_88 = { class: "install-guide__acc-body" };
const _hoisted_89 = { class: "tool-block mt-3" };
const _hoisted_90 = { class: "tool-block__title" };
const _hoisted_91 = { class: "field-cell" };
const _hoisted_92 = { class: "cell-hint" };
const _hoisted_93 = { class: "install-actions" };
const _hoisted_94 = { class: "install-guide mt-2" };
const _hoisted_95 = { class: "install-guide__acc" };
const _hoisted_96 = { class: "install-guide__acc-body" };
const _hoisted_97 = { class: "install-guide__acc" };
const _hoisted_98 = { class: "install-guide__acc-body" };
const _hoisted_99 = { class: "tool-block mt-3" };
const _hoisted_100 = { class: "tool-block__title" };
const _hoisted_101 = { class: "field-cell" };
const _hoisted_102 = { class: "cell-hint" };
const _hoisted_103 = { class: "install-actions" };
const _hoisted_104 = { class: "install-guide mt-2" };
const _hoisted_105 = { class: "install-guide__acc" };
const _hoisted_106 = { class: "install-guide__acc-body" };
const _hoisted_107 = { class: "install-guide__acc" };
const _hoisted_108 = { class: "install-guide__acc-body" };
const _hoisted_109 = { class: "switch-item" };
const _hoisted_110 = { class: "dep-list mt-3" };
const _hoisted_111 = { class: "dep-row dep-row--head" };
const _hoisted_112 = { class: "dep-actions" };
const _hoisted_113 = { class: "dep-row" };
const _hoisted_114 = { class: "dep-hint" };
const _hoisted_115 = { class: "cell-hint mt-1" };
const _hoisted_116 = {
  key: 0,
  class: "field-cell"
};
const _hoisted_117 = { class: "cell-label" };
const _hoisted_118 = { class: "cell-hint" };
const _hoisted_119 = {
  key: 1,
  class: "install-actions"
};
const _hoisted_120 = {
  key: 0,
  class: "install-actions__hint"
};
const _hoisted_121 = {
  key: 3,
  class: "install-guide"
};
const _hoisted_122 = { class: "install-guide__acc" };
const _hoisted_123 = { class: "install-guide__acc-body" };
const _hoisted_124 = { class: "install-guide__acc" };
const _hoisted_125 = { class: "install-guide__acc-body" };
const _hoisted_126 = { class: "tab-body" };
const _hoisted_127 = {
  key: 0,
  class: "hint"
};
const _hoisted_128 = { class: "path-picker" };
const _hoisted_129 = { class: "path-picker__cell" };
const _hoisted_130 = {
  key: 1,
  class: "path-more"
};
const _hoisted_131 = { class: "path-picker__cell" };
const _hoisted_132 = {
  key: 1,
  class: "path-more"
};
const _hoisted_133 = {
  key: 0,
  class: "other-libs"
};
const _hoisted_134 = { class: "selected-summary" };
const _hoisted_135 = { class: "selected-summary" };
const _hoisted_136 = {
  key: 0,
  class: "exclude-invalid"
};
const _hoisted_137 = { class: "tab-body" };
const _hoisted_138 = { class: "field-grid" };
const _hoisted_139 = { class: "field-cell" };
const _hoisted_140 = { class: "field-cell" };
const _hoisted_141 = { class: "cell-label" };
const _hoisted_142 = { class: "field-cell" };
const _hoisted_143 = { class: "field-cell" };
const _hoisted_144 = { class: "field-cell" };
const _hoisted_145 = { class: "field-cell" };
const _hoisted_146 = { class: "switch-grid mt-2" };
const _hoisted_147 = { class: "switch-item" };
const _hoisted_148 = { class: "switch-item" };
const _hoisted_149 = { class: "switch-item" };
const _hoisted_150 = { class: "switch-item" };
const _hoisted_151 = { class: "switch-item" };
const _hoisted_152 = { class: "switch-item" };
const _hoisted_153 = { class: "switch-item" };
const _hoisted_154 = { class: "switch-item" };
const _hoisted_155 = { class: "field-grid mt-2" };
const _hoisted_156 = { class: "field-cell" };
const _hoisted_157 = { class: "cell-hint" };
const _hoisted_158 = { class: "field-cell" };
const _hoisted_159 = { class: "field-cell" };
const _hoisted_160 = { class: "field-cell" };
const _hoisted_161 = { class: "field-cell" };
const _hoisted_162 = { class: "field-cell" };
const _hoisted_163 = { class: "field-cell" };
const _hoisted_164 = { class: "field-cell" };
const _hoisted_165 = { class: "switch-item mt-3" };
const _hoisted_166 = { class: "tab-body" };
const _hoisted_167 = { class: "provider-head" };
const _hoisted_168 = {
  key: 1,
  class: "test-result"
};
const _hoisted_169 = { class: "provider-desc" };
const _hoisted_170 = {
  key: 0,
  class: "provider-auth-note"
};
const _hoisted_171 = {
  key: 1,
  class: "provider-proxy"
};
const _hoisted_172 = { class: "provider-proxy__hint" };
const _hoisted_173 = { class: "provider-grid-fields" };
const _hoisted_174 = { class: "field-cell" };
const _hoisted_175 = { class: "field-cell" };
const _hoisted_176 = { class: "field-cell" };
const _hoisted_177 = { class: "field-cell" };
const _hoisted_178 = { class: "field-cell" };
const _hoisted_179 = {
  key: 2,
  class: "credential-field"
};
const _hoisted_180 = { class: "field-cell" };
const _hoisted_181 = { class: "cell-label" };
const _hoisted_182 = { class: "cell-hint" };
const _hoisted_183 = {
  key: 3,
  class: "provider-grid-fields"
};
const _hoisted_184 = { class: "field-cell" };
const _hoisted_185 = { class: "field-cell" };
const _hoisted_186 = { class: "tab-body" };
const _hoisted_187 = { class: "field-grid" };
const _hoisted_188 = { class: "priority-field" };
const _hoisted_189 = { class: "priority-chips" };
const _hoisted_190 = ["onClick"];
const _hoisted_191 = { class: "field-cell" };
const _hoisted_192 = { class: "cell-hint" };
const _hoisted_193 = { class: "priority-field mt-3" };
const _hoisted_194 = { class: "priority-chips" };
const _hoisted_195 = ["onClick"];
const _hoisted_196 = { class: "fmt-order" };
const _hoisted_197 = ["onClick"];
const _hoisted_198 = { class: "field-grid" };
const _hoisted_199 = { class: "field-cell" };
const _hoisted_200 = { class: "field-cell name-format-cell" };
const _hoisted_201 = { class: "format-options" };
const _hoisted_202 = ["value", "checked", "onChange"];
const _hoisted_203 = { class: "format-option__body" };
const _hoisted_204 = { class: "format-option__title" };
const _hoisted_205 = { class: "format-option__desc" };
const _hoisted_206 = { class: "priority-field" };
const _hoisted_207 = { class: "priority-chips" };
const _hoisted_208 = ["onClick"];
const _hoisted_209 = { class: "fmt-order" };
const _hoisted_210 = ["onClick"];
const _hoisted_211 = { class: "switch-grid" };
const _hoisted_212 = { class: "switch-item" };
const _hoisted_213 = { class: "switch-item" };
const _hoisted_214 = { class: "switch-item" };
const _hoisted_215 = { class: "switch-item" };
const _hoisted_216 = {
  key: 0,
  class: "switch-item"
};
const _hoisted_217 = {
  key: 0,
  class: "encoding-progress"
};
const _hoisted_218 = { class: "encoding-progress__text" };
const _hoisted_219 = { key: 0 };
const _hoisted_220 = {
  key: 1,
  class: "radio-group"
};
const _hoisted_221 = ["value", "checked", "onChange"];
const _hoisted_222 = { class: "dep-list mt-3" };
const _hoisted_223 = { class: "dep-row dep-row--head" };
const _hoisted_224 = { class: "dep-actions" };
const _hoisted_225 = { class: "dep-row" };
const _hoisted_226 = { class: "dep-hint" };
const _hoisted_227 = { class: "cell-hint mt-1" };
const _hoisted_228 = { class: "tool-block mt-3" };
const _hoisted_229 = { class: "tool-block__title" };
const _hoisted_230 = { class: "field-cell" };
const _hoisted_231 = { class: "cell-hint" };
const _hoisted_232 = { class: "install-actions" };
const _hoisted_233 = { class: "install-guide mt-2" };
const _hoisted_234 = { class: "install-guide__acc" };
const _hoisted_235 = { class: "install-guide__acc-body" };
const _hoisted_236 = { class: "install-guide__acc" };
const _hoisted_237 = { class: "install-guide__acc-body" };
const _hoisted_238 = { class: "switch-item" };
const _hoisted_239 = {
  key: 0,
  class: "switch-item mt-2"
};
const _hoisted_240 = {
  key: 0,
  class: "encoding-progress"
};
const _hoisted_241 = { class: "encoding-progress__text" };
const _hoisted_242 = { key: 0 };
const _hoisted_243 = {
  key: 1,
  class: "radio-group"
};
const _hoisted_244 = ["value", "checked", "onChange"];
const _hoisted_245 = { class: "dep-list mt-3" };
const _hoisted_246 = { class: "dep-row dep-row--head" };
const _hoisted_247 = { class: "dep-actions" };
const _hoisted_248 = { class: "dep-row" };
const _hoisted_249 = { class: "dep-hint" };
const _hoisted_250 = { class: "cell-hint mt-1" };
const _hoisted_251 = { class: "tool-block mt-3" };
const _hoisted_252 = { class: "tool-block__title" };
const _hoisted_253 = { class: "field-cell" };
const _hoisted_254 = { class: "cell-hint" };
const _hoisted_255 = { class: "install-actions" };
const _hoisted_256 = { class: "install-guide mt-2" };
const _hoisted_257 = { class: "install-guide__acc" };
const _hoisted_258 = { class: "install-guide__acc-body" };
const _hoisted_259 = { class: "install-guide__acc" };
const _hoisted_260 = { class: "install-guide__acc-body" };
const _hoisted_261 = { class: "install-guide__list" };
const _hoisted_262 = { class: "switch-item" };
const _hoisted_263 = { class: "field-grid" };
const _hoisted_264 = { class: "field-cell" };
const _hoisted_265 = { class: "field-cell" };
const _hoisted_266 = { class: "field-cell" };
const _hoisted_267 = { class: "field-cell" };
const _hoisted_268 = { class: "switch-item mt-2" };
const _hoisted_269 = { class: "ai-window-head mt-3" };
const _hoisted_270 = {
  key: 0,
  class: "ai-window-empty"
};
const _hoisted_271 = { class: "ai-window-days" };
const _hoisted_272 = ["onClick"];
const _hoisted_273 = { class: "ai-window-time" };
const _hoisted_274 = { class: "ai-window-summary" };
const _hoisted_275 = { class: "install-actions mt-3" };
const _hoisted_276 = { class: "cell-hint mt-1" };
const _hoisted_277 = { class: "tab-body" };
const _hoisted_278 = { class: "switch-item" };
const _hoisted_279 = { class: "field-cell" };
const _hoisted_280 = { class: "cell-hint" };
const _hoisted_281 = {
  key: 0,
  class: "field-grid mt-2"
};
const _hoisted_282 = { class: "field-cell" };
const _hoisted_283 = { class: "field-cell" };
const _hoisted_284 = { class: "switch-cell" };

const {computed,onBeforeUnmount,onMounted,reactive,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'SettingsPane',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
  // 弹窗场景（「我的插件-设置」）由外层顶部栏提供保存/关闭按钮，这里隐藏自带的动作按钮
  hideActions: { type: Boolean, default: false },
},
  setup(__props, { expose: __expose }) {

const loading = ref(true);
// 安装说明的展开状态：同组内「在线安装」「离线安装」互斥，一次只展开一个
const guideOpen = reactive({});

/**
 * 切换安装说明的展开状态。
 *
 * @param {string} key 形如 g3-on / g3-off，同组的两个 key 共享前缀
 */
function toggleGuide(key) {
  const group = String(key).split('-')[0];
  const willOpen = !guideOpen[key];
  Object.keys(guideOpen).forEach((item) => {
    if (item.split('-')[0] === group) guideOpen[item] = false;
  });
  guideOpen[key] = willOpen;
}

const saving = ref(false);
const message = ref('');
const error = ref('');
const tab = ref('basic');
const options = ref({ providers: [], formats: [], languages: [] });
const model = reactive({});
const testResult = reactive({});

// 媒体服务器与目录
const servers = ref([]);
const serversLoading = ref(false);
const libraryPaths = ref({ movie: [], series: [], other: [] });

const pathsLoading = ref(false);
// 排除目录：多行文本编辑，保存时按行拆成数组
const excludeText = ref('');

// 从文本框解析出的有效排除目录（必须是绝对路径）
const excludeParsed = computed(() => {
  const rows = String(excludeText.value || '')
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean);
  return rows.filter(line => line.startsWith('/'))
});
const excludeCount = computed(() => new Set(excludeParsed.value).size);
// 填了但不以 / 开头的行数，用于提示用户改正
const excludeInvalid = computed(() => {
  const rows = String(excludeText.value || '')
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean);
  return rows.filter(line => !line.startsWith('/')).length
});
// 调轴依赖状态与 7z 支持状态（设置页会实时显示）
const timelineStatus = ref(null);
// 调轴第三方依赖（pysubs2 / webrtcvad-wheels / numpy）：三个包各自状态、安装与卸载进度
const timelibStatus = ref(null);
const timelibBusy = ref('');
const timelibMessage = ref('');
const timelibOk = ref(false);
const sevenZipStatus = ref(null);
const textlibStatus = ref(null);
const browserStatus = ref(null);
// AI 翻译：运行状态（额度、时间窗是否生效）
const aiStatus = ref(null);
const aiStatusError = ref('');
// 星期展示：数组下标即后端约定的 0=周一 … 6=周日
const WEEK_LABELS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];

/**
 * 读取 AI 翻译运行状态（额度与时间窗）。
 */
async function loadAiStatus() {
  try {
    const data = await callPlugin('ai_status');
    aiStatus.value = data || null;
    aiStatusError.value = '';
  } catch (err) {
    aiStatus.value = null;
    aiStatusError.value = (err && err.message) || String(err);
  }
}

/**
 * 新增一条时间窗规则，默认周一到周五 00:00-24:00。
 */
function addAiWindow() {
  if (!Array.isArray(model.ai_translate_windows)) model.ai_translate_windows = [];
  model.ai_translate_windows.push({ days: [0, 1, 2, 3, 4], start: '00:00', end: '24:00' });
}

/**
 * 删除指定时间窗规则。
 *
 * @param {number} index 下标
 */
function removeAiWindow(index) {
  if (!Array.isArray(model.ai_translate_windows)) return
  model.ai_translate_windows.splice(index, 1);
}

/**
 * 勾选或取消某一天。
 *
 * @param {object} window 时间窗规则
 * @param {number} day 0=周一 … 6=周日
 */
function toggleAiDay(window, day) {
  if (!window) return
  if (!Array.isArray(window.days)) window.days = [];
  const at = window.days.indexOf(day);
  if (at >= 0) window.days.splice(at, 1);
  else window.days.push(day);
  window.days.sort((a, b) => a - b);
}

/**
 * 把规则里的星期翻译成可读文本。
 *
 * @param {Array<number>} days 星期下标
 * @returns {string} 例如「周一至周五」
 */
function aiDaysText(days) {
  const list = Array.isArray(days) ? [...days].sort((a, b) => a - b) : [];
  if (!list.length) return '未选星期'
  if (list.length === 1) return WEEK_LABELS[list[0]]
  const continuous = list.every((day, i) => i === 0 || day === list[i - 1] + 1);
  if (continuous) return `${WEEK_LABELS[list[0]]}至${WEEK_LABELS[list[list.length - 1]]}`
  return list.map((day) => WEEK_LABELS[day]).join('、')
}

const aiStatusText = computed(() => {
  const st = aiStatus.value;
  if (!st) return aiStatusError.value ? `状态读取失败：${aiStatusError.value}` : '状态：未加载'
  const parts = [];
  parts.push(st.in_window ? '当前在翻译时间窗内' : '当前不在翻译时间窗内（AI 翻译会等待）');
  if (st.daily_limit > 0) parts.push(`今日已用 ${st.files}/${st.daily_limit} 部`);
  else parts.push(`今日已用 ${st.files} 部（不限）`);
  if (st.blocks) parts.push(`累计 ${st.blocks} 块 / ${st.chars} 字符`);
  return parts.join(' · ')
});
ref(false);
ref('');
ref(false);
// opencc 与 chardet 拆成两个独立模块：各自的安装状态、提示与目录
const openccInstalling = ref(false);
const openccMessage = ref('');
const openccOk = ref(false);
// 存量字幕全量转码：进度由后端返回，跑完自动把开关关掉
const encodingBatch = reactive({ running: false, phase: '', total: 0, done: 0,
  changed: 0, skipped: 0, failed: 0, current: '', finished: false });
const encodingBatchStarted = ref(false);
const encodingBatchStarting = ref(false);
let encodingBatchTimer = null;

const encodingBatchPercent = computed(() => {
  const total = Number(encodingBatch.total) || 0;
  if (!total) return encodingBatch.phase === 'finished' ? 100 : 0
  return Math.min(100, Math.round((Number(encodingBatch.done) || 0) / total * 100))
});

const encodingBatchText = computed(() => {
  if (encodingBatch.phase === 'listing') return '正在列出字幕文件…'
  if (encodingBatch.phase === 'finished') {
    return `已完成：共 ${encodingBatch.total} 个字幕，转换 ${encodingBatch.changed} 个，`
      + `跳过 ${encodingBatch.skipped} 个，失败 ${encodingBatch.failed} 个`
  }
  const current = encodingBatch.current ? `（${encodingBatch.current}）` : '';
  return `正在转换 ${encodingBatch.done}/${encodingBatch.total}${current}`
});

/**
 * 拉取一次转码进度；任务结束后停止轮询并把开关置为关闭。
 */
async function pollEncodingBatch() {
  try {
    const data = await callPlugin('encoding_batch', 'POST', { action: 'status' });
    const progress = (data && data.progress) || {};
    Object.assign(encodingBatch, {
      running: Boolean(progress.running),
      phase: String(progress.phase || ''),
      total: Number(progress.total) || 0,
      done: Number(progress.done) || 0,
      changed: Number(progress.changed) || 0,
      skipped: Number(progress.skipped) || 0,
      failed: Number(progress.failed) || 0,
      current: String(progress.current || ''),
      finished: Boolean(progress.finished),
    });
    if (encodingBatch.finished) {
      stopPollingEncodingBatch();
      encodingBatch.running = false;
    }
  } catch (err) {
    stopPollingEncodingBatch();
  }
}

/**
 * 停止轮询。
 */
function stopPollingEncodingBatch() {
  if (encodingBatchTimer) {
    clearInterval(encodingBatchTimer);
    encodingBatchTimer = null;
  }
}

/**
 * 打开即开始全量转码；关闭则中止。
 *
 * @param {boolean} value 开关状态
 */
async function toggleEncodingBatch(value) {
  if (value) {
    if (!model.encoding_enabled) {
      message.value = '请先开启「自动转换字幕文件编码」并选择目标编码';
      return
    }
    const target = model.encoding_target || 'utf-8';
    encodingBatchStarting.value = true;
    try {
      const data = await callPlugin('encoding_batch', 'POST', { action: 'start', target });
      if (data && data.success === false) {
        message.value = data.message || '启动失败';
        return
      }
      encodingBatchStarted.value = true;
      Object.assign(encodingBatch, { ...(data.progress || {}), running: true, finished: false });
      stopPollingEncodingBatch();
      encodingBatchTimer = setInterval(pollEncodingBatch, 1500);
      await pollEncodingBatch();
    } catch (err) {
      message.value = '启动失败：' + (err && err.message ? err.message : err);
    } finally {
      encodingBatchStarting.value = false;
    }
    return
  }
  stopPollingEncodingBatch();
  try {
    await callPlugin('encoding_batch', 'POST', { action: 'stop' });
  } catch (err) {
    /* 停止失败不影响界面 */
  }
  encodingBatch.running = false;
}

// 存量字幕全量繁简转换：与编码那个同理，独立的进度与开关
const zhBatch = reactive({ running: false, phase: '', total: 0, done: 0,
  changed: 0, skipped: 0, failed: 0, current: '', finished: false });
const zhBatchStarted = ref(false);
const zhBatchStarting = ref(false);
let zhBatchTimer = null;

const zhBatchPercent = computed(() => {
  const total = Number(zhBatch.total) || 0;
  if (!total) return zhBatch.phase === 'finished' ? 100 : 0
  return Math.min(100, Math.round((Number(zhBatch.done) || 0) / total * 100))
});

const zhBatchText = computed(() => {
  if (zhBatch.phase === 'listing') return '正在列出字幕文件…'
  if (zhBatch.phase === 'finished') {
    return `已完成：共 ${zhBatch.total} 个字幕，转换 ${zhBatch.changed} 个，`
      + `跳过 ${zhBatch.skipped} 个，失败 ${zhBatch.failed} 个`
  }
  const current = zhBatch.current ? `（${zhBatch.current}）` : '';
  return `正在转换 ${zhBatch.done}/${zhBatch.total}${current}`
});

/**
 * 拉取一次繁简全量转换进度；结束后停止轮询并关闭开关。
 */
async function pollZhBatch() {
  try {
    const data = await callPlugin('encoding_batch', 'POST', { action: 'status' });
    const progress = (data && data.progress) || {};
    // 同一个任务槽：只有 mode 为 zh 的才回填到这里
    if (progress.mode && progress.mode !== 'zh') return
    Object.assign(zhBatch, {
      running: Boolean(progress.running),
      phase: String(progress.phase || ''),
      total: Number(progress.total) || 0,
      done: Number(progress.done) || 0,
      changed: Number(progress.changed) || 0,
      skipped: Number(progress.skipped) || 0,
      failed: Number(progress.failed) || 0,
      current: String(progress.current || ''),
      finished: Boolean(progress.finished),
    });
    if (zhBatch.finished) {
      stopPollingZhBatch();
      zhBatch.running = false;
    }
  } catch (err) {
    stopPollingZhBatch();
  }
}

/**
 * 停止繁简转换的轮询。
 */
function stopPollingZhBatch() {
  if (zhBatchTimer) {
    clearInterval(zhBatchTimer);
    zhBatchTimer = null;
  }
}

/**
 * 打开即开始全量繁简转换；关闭则中止。
 *
 * @param {boolean} value 开关状态
 */
async function toggleZhBatch(value) {
  if (value) {
    if (!model.zh_enabled) {
      message.value = '请先开启「简、繁字幕互转」并选择方向';
      return
    }
    zhBatchStarting.value = true;
    try {
      const data = await callPlugin('encoding_batch', 'POST', {
        action: 'start', mode: 'zh', zh: model.subtitle_zh_convert || 's',
      });
      if (data && data.success === false) {
        message.value = data.message || '启动失败';
        return
      }
      zhBatchStarted.value = true;
      Object.assign(zhBatch, { ...(data.progress || {}), running: true, finished: false });
      stopPollingZhBatch();
      zhBatchTimer = setInterval(pollZhBatch, 1500);
      await pollZhBatch();
    } catch (err) {
      message.value = '启动失败：' + (err && err.message ? err.message : err);
    } finally {
      zhBatchStarting.value = false;
    }
    return
  }
  stopPollingZhBatch();
  try {
    await callPlugin('encoding_batch', 'POST', { action: 'stop' });
  } catch (err) {
    /* 忽略 */
  }
  zhBatch.running = false;
}

/**
 * 页面加载后恢复正在执行的批量任务状态（刷新页面 / 离开再进来都不会丢）。
 */
async function restoreBatches() {
  try {
    const data = await callPlugin('encoding_batch', 'POST', { action: 'status' });
    const progress = (data && data.progress) || {};
    if (!progress.running && !progress.finished) return
    if (String(progress.mode || '') === 'zh') {
      Object.assign(zhBatch, {
        running: Boolean(progress.running),
        phase: String(progress.phase || ''),
        total: Number(progress.total) || 0,
        done: Number(progress.done) || 0,
        changed: Number(progress.changed) || 0,
        skipped: Number(progress.skipped) || 0,
        failed: Number(progress.failed) || 0,
        current: String(progress.current || ''),
        finished: Boolean(progress.finished),
      });
      zhBatchStarted.value = true;
      if (progress.running) {
        stopPollingZhBatch();
        zhBatchTimer = setInterval(pollZhBatch, 1500);
      }
    } else {
      Object.assign(encodingBatch, {
        running: Boolean(progress.running),
        phase: String(progress.phase || ''),
        total: Number(progress.total) || 0,
        done: Number(progress.done) || 0,
        changed: Number(progress.changed) || 0,
        skipped: Number(progress.skipped) || 0,
        failed: Number(progress.failed) || 0,
        current: String(progress.current || ''),
        finished: Boolean(progress.finished),
      });
      encodingBatchStarted.value = true;
      if (progress.running) {
        stopPollingEncodingBatch();
        encodingBatchTimer = setInterval(pollEncodingBatch, 1500);
      }
    }
  } catch (err) {
    /* 恢复失败不影响页面 */
  }
}

const chardetInstalling = ref(false);
const chardetMessage = ref('');
const chardetOk = ref(false);
const installing = ref(false);
const installMessage = ref('');
const installOk = ref(false);

// 语言优先级常用组合（组合键表示双语，与后端 ranking 的写法一致）
const LANGUAGE_PRESETS = ['chi&eng', 'chi&jp', 'chi&kr', 'other_bilingual', 'chi', 'cht', 'eng'];
const LANGUAGE_LABEL_MAP = {
  'chi&eng': '中英双语',
  'chi&jp': '中日双语',
  'chi&kr': '中韩双语',
  other_bilingual: '其他中外双语',
  chi: '简中',
  cht: '繁中',
  eng: '英文',
};
const FORMAT_LABEL_MAP = {
  ass: 'ASS', srt: 'SRT', ssa: 'SSA', vtt: 'VTT', sbv: 'SBV', sub: 'SUB',
  webvtt: 'WebVTT', dfxp: 'DFXP', idx: 'VobSub (IDX)', sami: 'SAMI', smi: 'SMI', sup: 'SUP', ttml: 'TTML',
};
const ALL_FORMATS = ['ass', 'srt', 'ssa', 'vtt', 'sbv', 'sub', 'webvtt', 'dfxp', 'idx', 'sami', 'smi', 'sup', 'ttml'];
// 编码转换与繁简互转（用开关 + 单选组合，配置里分别存编码目标与繁简目标）
const ENCODING_OPTIONS = [
  { title: 'UTF-8', value: 'utf-8' },
  { title: 'GBK', value: 'gbk' },
];
const ZH_OPTIONS = [
  { title: '转简体', value: 's' },
  { title: '转繁體', value: 't' },
];
const MULTI_MODES = [
  { title: '按偏好选择最佳', value: 'best' },
  { title: '中文/双语全部入库', value: 'chinese_all' },
  { title: '全部入库', value: 'all' },
];
const NAME_FORMATS = [
  { value: 0, title: 'Emby 格式', desc: 'AAA.chinese(简体,subhd).ass 或 AAA.chinese(简体英,xunlei).ass' },
  { value: 1, title: '常规格式', desc: '兼容性更好，AAA.zh.ass 或 AAA.cht.ass' },
  { value: 2, title: '与视频名称一致', desc: '无语言描述后缀，AAA.ass 或 AAA.srt' },
];

const multiModeHint = computed(() => {
  const mode = model.multi_subtitle_mode || 'best';
  if (mode === 'chinese_all') return '每种中文/双语各存一条，同语言只留最好的'
  if (mode === 'all') return '中文与外语都入库，每种语言各一条（最多 4 条）'
  return '只存偏好最优的一条字幕'
});

// 调轴依赖状态文案：逐项显示 ffmpeg / ffprobe / numpy / pysubs2 / webrtcvad 是否就绪
computed(() => {
  const st = timelineStatus.value;
  if (!st) return '检测中…'
  const parts = [
    st.ffmpeg ? 'ffmpeg ✓' : 'ffmpeg ✗',
    st.ffprobe ? 'ffprobe ✓' : 'ffprobe ✗',
    st.numpy ? 'numpy ✓' : 'numpy ✗',
    st.pysubs2 ? 'pysubs2 ✓' : 'pysubs2 ✗',
    st.webrtcvad ? 'webrtcvad ✓' : 'webrtcvad ✗（将退回 RMS 能量检测）',
  ];
  const tail = st.cache_files ? ` · 缓存 ${st.cache_files} 个文件 / ${st.cache_size_mb} MB` : '';
  return parts.join('  ') + tail
});

const browserStatusText = computed(() => {
  const st = browserStatus.value;
  if (!st) return '检测中…'
  if (!st.layer_available) return '浏览器控制层不可用（MoviePilot 未提供 playwright）'
  if (st.mp_available) return `可用 · 使用 MoviePilot 自带的 Chromium（${st.mp_binary}）`
  if (st.available) return `可用 · 使用插件安装的 Chromium（${st.directory}）`
  return '不可用：未找到 Chrome 内核'
});

computed(() => {
  const st = textlibStatus.value;
  if (!st) return '依赖状态：检测中…'
  // 关闭时不再提示「不可用」，避免看起来像故障
  let cc;
  if (!model.zh_enabled) {
    cc = '未启用繁简互转';
  } else if (st.opencc_available) {
    cc = `繁简转换可用（${st.opencc_source}）`;
  } else {
    cc = '繁简转换不可用：未找到 opencc';
  }
  let cd;
  if (!model.encoding_enabled) {
    cd = '未启用编码转换';
  } else if (st.chardet_available) {
    cd = `编码检测可用（chardet ${st.chardet_version}）`;
  } else {
    cd = '编码检测可用（内置兜底）';
  }
  return `依赖状态：${cc} · ${cd} · 目录 ${st.directory}`
});

// opencc / chardet 拆开后各自显示自己的状态行，互不干扰
const openccStatus = computed(() => textlibStatus.value || null);
const chardetStatus = computed(() => textlibStatus.value || null);

const openccStatusText = computed(() => {
  const st = openccStatus.value;
  if (!st) return '检测中…'
  if (!model.zh_enabled) return '未启用繁简互转，无需 opencc'
  const dir = st.opencc_dir || st.directory || '';
  if (st.opencc_available) return `可用 · ${st.opencc_source || 'OpenCC'} · ${dir}`
  return `未就绪 · ${dir}（点「安装 / 修复」）`
});

const chardetStatusText = computed(() => {
  const st = chardetStatus.value;
  if (!st) return '检测中…'
  if (!model.encoding_enabled) return '未启用编码转换，无需 chardet'
  const dir = st.chardet_dir || st.directory || '';
  if (st.chardet_available) return `可用 · chardet ${st.chardet_version || ''} · ${dir}`
  return `未安装 · ${dir}（点「安装 / 修复」；当前用内置兜底判定编码）`
});

const sevenZipStatusText = computed(() => {
  const st = sevenZipStatus.value;
  if (!st) return '检测中…'
  // 「装了没有」与「启用没有」分开说：开关关着也能看出 py7zr 在不在
  if (!st.enabled) {
    return st.installed
      ? `未启用（py7zr ${st.installed_version || st.version || ''} 已安装 · ${st.directory}）`
      : '未启用（启用后才会检查 py7zr）'
  }
  if (!st.directory_exists) return `目录不存在：${st.directory}`
  if (st.available) return `可用 · py7zr ${st.version || ''}（${st.directory}）`
  return st.installed
    ? `py7zr ${st.installed_version || ''} 已安装但未加载成功：${st.directory}`
    : `目录存在但未找到 py7zr：${st.directory}`
});

// 硬字幕检测依赖（tesseract + chi_sim 语言包）
const tesseractStatus = ref(null);
const tesseractInstalling = ref(false);
const tesseractMessage = ref('');
const tesseractOk = ref(false);

const tesseractStatusText = computed(() => {
  const st = tesseractStatus.value;
  if (!st) return '检测中…'
  if (st.available) {
    const langs = (st.languages || []).join(' / ') || '—';
    return `可用 · ${langs} · ${st.directory || ''} · 占用 ${st.size_mb} MB`
  }
  if (!st.exists) return `目录不存在：${st.directory}（点「安装 / 修复」自动下载）`
  if (!st.chi_sim) return '缺少 chi_sim 语言包，检测无法工作'
  return `不可用：${st.error || '未知原因'}`
});

// 已失效的字幕站不在界面展示（后端代码与配置结构保留，便于日后恢复）
const providerList = computed(() => (options.value.providers || []).filter(item => !item.deprecated));
const disabledFormats = computed(() => {
  const active = model.format_priority || [];
  return ALL_FORMATS.filter((item) => !active.includes(item))
});
const disabledLanguages = computed(() => {
  const active = model.language_priority || [];
  return LANGUAGE_PRESETS.filter((item) => !active.includes(item))
});
computed(() => (options.value.formats || []).map((item) => item.value));
const languageOptions = computed(() => options.value.languages || []);

const serverItems = computed(() => servers.value.map((item) => ({
  title: `${item.name}${item.type ? `（${item.type}）` : ''}`,
  value: item.name,
})));

const movieChoices = computed(() => (libraryPaths.value.movie || []).map((item) => ({
  title: item.path,
  value: item.path,
})));

const seriesChoices = computed(() => (libraryPaths.value.series || []).map((item) => ({
  title: item.path,
  value: item.path,
})));

// 既不是电影也不是剧集的媒体库（综艺、音乐视频等），单独列出以免被误当成电影
const otherLibraries = computed(() => libraryPaths.value.other || []);

// 代理模式：system 用 MoviePilot 系统代理，custom 用自己填写的代理
const PROXY_MODES = [
  { title: '使用系统代理', value: 'system' },
  { title: '使用自定义代理', value: 'custom' },
];

const proxyModeHint = computed(() => (
  model.proxy_mode === 'custom'
    ? '使用下面填写的代理地址与端口'
    : '直接使用 MoviePilot「设置 → 系统 → 代理」里配置的代理'
));

// 各来源的鉴权方式标签（与后端 provider.auth 对应）
const AUTH_LABELS = {
  none: { text: '无需鉴权', color: 'success' },
  api_key: { text: '需要 API Key', color: 'warning' },
  api_token: { text: '需要 API Token', color: 'warning' },
  api_key_account: { text: '需要 API Key', color: 'warning' },
  cookie_optional: { text: 'Cookie 选填', color: 'info' },
  deprecated: { text: '已失效', color: 'error' },
};

const CREDENTIAL_FIELDS = {
  subtitle_best: { field: 'subtitle_best_api_key', label: 'API Key', hint: 'subtitle.best 控制台获取' },
  assrt: { field: 'assrt_token', label: 'API Token', hint: 'assrt.net 用户中心获取' },
  opensubtitles: { field: 'opensubtitles_api_key', label: 'API Key', hint: 'opensubtitles.com 免费注册' },
  subdl: { field: 'subdl_api_key', label: 'API Key', hint: 'subdl.com 注册获取' },
  subhd: { field: 'subhd_cookie', label: 'Cookie（可选）', hint: '用于应对反爬，留空则不带' },
};

/**
 * 凭据状态文案：已配置时显示长度，方便判断有没有配对。
 *
 * @param {string} providerId 来源 ID
 * @returns {string} 状态文案
 */
function credentialStateText(providerId) {
  const meta = CREDENTIAL_FIELDS[providerId];
  if (!meta) return ''
  const value = model[meta.field] || '';
  const isSet = Boolean(model[meta.field + '_set']);
  if (value) {
    // 已保存的凭据由后端返回等长星号，长度即真实长度
    const masked = /^\*+$/.test(value);
    return masked ? `（已保存 · ${value.length} 位）` : '（待保存）'
  }
  return isSet ? '（已保存）' : '（未配置）'
}

/**
 * 凭据输入框的占位提示。
 *
 * @param {string} providerId 来源 ID
 * @returns {string} 占位文本
 */
function credentialPlaceholder(providerId) {
  const meta = CREDENTIAL_FIELDS[providerId];
  if (!meta) return ''
  return model[meta.field + '_set'] ? '留空表示不修改' : '尚未配置，请填写'
}

/**
 * 把配置填入响应式模型。
 *
 * @param {object} data 配置
 */
function assign(data) {
  Object.keys(model).forEach((key) => delete model[key]);
  Object.assign(model, data || {});
  if (!Array.isArray(model.media_servers)) model.media_servers = [];
  if (!Array.isArray(model.movie_paths)) model.movie_paths = [];
  if (!Array.isArray(model.series_paths)) model.series_paths = [];
  // 来源卡片开关决定其余配置是否展开，缺字段时统一补默认值，避免模板取值报错
  Object.keys(model.providers || {}).forEach((key) => {
    const item = model.providers[key];
    if (!item || typeof item !== 'object') return
    if (typeof item.enabled !== 'boolean') item.enabled = false;
    if (item.manual_daily_limit === undefined || item.manual_daily_limit === null) {
      // 老配置没有手动额度：沿用自动上限作为初始值
      item.manual_daily_limit = item.daily_download_limit ?? 20;
    }
  });
  if (!model.providers) model.providers = {};
  if (!model.language_priority) model.language_priority = [];
  // 排除目录：后端以数组 + 文本两种形式提供，界面用多行文本框编辑
  if (!Array.isArray(model.exclude_paths)) model.exclude_paths = [];
  excludeText.value = (model.exclude_paths || []).join('\n');
  // 字幕文本处理：配置里是两个字符串，界面用开关 + 单选表达
  model.encoding_enabled = Boolean(model.subtitle_encoding);
  model.encoding_target = model.subtitle_encoding || 'utf-8';
  model.zh_enabled = Boolean(model.subtitle_zh_convert);
  // AI 翻译时间窗：后端是规则数组，界面按「星期分组 + 起止时间」编辑
  if (!Array.isArray(model.ai_translate_windows)) model.ai_translate_windows = [];
  model.ai_translate_windows = model.ai_translate_windows.map((item) => ({
    days: Array.isArray(item && item.days) ? item.days.map(Number) : [],
    start: (item && item.start) || '00:00',
    end: (item && item.end) || '24:00',
  }));
  loadAiStatus();
}

/**
 * 读取已配置的媒体服务器列表。
 */
async function loadServers() {
  serversLoading.value = true;
  try {
    const data = await callPlugin('media_servers');
    servers.value = (data && data.servers) || [];
  } catch (err) {
    servers.value = [];
  } finally {
    serversLoading.value = false;
  }
}

/**
 * 读取所选媒体服务器里的媒体库目录。
 */
async function loadPaths() {
  pathsLoading.value = true;
  try {
    const data = await callPlugin('library_paths');
    libraryPaths.value = {
      movie: (data && data.movie) || [],
      series: (data && data.series) || [],
      // 「其他媒体库」也要保留，否则综艺/音乐视频等会被静默丢弃
      other: (data && data.other) || [],
    };
  } catch (err) {
    libraryPaths.value = { movie: [], series: [], other: [] };
    error.value = '读取媒体库路径失败：' + (err && err.message ? err.message : err);
  } finally {
    pathsLoading.value = false;
  }
}

/**
 * 读取调轴依赖与缓存状态。
 */
async function loadTimelineStatus() {
  try {
    timelineStatus.value = await getTimelineStatus();
  } catch (err) {
    timelineStatus.value = { ffmpeg: false, ffprobe: false, numpy: false, pysubs2: false, webrtcvad: false };
  }
}

// 图形字幕 OCR 的运行前提：tesseract（+chi_sim）与 pyav，两者缺一就走不下去。
// 这两件工具与「硬字幕检测」共用，但安装入口放在这里，关掉硬字幕检测也能装。
const pgsStatus = ref({ tesseract: false, pyav: false, loaded: false, tesseractText: '', pyavText: '' });
const pgsToolBusy = ref('');
const pgsToolMessage = ref('');
const pgsToolOk = ref(false);
const pgsTesseractReady = computed(() => Boolean(pgsStatus.value && pgsStatus.value.tesseract));
const pgsStatusText = computed(() => {
  const st = pgsStatus.value || {};
  if (!st.loaded) return '运行前提：tesseract（含 chi_sim）与 pyav —— 点「刷新状态」'
  if (st.tesseract && st.pyav) return '运行前提：tesseract ✓ · pyav ✓，图形字幕轨会按中文判定'
  return `运行前提未齐：tesseract ${st.tesseract ? '✓' : '✗'} · pyav ${st.pyav ? '✓' : '✗'}，缺的那项会被跳过`
});

/**
 * 检查图形字幕 OCR 的运行前提（tesseract 与 pyav 是否可用、装在哪、占多少）。
 */
async function loadPgsStatus() {
  try {
    const dir = String(model.pgs_tess_dir || '').trim();
    const data = await callPlugin(`pgs_status${dir ? '?tess_dir=' + encodeURIComponent(dir) : ''}`);
    const tess = Boolean(data && data.tesseract);
    const pyav = Boolean(data && data.pyav);
    pgsStatus.value = {
      tesseract: tess,
      pyav,
      loaded: true,
      tessdata: (data && data.tessdata) || '',
      arch: (data && data.arch) || '',
      python_version: (data && data.python_version) || '',
      python_tag: (data && data.python_tag) || '',
      tesseractText: tess
        ? `可用 · ${data.tesseract_dir || ''} · ${data.tesseract_size_mb || 0} MB`
        : `未就绪 · ${data.tesseract_dir || ''}（点「安装 / 修复」）`,
      pyavText: pyav
        ? `可用 · ${data.pyav_version || ''} · ${data.pyav_dir || ''} · ${data.pyav_size_mb || 0} MB`
        : `未安装 · ${data.pyav_dir || ''}（点「安装 / 修复」）`,
    };
  } catch (err) {
    pgsStatus.value = { tesseract: false, pyav: false, loaded: true, tesseractText: '读取状态失败', pyavText: '读取状态失败' };
  }
}

/**
 * 补装 / 修复 tesseract（含 chi_sim 语言包）。
 */
async function ensureTesseractForPgs(mode, dir) {
  if (pgsToolBusy.value) return
  pgsToolBusy.value = 'tesseract';
  pgsToolMessage.value = '';
  try {
    const data = await callPlugin('tesseract_ensure', 'POST', { dir: dir || '', mode: mode || 'online' });
    pgsToolOk.value = Boolean(data && data.ok);
    pgsToolMessage.value = [(data && data.message) || '', ...((data && data.notes) || []).slice(-3)]
      .filter(Boolean).join('\n');
  } catch (err) {
    pgsToolOk.value = false;
    pgsToolMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    pgsToolBusy.value = '';
    await Promise.all([loadPgsStatus(), loadTesseractStatus()]);
  }
}

/**
 * 安装 / 修复 pyav（图形字幕解码）。
 */
async function installPyav(mode) {
  if (pgsToolBusy.value) return
  pgsToolBusy.value = 'pyav';
  pgsToolMessage.value = '';
  try {
    const data = await callPlugin('pyav_install', 'POST', { dir: model.pyav_dir || '', mode: mode || 'online' });
    pgsToolOk.value = Boolean(data && data.success);
    const parts = [];
    if (data && data.mode === 'offline') parts.push('[离线安装]');
    else if (data && data.mode === 'online') parts.push('[联网安装]');
    if (data && data.message) parts.push(data.message);
    pgsToolMessage.value = parts.join(' · ') || '安装完成';
  } catch (err) {
    pgsToolOk.value = false;
    pgsToolMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    pgsToolBusy.value = '';
    await loadPgsStatus();
  }
}

/**
 * 卸载 pyav（只删持久化目录里的那份）。
 */
async function uninstallPyav() {
  pgsToolBusy.value = 'rm:pyav';
  pgsToolMessage.value = '';
  try {
    const data = await callPlugin('pyav_uninstall', 'POST', { dir: model.pyav_dir || '' });
    pgsToolOk.value = Boolean(data && data.status && data.status.pyav);
    pgsToolMessage.value = (data && data.message) || '已卸载';
  } catch (err) {
    pgsToolOk.value = false;
    pgsToolMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    pgsToolBusy.value = '';
    await loadPgsStatus();
  }
}

/**
 * 取某个包的状态条目。
 *
 * @param {string} name pip 包名
 * @returns {object} 状态条目
 */
function timelineItem(name) {
  const items = (timelibStatus.value && timelibStatus.value.items) || [];
  return items.find((item) => item.name === name) || null
}

/**
 * 某个包是否可用。
 *
 * @param {string} name pip 包名
 * @returns {boolean} 可用与否
 */
function timelineItemReady(name) {
  const item = timelineItem(name);
  return Boolean(item && item.available)
}

/**
 * 某个包的状态文案：可用 · 版本 · 路径 · 占用。
 *
 * @param {string} name pip 包名
 * @returns {string} 文案
 */
function timelineItemText(name) {
  if (!timelibStatus.value) return '检测中…'
  const item = timelineItem(name);
  if (!item) return '未知依赖'
  if (!item.available) {
    const why = item.error ? ` · ${item.error}` : '';
    return `未就绪 · ${item.directory || ''}${why}（点「安装 / 修复」）`
  }
  const where = item.external ? `运行环境自带 · ${item.path || ''}` : `${item.directory || ''}`;
  const whl = item.whl_count ? ` · 目录内 ${item.whl_count} 个 whl` : '';
  return `可用 · ${item.version || '版本未知'} · ${where} · ${item.size_mb || 0} MB${whl}`
}

/**
 * 依赖总览文案。
 */
computed(() => {
  const st = timelibStatus.value;
  if (!st) return '检测中…'
  const items = st.items || [];
  if (!items.length) return '读取失败'
  const parts = items.map((item) => `${item.name} ${item.available ? '✓' : '✗'}`);
  return `${parts.join(' · ')}${st.available ? '（调轴可用）' : '（缺少必需项，调轴不可用）'}`
});

/**
 * 读取调轴第三方依赖状态（每个包：可用性、版本、目录、占用）。
 */
async function loadTimelibStatus() {
  try {
    timelibStatus.value = await getTimelibStatus();
  } catch (err) {
    timelibStatus.value = { items: [], available: false, error: err && err.message ? err.message : String(err) };
  }
}

/**
 * 安装 / 修复某一个调轴依赖。
 *
 * @param {string} name pip 包名
 * @param {string} mode online（默认）或 offline（只用目录内 whl）
 */
async function installTimelineLib(name, mode) {
  if (timelibBusy.value) return
  timelibBusy.value = name;
  timelibMessage.value = '';
  const dirs = {
    'pysubs2': model.pysubs2_dir,
    'webrtcvad-wheels': model.webrtcvad_dir,
    'numpy': model.numpy_dir,
  };
  try {
    const data = await callPlugin('timelib_install', 'POST', {
      package: name,
      dir: dirs[name] || '',
      mode: mode || 'online',
    });
    timelibOk.value = Boolean(data && data.success);
    const parts = [];
    if (data && data.mode === 'offline') parts.push('[离线安装]');
    else if (data && data.mode === 'online') parts.push('[联网安装]');
    if (data && data.message) parts.push(data.message);
    if (data && data.missing && data.missing.length) parts.push(`仍缺少：${data.missing.join(', ')}`);
    timelibMessage.value = parts.join(' · ') || '安装完成';
    if (data && data.status) timelibStatus.value = data.status;
  } catch (err) {
    timelibOk.value = false;
    timelibMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    timelibBusy.value = '';
    await Promise.all([loadTimelibStatus(), loadTimelineStatus()]);
  }
}

/**
 * 卸载某一个调轴依赖：只删该包自己目录里的文件。
 *
 * @param {string} name pip 包名
 */
async function uninstallTimelineLib(name) {
  if (timelibBusy.value) return
  timelibBusy.value = name;
  timelibMessage.value = '';
  const dirs = {
    'pysubs2': model.pysubs2_dir,
    'webrtcvad-wheels': model.webrtcvad_dir,
    'numpy': model.numpy_dir,
  };
  try {
    const data = await callPlugin('timelib_uninstall', 'POST', { package: name, dir: dirs[name] || '' });
    timelibOk.value = Boolean(data && data.available);
    timelibMessage.value = (data && data.message) || '已卸载';
    if (data && data.status) timelibStatus.value = data.status;
  } catch (err) {
    timelibOk.value = false;
    timelibMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    timelibBusy.value = '';
    await Promise.all([loadTimelibStatus(), loadTimelineStatus()]);
  }
}

/**
 * 只安装 opencc（繁简转换），不动 chardet。
 */
async function installOpencc() {
  openccInstalling.value = true;
  openccMessage.value = '';
  try {
    const data = await callPlugin('opencc_install', 'POST', {});
    openccOk.value = Boolean(data && data.available);
    const parts = [];
    if (data && data.mode === 'offline') parts.push('[离线安装]');
    else if (data && data.mode === 'online') parts.push('[联网安装]');
    if (data && data.message) parts.push(data.message);
    if (data && data.missing && data.missing.length) parts.push(`缺少：${data.missing.join(', ')}`);
    openccMessage.value = parts.join(' · ') || '安装完成';
    if (data && data.status) textlibStatus.value = data.status;
  } catch (err) {
    openccOk.value = false;
    openccMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    openccInstalling.value = false;
    await loadTextlibStatus();
  }
}

/**
 * 只安装 chardet（编码识别），不动 opencc。
 */
async function installChardet() {
  chardetInstalling.value = true;
  chardetMessage.value = '';
  try {
    const data = await callPlugin('chardet_install', 'POST', {});
    chardetOk.value = Boolean(data && data.available);
    const parts = [];
    if (data && data.mode === 'offline') parts.push('[离线安装]');
    else if (data && data.mode === 'online') parts.push('[联网安装]');
    if (data && data.message) parts.push(data.message);
    if (data && data.missing && data.missing.length) parts.push(`缺少：${data.missing.join(', ')}`);
    chardetMessage.value = parts.join(' · ') || '安装完成';
    if (data && data.status) textlibStatus.value = data.status;
  } catch (err) {
    chardetOk.value = false;
    chardetMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    chardetInstalling.value = false;
    await loadTextlibStatus();
  }
}


/**
 * 读取浏览器兜底状态。
 */
async function loadBrowserStatus() {
  try {
    browserStatus.value = await callPlugin('browser_status');
  } catch (err) {
    browserStatus.value = { enabled: false, available: false, directory: '', layer_available: false };
  }
}

/**
 * 卸载 opencc（只删它的文件，不动 chardet）。
 */
async function uninstallOpencc() {
  openccInstalling.value = true;
  openccMessage.value = '';
  try {
    const data = await callPlugin('opencc_uninstall', 'POST', {});
    openccOk.value = Boolean(data && data.available);
    openccMessage.value = (data && data.message) || '已卸载';
    if (data && data.status) textlibStatus.value = data.status;
  } catch (err) {
    openccOk.value = false;
    openccMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    openccInstalling.value = false;
    await loadTextlibStatus();
  }
}

/**
 * 卸载 chardet（只删它的文件，不动 opencc）。
 */
async function uninstallChardet() {
  chardetInstalling.value = true;
  chardetMessage.value = '';
  try {
    const data = await callPlugin('chardet_uninstall', 'POST', {});
    chardetOk.value = Boolean(data && data.available);
    chardetMessage.value = (data && data.message) || '已卸载';
    if (data && data.status) textlibStatus.value = data.status;
  } catch (err) {
    chardetOk.value = false;
    chardetMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    chardetInstalling.value = false;
    await loadTextlibStatus();
  }
}

/**
 * 读取繁简转换与编码检测依赖状态。
 */
async function loadTextlibStatus() {
  try {
    textlibStatus.value = await callPlugin('textlib_status');
  } catch (err) {
    textlibStatus.value = { opencc_available: false, chardet_available: false, directory: '', opencc_source: '' };
  }
}

/**
 * 读取 7z 支持状态（开关、目录、py7zr 是否加载成功）。
 */
async function loadSevenZipStatus() {
  try {
    sevenZipStatus.value = await getSevenZipStatus();
  } catch (err) {
    sevenZipStatus.value = { enabled: false, available: false, directory: '', directory_exists: false };
  }
}

/**
 * 读取硬字幕检测依赖（tesseract）状态。
 */
async function loadTesseractStatus() {
  try {
    tesseractStatus.value = await callPlugin('tesseract_status');
  } catch (err) {
    tesseractStatus.value = { available: false, exists: false, chi_sim: false, directory: '', error: '读取失败' };
  }
}

/**
 * 下载安装 tesseract 与 chi_sim 语言包。
 *
 * 会自动按本机架构与 glibc 选兼容版本，语言包优先安装。
 */
async function installTesseract() {
  if (tesseractInstalling.value) return
  tesseractInstalling.value = true;
  tesseractMessage.value = '';
  try {
    const data = await callPlugin('tesseract_install', 'POST', {});
    tesseractOk.value = Boolean(data && data.ok);
    const notes = (data && data.notes) || [];
    tesseractMessage.value = [
      (data && data.message) || '安装完成',
      ...notes.slice(-4),
    ].join('\n');
    if (data && data.status) tesseractStatus.value = data.status;
    else await loadTesseractStatus();
  } catch (err) {
    tesseractOk.value = false;
    tesseractMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    tesseractInstalling.value = false;
  }
}

/**
 * 卸载 tesseract（只删持久化目录里的那份，系统目录里 apt 装的不受影响）。
 */
async function uninstallTesseract(dir) {
  tesseractInstalling.value = true;
  tesseractMessage.value = '';
  try {
    const data = await callPlugin('tesseract_uninstall', 'POST', { dir: dir || model.hardsub_dir || '' });
    tesseractOk.value = Boolean(data && data.available);
    tesseractMessage.value = (data && data.message) || '已卸载';
    if (data && data.status) tesseractStatus.value = data.status;
  } catch (err) {
    tesseractOk.value = false;
    tesseractMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    tesseractInstalling.value = false;
    await Promise.all([loadTesseractStatus(), loadPgsStatus()]);
  }
}

/**
 * 卸载 py7zr（删除持久化目录里的包）。
 */
async function uninstallPy7zr() {
  installing.value = true;
  installMessage.value = '';
  try {
    const data = await callPlugin('sevenzip_uninstall', 'POST', { dir: model.py7zr_dir || '' });
    installOk.value = Boolean(data && data.available);
    installMessage.value = (data && data.message) || '已卸载';
    if (data && data.status) sevenZipStatus.value = data.status;
  } catch (err) {
    installOk.value = false;
    installMessage.value = '卸载失败：' + (err && err.message ? err.message : err);
  } finally {
    installing.value = false;
    await loadSevenZipStatus();
  }
}

/**
 * 触发离线安装：把安装目录里的 whl 装到该目录。
 */
async function installPy7zr() {
  installing.value = true;
  installMessage.value = '';
  try {
    const data = await callPlugin('sevenzip_install', 'POST', {});
    // 成功看 success（安装结果本身），available 表示当前是否在用 —— 开关没开时它是 false
    installOk.value = Boolean(data && (data.success || data.available));
    const parts = [];
    if (data && data.mode === 'offline') parts.push('[离线安装]');
    else if (data && data.mode === 'online') parts.push('[联网安装]');
    if (data && data.message) parts.push(data.message);
    if (data && data.version) parts.push(`py7zr ${data.version}`);
    if (data && data.missing && data.missing.length) parts.push(`缺少：${data.missing.join(', ')}`);
    installMessage.value = parts.join(' · ') || '安装完成';
    if (data && data.status) sevenZipStatus.value = data.status;
  } catch (err) {
    installOk.value = false;
    installMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    installing.value = false;
    await loadSevenZipStatus();
  }
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [configData, optionData] = await Promise.all([getConfig(), getOptions()]);
    assign(configData);
    options.value = optionData || options.value;
    await Promise.all([loadServers(), loadPaths(), loadTimelineStatus(), loadSevenZipStatus(),
                       loadTextlibStatus(), loadTimelibStatus(), loadBrowserStatus(), loadTesseractStatus(),
                       loadPgsStatus()]);
  } catch (err) {
    error.value = '读取配置失败：' + (err && err.message ? err.message : err);
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  message.value = '';
  error.value = '';
  try {
    const payload = JSON.parse(JSON.stringify(model));
    delete payload.path_list;
    // 开关关闭时清空对应配置，避免「关了但值还在」造成困惑
    payload.subtitle_encoding = model.encoding_enabled ? (model.encoding_target || 'utf-8') : '';
    payload.subtitle_zh_convert = model.zh_enabled ? (model.subtitle_zh_convert || 's') : '';
    delete payload.encoding_enabled;
    delete payload.encoding_target;
    delete payload.zh_enabled;
    // 排除目录：按行拆成数组提交，非绝对路径的行由后端 normalize 时再过滤一次
    payload.exclude_paths = excludeParsed.value;
    // AI 时间窗只提交选过星期的规则，避免空规则被当成「全天放行」
    if (Array.isArray(payload.ai_translate_windows)) {
      payload.ai_translate_windows = payload.ai_translate_windows
        .filter((item) => item && Array.isArray(item.days) && item.days.length)
        .map((item) => ({
          days: [...item.days].map(Number).sort((a, b) => a - b),
          start: item.start || '00:00',
          end: item.end || '24:00',
        }));
    }
    // 后端会把电影 / 剧集目录合并成实际扫描目录
    const data = await saveConfig(payload);
    message.value = (data && data.message) || '已保存';
  } catch (err) {
    error.value = '保存失败：' + (err && err.message ? err.message : err);
  } finally {
    saving.value = false;
  }
}

/**
 * 切换目标语言；至少保留一个，避免出现空配置导致全都不匹配。
 *
 * @param {string} value 语言值
 */
function toggleTargetLanguage(value) {
  if (!Array.isArray(model.target_langs)) model.target_langs = [];
  const index = model.target_langs.indexOf(value);
  if (index >= 0) {
    if (model.target_langs.length <= 1) return
    model.target_langs.splice(index, 1);
  } else {
    model.target_langs.push(value);
  }
}

/**
 * 切换语言优先级的启用状态；重新启用时追加到末尾（优先级最低）。
 *
 * @param {string} value 语言优先级键
 */
function toggleLanguagePriority(value) {
  if (!Array.isArray(model.language_priority)) model.language_priority = [];
  const index = model.language_priority.indexOf(value);
  if (index >= 0) model.language_priority.splice(index, 1);
  else model.language_priority.push(value);
}

/**
 * 切换某个字幕格式的启用状态；重新启用时追加到末尾（优先级最低）。
 *
 * @param {string} value 格式
 */
function toggleFormat(value) {
  if (!Array.isArray(model.format_priority)) model.format_priority = [];
  const index = model.format_priority.indexOf(value);
  if (index >= 0) model.format_priority.splice(index, 1);
  else model.format_priority.push(value);
}

async function runTest(provider) {
  testResult[provider] = '测试中…';
  try {
    const data = await testProvider(provider);
    testResult[provider] = (data && data.message) || '完成';
  } catch (err) {
    testResult[provider] = '失败：' + (err && err.message ? err.message : err);
  }
}

/**
 * 从列表字段里移除指定路径（下拉 chip 的关闭按钮用）。
 *
 * @param {string} field 字段名
 * @param {string} value 要移除的值
 */
function removePath(field, value) {
  model[field] = (model[field] || []).filter((item) => item !== value);
}

onBeforeUnmount(() => {
  stopPollingEncodingBatch();
  stopPollingZhBatch();
});

onMounted(async () => {
  await load();
  // 页面刷新或重新进入时，若后端还有任务在跑，恢复开关与进度显示
  await restoreBatches();
});

// 「我的插件-设置」弹窗的顶部栏通过 ref 调用保存，与页头保存按钮走同一段逻辑
__expose({ save, saving });

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_tab = _resolveComponent("v-tab");
  const _component_v_tabs = _resolveComponent("v-tabs");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_card_text = _resolveComponent("v-card-text");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_card_title = _resolveComponent("v-card-title");
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_textarea = _resolveComponent("v-textarea");
  const _component_v_progress_linear = _resolveComponent("v-progress-linear");

  return (_openBlock(), _createElementBlock("section", _hoisted_1, [
    _createElementVNode("div", _hoisted_2, [
      _cache[113] || (_cache[113] = _createElementVNode("div", null, [
        _createElementVNode("h2", null, "设置"),
        _createElementVNode("p", null, "扫描、媒体服务器、任务队列、字幕来源、语言与命名、代理")
      ], -1)),
      (!__props.hideActions)
        ? (_openBlock(), _createElementBlock("div", _hoisted_3, [
            _createVNode(_component_v_btn, {
              color: "primary",
              loading: saving.value,
              "prepend-icon": "mdi-content-save",
              onClick: save
            }, {
              default: _withCtx(() => [...(_cache[112] || (_cache[112] = [
                _createTextVNode("保存", -1)
              ]))]),
              _: 1
            }, 8, ["loading"])
          ]))
        : _createCommentVNode("", true)
    ]),
    (error.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(error.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    (message.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(message.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    (loading.value)
      ? (_openBlock(), _createElementBlock("div", _hoisted_4, "加载中…"))
      : (_openBlock(), _createElementBlock(_Fragment, { key: 3 }, [
          _createVNode(_component_v_tabs, {
            modelValue: tab.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
            density: "compact",
            "show-arrows": ""
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_tab, { value: "basic" }, {
                default: _withCtx(() => [...(_cache[114] || (_cache[114] = [
                  _createTextVNode("基本", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_v_tab, { value: "library" }, {
                default: _withCtx(() => [...(_cache[115] || (_cache[115] = [
                  _createTextVNode("媒体目录", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_v_tab, { value: "scan" }, {
                default: _withCtx(() => [...(_cache[116] || (_cache[116] = [
                  _createTextVNode("扫描与队列", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_v_tab, { value: "providers" }, {
                default: _withCtx(() => [...(_cache[117] || (_cache[117] = [
                  _createTextVNode("字幕来源", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_v_tab, { value: "language" }, {
                default: _withCtx(() => [...(_cache[118] || (_cache[118] = [
                  _createTextVNode("语言与命名", -1)
                ]))]),
                _: 1
              }),
              _createVNode(_component_v_tab, { value: "network" }, {
                default: _withCtx(() => [...(_cache[119] || (_cache[119] = [
                  _createTextVNode("代理与访问", -1)
                ]))]),
                _: 1
              })
            ]),
            _: 1
          }, 8, ["modelValue"]),
          _withDirectives(_createElementVNode("div", _hoisted_5, [
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_6, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.enabled,
                        "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((model.enabled) = $event)),
                        label: "启用插件",
                        color: "primary",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createElementVNode("div", _hoisted_7, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.dry_run,
                          "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((model.dry_run) = $event)),
                          label: "预演模式",
                          color: "primary",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _createElementVNode("div", _hoisted_8, _toDisplayString(model.dry_run
                    ? '只搜索并选出最优字幕，记录「首选来源」，不下载、不写入媒体库。适合先验证来源配置。'
                    : '会真实下载并写入字幕文件，同时触发媒体服务器刷新。'), 1)
                      ]),
                      _createElementVNode("div", _hoisted_9, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.use_tmdb,
                          "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((model.use_tmdb) = $event)),
                          label: "使用 TMDB 补全信息",
                          color: "primary",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[120] || (_cache[120] = _createElementVNode("div", { class: "switch-hint" }, " 复用 MoviePilot 已配置的 TMDB（无需另填 Key）：补全英文原名、年份与海报， 字幕站多数按英文名或 IMDb 搜索，命中率更高 ", -1))
                      ]),
                      _createVNode(_component_v_switch, {
                        modelValue: model.show_sidebar_nav,
                        "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((model.show_sidebar_nav) = $event)),
                        label: "在侧边栏显示插件入口",
                        color: "primary",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createVNode(_component_v_switch, {
                        modelValue: model.notify,
                        "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((model.notify) = $event)),
                        label: "写入后发送通知",
                        color: "primary",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createVNode(_component_v_switch, {
                        modelValue: model.notify_scan,
                        "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((model.notify_scan) = $event)),
                        label: "扫描完成后发送通知",
                        color: "primary",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createVNode(_component_v_switch, {
                        modelValue: model.run_scan_at_start_up,
                        "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((model.run_scan_at_start_up) = $event)),
                        label: "启动后立即扫描一次",
                        color: "primary",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createElementVNode("div", _hoisted_10, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.enable_browser_fallback,
                          "onUpdate:modelValue": [
                            _cache[8] || (_cache[8] = $event => ((model.enable_browser_fallback) = $event)),
                            loadBrowserStatus
                          ],
                          label: "启用浏览器兜底（最后手段）",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[121] || (_cache[121] = _createElementVNode("div", { class: "switch-hint" }, " HTTP 直连拿不到字幕时才启动 Headless Chrome 打开下载页，再从渲染后的页面里找直链。 部分字幕站有 Cloudflare 验证或需 JS 渲染，直连会失败；开启后由浏览器接管这些情况。 直接复用 MoviePilot 自带的 Chrome 内核，无需额外安装。 浏览器启动较慢（每次 2~5 秒）、占内存，因此只在直连失败时使用 ", -1))
                      ]),
                      (model.enable_browser_fallback)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_11, _toDisplayString(browserStatusText.value), 1))
                        : _createCommentVNode("", true)
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[122] || (_cache[122] = [
                    _createTextVNode("内封中文字幕", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_12, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.probe_embedded,
                        "onUpdate:modelValue": [
                          _cache[9] || (_cache[9] = $event => ((model.probe_embedded) = $event)),
                          loadPgsStatus
                        ],
                        label: "内封中文字幕视为已满足",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[123] || (_cache[123] = _createElementVNode("div", { class: "switch-hint" }, " 读取视频内封字幕轨的语言与标题判断是否有中文；结果会缓存，文件未变化时不重复探测。 关闭后不会识别内封轨，带有内封中字的片子会被当成缺口。 ", -1))
                    ]),
                    _createElementVNode("div", _hoisted_13, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.pgs_ocr,
                        "onUpdate:modelValue": [
                          _cache[10] || (_cache[10] = $event => ((model.pgs_ocr) = $event)),
                          loadPgsStatus
                        ],
                        label: "图形字幕（PGS）无语言标记时做 OCR",
                        "hide-details": "",
                        inset: "",
                        density: "compact",
                        disabled: !model.probe_embedded
                      }, null, 8, ["modelValue", "disabled"]),
                      _cache[124] || (_cache[124] = _createElementVNode("div", { class: "switch-hint" }, " 很多 Rip 的中文字幕是图形字幕、语言标记为 und，只读标记判不出来；开启后会解码几帧字幕画面做 OCR， 认得出中文就不算缺口。开关随「内封中文字幕视为已满足」一起生效。 ", -1)),
                      (model.pgs_ocr && model.probe_embedded)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_14, _toDisplayString(pgsStatusText.value), 1))
                        : _createCommentVNode("", true)
                    ]),
                    _createElementVNode("div", _hoisted_15, [
                      _createElementVNode("div", _hoisted_16, [
                        _cache[126] || (_cache[126] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                        _cache[127] || (_cache[127] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                        _createElementVNode("span", _hoisted_17, [
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: loadPgsStatus
                          }, {
                            default: _withCtx(() => [...(_cache[125] || (_cache[125] = [
                              _createTextVNode("刷新", -1)
                            ]))]),
                            _: 1
                          })
                        ])
                      ]),
                      _createElementVNode("div", _hoisted_18, [
                        _cache[128] || (_cache[128] = _createElementVNode("span", { class: "dep-name" }, "tesseract + chi_sim", -1)),
                        _createElementVNode("span", {
                          class: _normalizeClass(["dep-state", pgsTesseractReady.value ? 'ok' : 'bad'])
                        }, _toDisplayString(pgsTesseractReady.value ? '✓' : '✗'), 3),
                        _createElementVNode("span", _hoisted_19, _toDisplayString(pgsStatus.value.tesseractText || '检测中…'), 1)
                      ]),
                      _createElementVNode("div", _hoisted_20, [
                        _cache[129] || (_cache[129] = _createElementVNode("span", { class: "dep-name" }, "pyav", -1)),
                        _createElementVNode("span", {
                          class: _normalizeClass(["dep-state", pgsStatus.value.pyav ? 'ok' : 'bad'])
                        }, _toDisplayString(pgsStatus.value.pyav ? '✓' : '✗'), 3),
                        _createElementVNode("span", _hoisted_21, _toDisplayString(pgsStatus.value.pyavText || '检测中…'), 1)
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_22, [
                      _cache[130] || (_cache[130] = _createTextVNode(" 当前容器：架构 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((pgsStatus.value && pgsStatus.value.arch) || '未知'), 1),
                      _cache[131] || (_cache[131] = _createTextVNode(" · Python ", -1)),
                      _createElementVNode("code", null, _toDisplayString((pgsStatus.value && pgsStatus.value.python_version) || '未知'), 1),
                      _cache[132] || (_cache[132] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((pgsStatus.value && pgsStatus.value.python_tag) || 'cpXXX'), 1),
                      _cache[133] || (_cache[133] = _createTextVNode(" 与本机架构） ", -1))
                    ]),
                    (model.pgs_ocr && model.probe_embedded)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                          _createElementVNode("div", _hoisted_23, [
                            _createElementVNode("div", _hoisted_24, [
                              _cache[135] || (_cache[135] = _createTextVNode("tesseract + chi_sim ", -1)),
                              (pgsTesseractReady.value)
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[134] || (_cache[134] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_25, [
                              _cache[136] || (_cache[136] = _createElementVNode("div", { class: "cell-label" }, "tesseract + chi_sim 安装目录（图形字幕 OCR 专用）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.pgs_tess_dir,
                                "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((model.pgs_tess_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/tesseract-pgs（留空与「硬字幕检测」共用一份）",
                                onBlur: loadPgsStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_26, _toDisplayString(pgsStatus.value.tesseractText || '检测中…'), 1),
                              _cache[137] || (_cache[137] = _createElementVNode("div", { class: "cell-hint" }, " 这里指的是这块功能自己用的那套 tesseract；留空就跟「硬字幕检测」共用同一份。 想两边各装一份、互不影响，就单独填一个目录再用下面的按钮安装。 ", -1))
                            ]),
                            _createElementVNode("div", _hoisted_27, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: pgsToolBusy.value === 'tesseract',
                                disabled: Boolean(pgsToolBusy.value && pgsToolBusy.value !== 'tesseract'),
                                onClick: _cache[12] || (_cache[12] = $event => (ensureTesseractForPgs('online', model.pgs_tess_dir)))
                              }, {
                                default: _withCtx(() => [...(_cache[138] || (_cache[138] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadPgsStatus
                              }, {
                                default: _withCtx(() => [...(_cache[139] || (_cache[139] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: Boolean(pgsToolBusy.value) || !pgsStatus.value.tesseract,
                                onClick: _cache[13] || (_cache[13] = $event => (uninstallTesseract(model.pgs_tess_dir)))
                              }, {
                                default: _withCtx(() => [...(_cache[140] || (_cache[140] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            _createElementVNode("div", _hoisted_28, [
                              _createElementVNode("div", _hoisted_29, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[14] || (_cache[14] = $event => (toggleGuide('G1-on')))
                                }, [
                                  _cache[141] || (_cache[141] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G1-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_30, [...(_cache[142] || (_cache[142] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("确认容器能访问 "),
                                      _createElementVNode("code", null, "deb.debian.org"),
                                      _createTextVNode("（走系统代理；实测直连只有 ~11KB/s）")
                                    ]),
                                    _createElementVNode("li", null, "点「安装 / 修复」，插件按本机架构与 glibc 选兼容版本，把 tesseract、libtesseract、libleptonica 与 chi_sim 语言包解包到上面的目录"),
                                    _createElementVNode("li", null, "装完自动自检，状态显示「可用 · 目录 · 占用」即完成，容器重建不用重装")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G1-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_31, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[15] || (_cache[15] = $event => (toggleGuide('G1-off')))
                                }, [
                                  _cache[143] || (_cache[143] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G1-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_32, [
                                  _createElementVNode("ol", _hoisted_33, [
                                    _createElementVNode("li", null, [
                                      _cache[144] || (_cache[144] = _createTextVNode(" 在能上网的机器上下载 ", -1)),
                                      _cache[145] || (_cache[145] = _createElementVNode("code", null, "chi_sim.traineddata", -1)),
                                      _cache[146] || (_cache[146] = _createTextVNode(" （", -1)),
                                      _cache[147] || (_cache[147] = _createElementVNode("a", {
                                        href: "https://github.com/tesseract-ocr/tessdata_fast/raw/main/chi_sim.traineddata",
                                        target: "_blank",
                                        rel: "noopener"
                                      }, "tessdata_fast", -1)),
                                      _cache[148] || (_cache[148] = _createTextVNode(" / ", -1)),
                                      _cache[149] || (_cache[149] = _createElementVNode("a", {
                                        href: "https://github.com/tesseract-ocr/tessdata/raw/main/chi_sim.traineddata",
                                        target: "_blank",
                                        rel: "noopener"
                                      }, "tessdata", -1)),
                                      _cache[150] || (_cache[150] = _createTextVNode("）， 放进 ", -1)),
                                      _createElementVNode("code", null, _toDisplayString((pgsStatus.value && pgsStatus.value.tessdata) || ((model.hardsub_dir || '/config/tools/tesseract') + '/tessdata')), 1)
                                    ]),
                                    _cache[151] || (_cache[151] = _createElementVNode("li", null, [
                                      _createTextVNode("可执行文件与库仍需自备：从 Debian "),
                                      _createElementVNode("code", null, ".deb"),
                                      _createTextVNode(" 解包到上面的目录，或先在能联网的环境装一次再把整个目录拷过来")
                                    ], -1)),
                                    _cache[152] || (_cache[152] = _createElementVNode("li", null, "点「刷新状态」确认显示「可用」；语言包是纯数据，跨架构可直接复用", -1))
                                  ])
                                ], 512), [
                                  [_vShow, guideOpen['G1-off']]
                                ])
                              ])
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_34, [
                            _createElementVNode("div", _hoisted_35, [
                              _cache[154] || (_cache[154] = _createTextVNode("pyav ", -1)),
                              (pgsStatus.value.pyav)
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[153] || (_cache[153] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_36, [
                              _cache[155] || (_cache[155] = _createElementVNode("div", { class: "cell-label" }, "pyav 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.pyav_dir,
                                "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((model.pyav_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/subtitlepgs",
                                onBlur: loadPgsStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_37, _toDisplayString(pgsStatus.value.pyavText || '检测中…'), 1)
                            ]),
                            _createElementVNode("div", _hoisted_38, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: pgsToolBusy.value === 'pyav',
                                disabled: Boolean(pgsToolBusy.value && pgsToolBusy.value !== 'pyav'),
                                onClick: _cache[17] || (_cache[17] = $event => (installPyav('online')))
                              }, {
                                default: _withCtx(() => [...(_cache[156] || (_cache[156] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadPgsStatus
                              }, {
                                default: _withCtx(() => [...(_cache[157] || (_cache[157] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: Boolean(pgsToolBusy.value) || !pgsStatus.value.pyav,
                                onClick: uninstallPyav
                              }, {
                                default: _withCtx(() => [...(_cache[158] || (_cache[158] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            _createElementVNode("div", _hoisted_39, [
                              _createElementVNode("div", _hoisted_40, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[18] || (_cache[18] = $event => (toggleGuide('G2-on')))
                                }, [
                                  _cache[159] || (_cache[159] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G2-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_41, [...(_cache[160] || (_cache[160] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("容器能访问 pypi.org 时直接点「安装 / 修复」，插件用 "),
                                      _createElementVNode("code", null, "uv pip"),
                                      _createTextVNode(" → "),
                                      _createElementVNode("code", null, "pip"),
                                      _createTextVNode(" 把 pyav 装到上面的目录")
                                    ]),
                                    _createElementVNode("li", null, [
                                      _createTextVNode("pyav 自带 ffmpeg 动态库（"),
                                      _createElementVNode("code", null, "av.libs"),
                                      _createTextVNode("），体积约 110MB，装完自动试导入确认可用")
                                    ])
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G2-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_42, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[19] || (_cache[19] = $event => (toggleGuide('G2-off')))
                                }, [
                                  _cache[161] || (_cache[161] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G2-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_43, [...(_cache[162] || (_cache[162] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("在能上网的机器上执行 "),
                                      _createElementVNode("code", null, "pip download av"),
                                      _createTextVNode("，得到与容器架构、Python 版本匹配的 wheel")
                                    ]),
                                    _createElementVNode("li", null, [
                                      _createTextVNode("把 "),
                                      _createElementVNode("code", null, ".whl"),
                                      _createTextVNode(" 放进上面的安装目录，再点一次「安装 / 修复」——联网失败会自动改用目录内的 whl")
                                    ]),
                                    _createElementVNode("li", null, "点「刷新状态」确认显示版本号与占用，即为可用")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G2-off']]
                                ])
                              ])
                            ])
                          ]),
                          (pgsToolMessage.value)
                            ? (_openBlock(), _createBlock(_component_v_alert, {
                                key: 0,
                                type: pgsToolOk.value ? 'success' : 'error',
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2",
                                style: {"white-space":"pre-line"}
                              }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(pgsToolMessage.value), 1)
                                ]),
                                _: 1
                              }, 8, ["type"]))
                            : _createCommentVNode("", true)
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[163] || (_cache[163] = [
                    _createTextVNode("硬字幕检测", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_44, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.hardsub_detect,
                        "onUpdate:modelValue": [
                          _cache[20] || (_cache[20] = $event => ((model.hardsub_detect) = $event)),
                          loadTesseractStatus
                        ],
                        label: "检测硬字幕（烧录字幕）中文",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[164] || (_cache[164] = _createElementVNode("div", { class: "switch-hint" }, [
                        _createTextVNode(" 外挂与内封都没有中字时，抽样画面用 OCR 判断是否已带中文字幕；命中则不再算作缺口， 避免硬字幕片被反复判缺、反复去下载。"),
                        _createElementVNode("strong", null, "不产出字幕文件"),
                        _createTextVNode("，只做「有没有中字」的判定。 与上方的「内封中文字幕」互相独立：两个开关各管各的，tesseract 只是两边共用的一件工具。 "),
                        _createElementVNode("br"),
                        _createTextVNode("已有外挂或内封中文字幕的影片不会做硬字幕扫描（有中字就不算缺口，抽帧纯属浪费）。 ")
                      ], -1))
                    ]),
                    (model.hardsub_detect)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_45, [
                          _createVNode(_component_v_switch, {
                            modelValue: model.hardsub_new_only,
                            "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((model.hardsub_new_only) = $event)),
                            label: "只扫描新入库影片的硬字幕",
                            "hide-details": "",
                            inset: "",
                            density: "compact"
                          }, null, 8, ["modelValue"]),
                          _cache[165] || (_cache[165] = _createElementVNode("div", { class: "switch-hint" }, " 开启（默认）：已有硬字幕结论的老影片不再重复抽帧，只处理新入库的文件； 关闭：每次扫描都对仍缺中字的影片重新抽帧，结果更及时但整盘扫描会慢很多。 ", -1))
                        ]))
                      : _createCommentVNode("", true),
                    (model.hardsub_detect)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_46, [
                          _createElementVNode("div", _hoisted_47, [
                            _cache[166] || (_cache[166] = _createElementVNode("div", { class: "cell-label" }, "抽样帧数", -1)),
                            _createVNode(_component_v_text_field, {
                              modelValue: model.hardsub_samples,
                              "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((model.hardsub_samples) = $event)),
                              modelModifiers: { number: true },
                              type: "number",
                              min: "4",
                              max: "200",
                              density: "compact",
                              variant: "outlined",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _cache[167] || (_cache[167] = _createElementVNode("div", { class: "cell-hint" }, " 沿整部片均匀抽取多少帧做 OCR；抽得越多越准也越慢，每部约 15~40 秒 ", -1))
                          ]),
                          _createElementVNode("div", _hoisted_48, [
                            _cache[168] || (_cache[168] = _createElementVNode("div", { class: "cell-label" }, "命中帧数阈值", -1)),
                            _createVNode(_component_v_text_field, {
                              modelValue: model.hardsub_min_hits,
                              "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((model.hardsub_min_hits) = $event)),
                              modelModifiers: { number: true },
                              type: "number",
                              min: "1",
                              max: "50",
                              density: "compact",
                              variant: "outlined",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _cache[169] || (_cache[169] = _createElementVNode("div", { class: "cell-hint" }, " 识别到多少帧是中文台词才判为「已有中文字幕」；达到阈值即提前结束检测 ", -1))
                          ])
                        ]))
                      : _createCommentVNode("", true),
                    _createElementVNode("div", _hoisted_49, [
                      _createElementVNode("div", _hoisted_50, [
                        _cache[171] || (_cache[171] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                        _cache[172] || (_cache[172] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                        _createElementVNode("span", _hoisted_51, [
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: loadTesseractStatus
                          }, {
                            default: _withCtx(() => [...(_cache[170] || (_cache[170] = [
                              _createTextVNode("刷新", -1)
                            ]))]),
                            _: 1
                          })
                        ])
                      ]),
                      _createElementVNode("div", _hoisted_52, [
                        _cache[173] || (_cache[173] = _createElementVNode("span", { class: "dep-name" }, "tesseract + chi_sim", -1)),
                        _createElementVNode("span", {
                          class: _normalizeClass(["dep-state", tesseractStatus.value && tesseractStatus.value.available ? 'ok' : 'bad'])
                        }, _toDisplayString(tesseractStatus.value && tesseractStatus.value.available ? '✓' : '✗'), 3),
                        _createElementVNode("span", _hoisted_53, _toDisplayString(tesseractStatusText.value), 1)
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_54, [
                      _cache[174] || (_cache[174] = _createTextVNode(" 当前容器：架构 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((tesseractStatus.value && tesseractStatus.value.wheel_arch) || '未知'), 1),
                      _cache[175] || (_cache[175] = _createTextVNode(" · Python ", -1)),
                      _createElementVNode("code", null, _toDisplayString((tesseractStatus.value && tesseractStatus.value.python_version) || '未知'), 1),
                      _cache[176] || (_cache[176] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((tesseractStatus.value && tesseractStatus.value.python_tag) || 'cpXXX'), 1),
                      _cache[177] || (_cache[177] = _createTextVNode(" 与本机架构） ", -1))
                    ]),
                    (model.hardsub_detect)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_55, [
                          _createElementVNode("div", _hoisted_56, [
                            _cache[179] || (_cache[179] = _createTextVNode("tesseract 安装目录 ", -1)),
                            (tesseractStatus.value && tesseractStatus.value.available)
                              ? (_openBlock(), _createBlock(_component_v_chip, {
                                  key: 0,
                                  color: "success",
                                  size: "small",
                                  variant: "tonal"
                                }, {
                                  default: _withCtx(() => [...(_cache[178] || (_cache[178] = [
                                    _createTextVNode("已就绪", -1)
                                  ]))]),
                                  _: 1
                                }))
                              : _createCommentVNode("", true)
                          ]),
                          _createVNode(_component_v_text_field, {
                            modelValue: model.hardsub_dir,
                            "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((model.hardsub_dir) = $event)),
                            density: "compact",
                            variant: "outlined",
                            "hide-details": "",
                            placeholder: "/config/tools/tesseract",
                            onBlur: loadTesseractStatus
                          }, null, 8, ["modelValue"]),
                          _createElementVNode("div", _hoisted_57, _toDisplayString(tesseractStatusText.value), 1)
                        ]))
                      : _createCommentVNode("", true),
                    (model.hardsub_detect)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_58, [
                          _createVNode(_component_v_btn, {
                            color: "primary",
                            variant: "flat",
                            "prepend-icon": "mdi-download-box",
                            size: "small",
                            loading: tesseractInstalling.value,
                            onClick: installTesseract
                          }, {
                            default: _withCtx(() => [...(_cache[180] || (_cache[180] = [
                              _createTextVNode("安装 / 修复", -1)
                            ]))]),
                            _: 1
                          }, 8, ["loading"]),
                          _createVNode(_component_v_btn, {
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: loadTesseractStatus
                          }, {
                            default: _withCtx(() => [...(_cache[181] || (_cache[181] = [
                              _createTextVNode("刷新状态", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode(_component_v_btn, {
                            variant: "text",
                            color: "error",
                            size: "x-small",
                            disabled: tesseractInstalling.value || !tesseractStatus.value || !tesseractStatus.value.available,
                            onClick: _cache[25] || (_cache[25] = $event => (uninstallTesseract(model.hardsub_dir)))
                          }, {
                            default: _withCtx(() => [...(_cache[182] || (_cache[182] = [
                              _createTextVNode("卸载", -1)
                            ]))]),
                            _: 1
                          }, 8, ["disabled"])
                        ]))
                      : _createCommentVNode("", true),
                    (tesseractMessage.value)
                      ? (_openBlock(), _createBlock(_component_v_alert, {
                          key: 4,
                          type: tesseractOk.value ? 'success' : 'error',
                          variant: "tonal",
                          density: "compact",
                          class: "mt-2",
                          style: {"white-space":"pre-line"}
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(tesseractMessage.value), 1)
                          ]),
                          _: 1
                        }, 8, ["type"]))
                      : _createCommentVNode("", true),
                    (model.hardsub_detect && tesseractStatus.value && tesseractStatus.value.system_available)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_59, " 检测到系统内已有 tesseract（" + _toDisplayString(tesseractStatus.value.system_version) + "），但它装在系统目录， 容器重启后会丢失；建议点「安装 / 修复」换到上面的持久化目录。 ", 1))
                      : _createCommentVNode("", true),
                    (model.hardsub_detect)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_60, [
                          _createElementVNode("div", _hoisted_61, [
                            _createElementVNode("div", {
                              class: "install-guide__acc-head",
                              onClick: _cache[26] || (_cache[26] = $event => (toggleGuide('G3-on')))
                            }, [
                              _cache[183] || (_cache[183] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                              _createVNode(_component_v_icon, { size: "18" }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(guideOpen['G3-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                ]),
                                _: 1
                              })
                            ]),
                            _withDirectives(_createElementVNode("div", _hoisted_62, [
                              _createElementVNode("ol", _hoisted_63, [
                                _cache[186] || (_cache[186] = _createElementVNode("li", null, [
                                  _createTextVNode("确认容器能访问 "),
                                  _createElementVNode("code", null, "deb.debian.org"),
                                  _createTextVNode("（走系统代理；实测直连只有 ~11KB/s）")
                                ], -1)),
                                _createElementVNode("li", null, [
                                  _cache[184] || (_cache[184] = _createTextVNode(" 点「安装 / 修复」：插件从 Debian 官方仓库下载 .deb 解包到上面的目录， 按当前架构 ", -1)),
                                  _createElementVNode("code", null, _toDisplayString((tesseractStatus.value && tesseractStatus.value.arch) || '—'), 1),
                                  _cache[185] || (_cache[185] = _createTextVNode(" （x86_64→amd64、ARM64→arm64、ARM32→armhf）选包，并按 glibc 校验版本 （新版本可能要求更高 glibc，如 5.5.4 需 GLIBC_2.43，装前会退回兼容版本且保证二进制与库同版本） ", -1))
                                ]),
                                _cache[187] || (_cache[187] = _createElementVNode("li", null, "chi_sim 语言包优先安装；装完自动自检，状态显示「可用」即完成，容器重建不用重装", -1))
                              ])
                            ], 512), [
                              [_vShow, guideOpen['G3-on']]
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_64, [
                            _createElementVNode("div", {
                              class: "install-guide__acc-head",
                              onClick: _cache[27] || (_cache[27] = $event => (toggleGuide('G3-off')))
                            }, [
                              _cache[188] || (_cache[188] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                              _createVNode(_component_v_icon, { size: "18" }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(guideOpen['G3-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                ]),
                                _: 1
                              })
                            ]),
                            _withDirectives(_createElementVNode("div", _hoisted_65, [
                              _createElementVNode("ol", _hoisted_66, [
                                _createElementVNode("li", null, [
                                  _cache[189] || (_cache[189] = _createTextVNode(" 手动下载 ", -1)),
                                  _cache[190] || (_cache[190] = _createElementVNode("code", null, "chi_sim.traineddata", -1)),
                                  _cache[191] || (_cache[191] = _createTextVNode(" （", -1)),
                                  _cache[192] || (_cache[192] = _createElementVNode("a", {
                                    href: "https://github.com/tesseract-ocr/tessdata_fast/raw/main/chi_sim.traineddata",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "tessdata_fast", -1)),
                                  _cache[193] || (_cache[193] = _createTextVNode(" / ", -1)),
                                  _cache[194] || (_cache[194] = _createElementVNode("a", {
                                    href: "https://github.com/tesseract-ocr/tessdata/raw/main/chi_sim.traineddata",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "tessdata", -1)),
                                  _cache[195] || (_cache[195] = _createTextVNode("）， 放到 ", -1)),
                                  _createElementVNode("code", null, _toDisplayString((tesseractStatus.value && tesseractStatus.value.tessdata) || '/config/tools/tesseract/tessdata'), 1)
                                ]),
                                _cache[196] || (_cache[196] = _createElementVNode("li", null, [
                                  _createTextVNode("可执行文件与库仍需自备：从 Debian "),
                                  _createElementVNode("code", null, ".deb"),
                                  _createTextVNode(" 解包到上面的目录，或先在能联网的环境装一次再把整个目录拷过来")
                                ], -1)),
                                _cache[197] || (_cache[197] = _createElementVNode("li", null, "点「刷新状态」确认显示「可用」；语言包是纯数据，跨架构可直接复用", -1))
                              ])
                            ], 512), [
                              [_vShow, guideOpen['G3-off']]
                            ])
                          ])
                        ]))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[198] || (_cache[198] = [
                    _createTextVNode("时间轴校正", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _cache[245] || (_cache[245] = _createElementVNode("div", { class: "hint-block" }, "把「哪里有声音」比对音轨或内封字幕，算出字幕整体偏移与帧率偏差并自动修正；只应用高置信度结果，其余仅记录。", -1)),
                    _createElementVNode("div", _hoisted_67, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.fix_time_line,
                        "onUpdate:modelValue": _cache[28] || (_cache[28] = $event => ((model.fix_time_line) = $event)),
                        label: "开启字幕时间轴校正",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[199] || (_cache[199] = _createElementVNode("div", { class: "switch-hint" }, "补齐字幕后自动校准时间轴，也可在媒体库详情里手动调轴；关闭后下方参数与依赖都收起来", -1))
                    ]),
                    (model.fix_time_line)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                          _createElementVNode("div", _hoisted_68, [
                            _createElementVNode("div", _hoisted_69, [
                              _cache[200] || (_cache[200] = _createElementVNode("div", { class: "cell-label" }, "最大偏移（秒）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.timeline_max_offset,
                                "onUpdate:modelValue": _cache[29] || (_cache[29] = $event => ((model.timeline_max_offset) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[201] || (_cache[201] = _createElementVNode("div", { class: "cell-hint" }, "超出此范围视为对错了片，直接放弃", -1))
                            ]),
                            _createElementVNode("div", _hoisted_70, [
                              _cache[202] || (_cache[202] = _createElementVNode("div", { class: "cell-label" }, "最小偏移（秒）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.timeline_min_offset,
                                "onUpdate:modelValue": _cache[30] || (_cache[30] = $event => ((model.timeline_min_offset) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                step: "0.1",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[203] || (_cache[203] = _createElementVNode("div", { class: "cell-hint" }, "小于此值视为本来就对得上，不做微调", -1))
                            ]),
                            _createElementVNode("div", _hoisted_71, [
                              _cache[204] || (_cache[204] = _createElementVNode("div", { class: "cell-label" }, "分析缓存有效期（小时）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.cache_ttl,
                                "onUpdate:modelValue": _cache[31] || (_cache[31] = $event => ((model.cache_ttl) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[205] || (_cache[205] = _createElementVNode("div", { class: "cell-hint" }, "音轨特征缓存多久清理；0 表示不自动清理", -1))
                            ]),
                            _createElementVNode("div", _hoisted_72, [
                              _cache[206] || (_cache[206] = _createElementVNode("div", { class: "cell-label" }, "调轴线程数", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.timeline_threads,
                                "onUpdate:modelValue": _cache[32] || (_cache[32] = $event => ((model.timeline_threads) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[207] || (_cache[207] = _createElementVNode("div", { class: "cell-hint" }, "同时处理几个视频；每个都要解码音轨", -1))
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_73, [
                            _createElementVNode("div", _hoisted_74, [
                              _cache[209] || (_cache[209] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                              _cache[210] || (_cache[210] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                              _createElementVNode("span", _hoisted_75, [
                                _createVNode(_component_v_btn, {
                                  size: "x-small",
                                  variant: "text",
                                  "prepend-icon": "mdi-refresh",
                                  onClick: loadTimelibStatus
                                }, {
                                  default: _withCtx(() => [...(_cache[208] || (_cache[208] = [
                                    _createTextVNode("刷新", -1)
                                  ]))]),
                                  _: 1
                                })
                              ])
                            ]),
                            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList((timelibStatus.value && timelibStatus.value.items) || [], (item) => {
                              return (_openBlock(), _createElementBlock("div", {
                                key: item.name,
                                class: "dep-row"
                              }, [
                                _createElementVNode("span", _hoisted_76, _toDisplayString(item.name), 1),
                                _createElementVNode("span", {
                                  class: _normalizeClass(["dep-state", item.available ? 'ok' : 'bad'])
                                }, _toDisplayString(item.available ? '✓' : '✗'), 3),
                                _createElementVNode("span", _hoisted_77, _toDisplayString(timelineItemText(item.name)), 1)
                              ]))
                            }), 128))
                          ]),
                          _createElementVNode("div", _hoisted_78, [
                            _cache[211] || (_cache[211] = _createTextVNode(" 当前容器：架构 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((timelibStatus.value && timelibStatus.value.arch) || '未知'), 1),
                            _cache[212] || (_cache[212] = _createTextVNode(" · Python ", -1)),
                            _createElementVNode("code", null, _toDisplayString((timelibStatus.value && timelibStatus.value.python_version) || '未知'), 1),
                            _cache[213] || (_cache[213] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((timelibStatus.value && timelibStatus.value.python_tag) || 'cpXXX'), 1),
                            _cache[214] || (_cache[214] = _createTextVNode(" 与本机架构） ", -1))
                          ]),
                          (timelibMessage.value)
                            ? (_openBlock(), _createBlock(_component_v_alert, {
                                key: 0,
                                type: timelibOk.value ? 'success' : 'error',
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2",
                                style: {"white-space":"pre-line"}
                              }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(timelibMessage.value), 1)
                                ]),
                                _: 1
                              }, 8, ["type"]))
                            : _createCommentVNode("", true)
                        ], 64))
                      : _createCommentVNode("", true),
                    (model.fix_time_line)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                          _createElementVNode("div", _hoisted_79, [
                            _createElementVNode("div", _hoisted_80, [
                              _cache[216] || (_cache[216] = _createTextVNode("pysubs2 ", -1)),
                              (timelineItemReady('pysubs2'))
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[215] || (_cache[215] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_81, [
                              _cache[217] || (_cache[217] = _createElementVNode("div", { class: "cell-label" }, "pysubs2 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.pysubs2_dir,
                                "onUpdate:modelValue": _cache[33] || (_cache[33] = $event => ((model.pysubs2_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/pysubs2",
                                onBlur: loadTimelibStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_82, _toDisplayString(timelineItemText('pysubs2')), 1)
                            ]),
                            _createElementVNode("div", _hoisted_83, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: timelibBusy.value === 'pysubs2',
                                disabled: Boolean(timelibBusy.value && timelibBusy.value !== 'pysubs2'),
                                onClick: _cache[34] || (_cache[34] = $event => (installTimelineLib('pysubs2', 'online')))
                              }, {
                                default: _withCtx(() => [...(_cache[218] || (_cache[218] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadTimelibStatus
                              }, {
                                default: _withCtx(() => [...(_cache[219] || (_cache[219] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: Boolean(timelibBusy.value) || !timelineItemReady('pysubs2'),
                                onClick: _cache[35] || (_cache[35] = $event => (uninstallTimelineLib('pysubs2')))
                              }, {
                                default: _withCtx(() => [...(_cache[220] || (_cache[220] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            _createElementVNode("div", _hoisted_84, [
                              _createElementVNode("div", _hoisted_85, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[36] || (_cache[36] = $event => (toggleGuide('G4-on')))
                                }, [
                                  _cache[221] || (_cache[221] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G4-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_86, [...(_cache[222] || (_cache[222] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("容器能访问 pypi.org 时点「安装 / 修复」，插件用 "),
                                      _createElementVNode("code", null, "uv pip"),
                                      _createTextVNode(" → "),
                                      _createElementVNode("code", null, "pip"),
                                      _createTextVNode(" 把它装到上面的目录")
                                    ]),
                                    _createElementVNode("li", null, "装完自动清除旧的导入缓存并试导入，状态显示「可用 · 版本 · 目录 · 占用」即完成")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G4-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_87, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[37] || (_cache[37] = $event => (toggleGuide('G4-off')))
                                }, [
                                  _cache[223] || (_cache[223] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G4-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_88, [...(_cache[224] || (_cache[224] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("在能上网的机器上执行 "),
                                      _createElementVNode("code", null, "pip install pysubs2"),
                                      _createTextVNode("，取与容器架构、Python 版本匹配的 wheel")
                                    ]),
                                    _createElementVNode("li", null, [
                                      _createTextVNode("把 "),
                                      _createElementVNode("code", null, ".whl"),
                                      _createTextVNode(" 放进上面的安装目录，再点一次「安装 / 修复」——联网失败会自动改用目录内的 whl")
                                    ]),
                                    _createElementVNode("li", null, "纯 Python，无额外依赖；时间轴校正必需")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G4-off']]
                                ])
                              ])
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_89, [
                            _createElementVNode("div", _hoisted_90, [
                              _cache[226] || (_cache[226] = _createTextVNode("webrtcvad-wheels ", -1)),
                              (timelineItemReady('webrtcvad-wheels'))
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[225] || (_cache[225] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_91, [
                              _cache[227] || (_cache[227] = _createElementVNode("div", { class: "cell-label" }, "webrtcvad-wheels 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.webrtcvad_dir,
                                "onUpdate:modelValue": _cache[38] || (_cache[38] = $event => ((model.webrtcvad_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/webrtcvad-wheels",
                                onBlur: loadTimelibStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_92, _toDisplayString(timelineItemText('webrtcvad-wheels')), 1)
                            ]),
                            _createElementVNode("div", _hoisted_93, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: timelibBusy.value === 'webrtcvad-wheels',
                                disabled: Boolean(timelibBusy.value && timelibBusy.value !== 'webrtcvad-wheels'),
                                onClick: _cache[39] || (_cache[39] = $event => (installTimelineLib('webrtcvad-wheels', 'online')))
                              }, {
                                default: _withCtx(() => [...(_cache[228] || (_cache[228] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadTimelibStatus
                              }, {
                                default: _withCtx(() => [...(_cache[229] || (_cache[229] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: Boolean(timelibBusy.value) || !timelineItemReady('webrtcvad-wheels'),
                                onClick: _cache[40] || (_cache[40] = $event => (uninstallTimelineLib('webrtcvad-wheels')))
                              }, {
                                default: _withCtx(() => [...(_cache[230] || (_cache[230] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            _createElementVNode("div", _hoisted_94, [
                              _createElementVNode("div", _hoisted_95, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[41] || (_cache[41] = $event => (toggleGuide('G5-on')))
                                }, [
                                  _cache[231] || (_cache[231] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G5-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_96, [...(_cache[232] || (_cache[232] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("容器能访问 pypi.org 时点「安装 / 修复」，插件用 "),
                                      _createElementVNode("code", null, "uv pip"),
                                      _createTextVNode(" → "),
                                      _createElementVNode("code", null, "pip"),
                                      _createTextVNode(" 把它装到上面的目录")
                                    ]),
                                    _createElementVNode("li", null, "装完自动清除旧的导入缓存并试导入，状态显示「可用 · 版本 · 目录 · 占用」即完成")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G5-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_97, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[42] || (_cache[42] = $event => (toggleGuide('G5-off')))
                                }, [
                                  _cache[233] || (_cache[233] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G5-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_98, [...(_cache[234] || (_cache[234] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("在能上网的机器上执行 "),
                                      _createElementVNode("code", null, "pip download webrtcvad-wheels"),
                                      _createTextVNode("，取与容器架构、Python 版本匹配的 wheel")
                                    ]),
                                    _createElementVNode("li", null, [
                                      _createTextVNode("把 "),
                                      _createElementVNode("code", null, ".whl"),
                                      _createTextVNode(" 放进上面的安装目录，再点一次「安装 / 修复」——联网失败会自动改用目录内的 whl")
                                    ]),
                                    _createElementVNode("li", null, "导入名仍是 webrtcvad；必须用预编译版，原包要编译 C 扩展")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G5-off']]
                                ])
                              ])
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_99, [
                            _createElementVNode("div", _hoisted_100, [
                              _cache[236] || (_cache[236] = _createTextVNode("numpy ", -1)),
                              (timelineItemReady('numpy'))
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[235] || (_cache[235] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_101, [
                              _cache[237] || (_cache[237] = _createElementVNode("div", { class: "cell-label" }, "numpy 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.numpy_dir,
                                "onUpdate:modelValue": _cache[43] || (_cache[43] = $event => ((model.numpy_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/numpy",
                                onBlur: loadTimelibStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_102, _toDisplayString(timelineItemText('numpy')), 1)
                            ]),
                            _createElementVNode("div", _hoisted_103, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: timelibBusy.value === 'numpy',
                                disabled: Boolean(timelibBusy.value && timelibBusy.value !== 'numpy'),
                                onClick: _cache[44] || (_cache[44] = $event => (installTimelineLib('numpy', 'online')))
                              }, {
                                default: _withCtx(() => [...(_cache[238] || (_cache[238] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading", "disabled"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadTimelibStatus
                              }, {
                                default: _withCtx(() => [...(_cache[239] || (_cache[239] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: Boolean(timelibBusy.value) || !timelineItemReady('numpy'),
                                onClick: _cache[45] || (_cache[45] = $event => (uninstallTimelineLib('numpy')))
                              }, {
                                default: _withCtx(() => [...(_cache[240] || (_cache[240] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            _createElementVNode("div", _hoisted_104, [
                              _createElementVNode("div", _hoisted_105, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[46] || (_cache[46] = $event => (toggleGuide('G6-on')))
                                }, [
                                  _cache[241] || (_cache[241] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G6-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_106, [...(_cache[242] || (_cache[242] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("容器能访问 pypi.org 时点「安装 / 修复」，插件用 "),
                                      _createElementVNode("code", null, "uv pip"),
                                      _createTextVNode(" → "),
                                      _createElementVNode("code", null, "pip"),
                                      _createTextVNode(" 把它装到上面的目录")
                                    ]),
                                    _createElementVNode("li", null, "装完自动清除旧的导入缓存并试导入，状态显示「可用 · 版本 · 目录 · 占用」即完成")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G6-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_107, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[47] || (_cache[47] = $event => (toggleGuide('G6-off')))
                                }, [
                                  _cache[243] || (_cache[243] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G6-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_108, [...(_cache[244] || (_cache[244] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createTextVNode("在能上网的机器上执行 "),
                                      _createElementVNode("code", null, "pip download numpy"),
                                      _createTextVNode("，取与容器架构、Python 版本匹配的 wheel")
                                    ]),
                                    _createElementVNode("li", null, [
                                      _createTextVNode("把 "),
                                      _createElementVNode("code", null, ".whl"),
                                      _createTextVNode(" 放进上面的安装目录，再点一次「安装 / 修复」——联网失败会自动改用目录内的 whl")
                                    ]),
                                    _createElementVNode("li", null, "多数环境自带；缺失只影响精度与速度，不会让调轴完全不可用")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G6-off']]
                                ])
                              ])
                            ])
                          ])
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[246] || (_cache[246] = [
                    _createTextVNode("压缩包解码", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_109, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.enable_7z,
                        "onUpdate:modelValue": [
                          _cache[48] || (_cache[48] = $event => ((model.enable_7z) = $event)),
                          loadSevenZipStatus
                        ],
                        label: "启用 py7zr 兜底（可选）",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[247] || (_cache[247] = _createElementVNode("div", { class: "switch-hint" }, " zip / rar / 7z 默认都能解，无需任何设置（7z 走系统自带的 unar）。 只有 unar 解不开某些特殊 7z 时，才需要打开此开关并安装 py7zr 作为备用解码器。 ", -1))
                    ]),
                    _createElementVNode("div", _hoisted_110, [
                      _createElementVNode("div", _hoisted_111, [
                        _cache[249] || (_cache[249] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                        _cache[250] || (_cache[250] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                        _createElementVNode("span", _hoisted_112, [
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: loadSevenZipStatus
                          }, {
                            default: _withCtx(() => [...(_cache[248] || (_cache[248] = [
                              _createTextVNode("刷新", -1)
                            ]))]),
                            _: 1
                          })
                        ])
                      ]),
                      _createElementVNode("div", _hoisted_113, [
                        _cache[251] || (_cache[251] = _createElementVNode("span", { class: "dep-name" }, "py7zr", -1)),
                        _createElementVNode("span", {
                          class: _normalizeClass(["dep-state", sevenZipStatus.value && sevenZipStatus.value.available ? 'ok' : 'bad'])
                        }, _toDisplayString(sevenZipStatus.value && sevenZipStatus.value.available ? '✓' : '✗'), 3),
                        _createElementVNode("span", _hoisted_114, _toDisplayString(sevenZipStatusText.value), 1)
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_115, [
                      _cache[252] || (_cache[252] = _createTextVNode(" 当前容器：架构 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((sevenZipStatus.value && sevenZipStatus.value.arch) || '未知'), 1),
                      _cache[253] || (_cache[253] = _createTextVNode(" · Python ", -1)),
                      _createElementVNode("code", null, _toDisplayString((sevenZipStatus.value && sevenZipStatus.value.python_version) || '未知'), 1),
                      _cache[254] || (_cache[254] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                      _createElementVNode("code", null, _toDisplayString((sevenZipStatus.value && sevenZipStatus.value.python_tag) || 'cpXXX'), 1),
                      _cache[255] || (_cache[255] = _createTextVNode(" 与本机架构） ", -1))
                    ]),
                    (model.enable_7z)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_116, [
                          _createElementVNode("div", _hoisted_117, [
                            _cache[257] || (_cache[257] = _createTextVNode("py7zr 安装目录 ", -1)),
                            (sevenZipStatus.value && sevenZipStatus.value.installed)
                              ? (_openBlock(), _createBlock(_component_v_chip, {
                                  key: 0,
                                  color: "success",
                                  size: "small",
                                  variant: "tonal"
                                }, {
                                  default: _withCtx(() => [...(_cache[256] || (_cache[256] = [
                                    _createTextVNode("已就绪", -1)
                                  ]))]),
                                  _: 1
                                }))
                              : _createCommentVNode("", true)
                          ]),
                          _createVNode(_component_v_text_field, {
                            modelValue: model.py7zr_dir,
                            "onUpdate:modelValue": _cache[49] || (_cache[49] = $event => ((model.py7zr_dir) = $event)),
                            density: "compact",
                            variant: "outlined",
                            "hide-details": "",
                            placeholder: "/config/tools/py7zr",
                            onBlur: loadSevenZipStatus
                          }, null, 8, ["modelValue"]),
                          _createElementVNode("div", _hoisted_118, _toDisplayString(sevenZipStatusText.value), 1)
                        ]))
                      : _createCommentVNode("", true),
                    (model.enable_7z)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_119, [
                          _createVNode(_component_v_btn, {
                            color: "primary",
                            variant: "flat",
                            "prepend-icon": "mdi-download-box",
                            size: "small",
                            loading: installing.value,
                            onClick: installPy7zr
                          }, {
                            default: _withCtx(() => [...(_cache[258] || (_cache[258] = [
                              _createTextVNode("安装 / 修复", -1)
                            ]))]),
                            _: 1
                          }, 8, ["loading"]),
                          _createVNode(_component_v_btn, {
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: loadSevenZipStatus
                          }, {
                            default: _withCtx(() => [...(_cache[259] || (_cache[259] = [
                              _createTextVNode("刷新状态", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode(_component_v_btn, {
                            variant: "text",
                            color: "error",
                            size: "x-small",
                            disabled: installing.value || !sevenZipStatus.value || !sevenZipStatus.value.available,
                            onClick: uninstallPy7zr
                          }, {
                            default: _withCtx(() => [...(_cache[260] || (_cache[260] = [
                              _createTextVNode("卸载", -1)
                            ]))]),
                            _: 1
                          }, 8, ["disabled"]),
                          (sevenZipStatus.value && sevenZipStatus.value.wheel_count)
                            ? (_openBlock(), _createElementBlock("span", _hoisted_120, " 目录内有 " + _toDisplayString(sevenZipStatus.value.wheel_count) + " 个 whl 待安装 ", 1))
                            : _createCommentVNode("", true)
                        ]))
                      : _createCommentVNode("", true),
                    (installMessage.value)
                      ? (_openBlock(), _createBlock(_component_v_alert, {
                          key: 2,
                          type: installOk.value ? 'success' : 'error',
                          variant: "tonal",
                          density: "compact"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(installMessage.value), 1)
                          ]),
                          _: 1
                        }, 8, ["type"]))
                      : _createCommentVNode("", true),
                    (model.enable_7z)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_121, [
                          _createElementVNode("div", _hoisted_122, [
                            _createElementVNode("div", {
                              class: "install-guide__acc-head",
                              onClick: _cache[50] || (_cache[50] = $event => (toggleGuide('G7-on')))
                            }, [
                              _cache[261] || (_cache[261] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                              _createVNode(_component_v_icon, { size: "18" }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(guideOpen['G7-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                ]),
                                _: 1
                              })
                            ]),
                            _withDirectives(_createElementVNode("div", _hoisted_123, [...(_cache[262] || (_cache[262] = [
                              _createElementVNode("p", { class: "install-guide__lead" }, " 7z 默认由系统自带的 unar 解压，无需任何配置。py7zr 只在 unar 解不开某些特殊 7z （如加密、分卷、罕见过滤器）时才作为备用解码器，一般不必安装。 ", -1),
                              _createElementVNode("p", { class: "install-guide__lead" }, " 点击上方「安装 / 修复」按钮即可，插件会自动从 PyPI 下载 py7zr 及其依赖的全部 8 个包并安装到上面的目录。 ", -1),
                              _createElementVNode("ol", { class: "install-guide__list" }, [
                                _createElementVNode("li", null, "确认容器可以访问外网（能打开 pypi.org）"),
                                _createElementVNode("li", null, "点击「安装 / 修复」，等待提示「已联网安装 py7zr 1.1.4 及全部依赖」"),
                                _createElementVNode("li", null, "状态显示为可用即可，无需手工下载任何文件")
                              ], -1)
                            ]))], 512), [
                              [_vShow, guideOpen['G7-on']]
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_124, [
                            _createElementVNode("div", {
                              class: "install-guide__acc-head",
                              onClick: _cache[51] || (_cache[51] = $event => (toggleGuide('G7-off')))
                            }, [
                              _cache[263] || (_cache[263] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                              _createVNode(_component_v_icon, { size: "18" }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(guideOpen['G7-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                ]),
                                _: 1
                              })
                            ]),
                            _withDirectives(_createElementVNode("div", _hoisted_125, [...(_cache[264] || (_cache[264] = [
                              _createElementVNode("p", { class: "install-guide__lead" }, [
                                _createTextVNode(" 容器无法访问外网时，需要把 py7zr "),
                                _createElementVNode("strong", null, "及其 8 个依赖"),
                                _createTextVNode("的 wheel 全部下载并上传到上面的目录， 再点「安装 / 修复」。"),
                                _createElementVNode("strong", null, "只传 py7zr 本身无法使用"),
                                _createTextVNode("，它会直接报缺少依赖。 ")
                              ], -1),
                              _createElementVNode("ol", { class: "install-guide__list" }, [
                                _createElementVNode("li", null, [
                                  _createTextVNode(" 9 个包的下载页面： "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/py7zr/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "py7zr"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/brotli/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "brotli"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/inflate64/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "inflate64"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/multivolumefile/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "multivolumefile"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/psutil/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "psutil"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/pybcj/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "pybcj"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/pycryptodomex/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "pycryptodomex"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/pyppmd/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "pyppmd"),
                                  _createTextVNode("、 "),
                                  _createElementVNode("a", {
                                    href: "https://pypi.org/project/texttable/#files",
                                    target: "_blank",
                                    rel: "noopener"
                                  }, "texttable")
                                ]),
                                _createElementVNode("li", null, [
                                  _createTextVNode(" 在「Download files」里选与容器架构匹配的 wheel：py7zr、multivolumefile、texttable 是纯 Python， 任选 "),
                                  _createElementVNode("code", null, "py3-none-any.whl"),
                                  _createTextVNode("；brotli、inflate64、psutil、pybcj、pycryptodomex、pyppmd 含 C 扩展，需选 manylinux x86_64 版本，否则装完会在导入时报 "),
                                  _createElementVNode("code", null, ".so"),
                                  _createTextVNode(" 加载失败 ")
                                ]),
                                _createElementVNode("li", null, [
                                  _createTextVNode(" 或在联网机器上用一条命令一次下齐 9 个包： "),
                                  _createElementVNode("br"),
                                  _createElementVNode("code", null, "uv pip download py7zr==1.1.4 -d ./wheels --python-platform linux")
                                ]),
                                _createElementVNode("li", null, "把下载到的全部 .whl 上传到上面的目录，再点「安装 / 修复」，插件会自动改用离线安装")
                              ], -1)
                            ]))], 512), [
                              [_vShow, guideOpen['G7-off']]
                            ])
                          ])
                        ]))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            })
          ], 512), [
            [_vShow, tab.value === 'basic']
          ]),
          _withDirectives(_createElementVNode("div", _hoisted_126, [
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[265] || (_cache[265] = [
                    _createTextVNode("媒体服务器", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _cache[266] || (_cache[266] = _createElementVNode("div", { class: "hint-block" }, "仅用于字幕写入后通知媒体服务器刷新，新字幕即时可见；扫描目录不依赖这里。", -1)),
                    _createVNode(_component_v_select, {
                      modelValue: model.media_servers,
                      "onUpdate:modelValue": _cache[52] || (_cache[52] = $event => ((model.media_servers) = $event)),
                      items: serverItems.value,
                      loading: serversLoading.value,
                      label: "选择媒体服务器（可多选，可留空）",
                      multiple: "",
                      chips: "",
                      density: "compact",
                      variant: "outlined",
                      "hide-details": "",
                      class: "mt-3"
                    }, null, 8, ["modelValue", "items", "loading"]),
                    _createVNode(_component_v_switch, {
                      modelValue: model.refresh_after_save,
                      "onUpdate:modelValue": _cache[53] || (_cache[53] = $event => ((model.refresh_after_save) = $event)),
                      label: "字幕写入后刷新所选媒体服务器的对应条目",
                      "hide-details": "",
                      inset: "",
                      density: "compact",
                      class: "mt-3"
                    }, null, 8, ["modelValue"]),
                    (!servers.value.length)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_127, " 没有读取到媒体服务器，请先在 MoviePilot「设置 → 媒体服务器」里配置并启用。 "))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[267] || (_cache[267] = [
                    _createTextVNode("扫描目录", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_128, [
                      _createElementVNode("div", _hoisted_129, [
                        _cache[268] || (_cache[268] = _createElementVNode("div", { class: "cell-label" }, "电影目录（可多选）", -1)),
                        _createVNode(_component_v_select, {
                          modelValue: model.movie_paths,
                          "onUpdate:modelValue": _cache[54] || (_cache[54] = $event => ((model.movie_paths) = $event)),
                          items: movieChoices.value,
                          loading: pathsLoading.value,
                          multiple: "",
                          chips: "",
                          "closable-chips": "",
                          density: "comfortable",
                          variant: "outlined",
                          "hide-details": "",
                          "no-data-text": "未读取到电影类媒体库",
                          class: "path-select",
                          "menu-props": { attach: 'body', location: 'bottom start' }
                        }, {
                          selection: _withCtx(({ item, index }) => [
                            (index < 2)
                              ? (_openBlock(), _createBlock(_component_v_chip, {
                                  key: 0,
                                  size: "small",
                                  closable: "",
                                  class: "ma-1",
                                  "onClick:close": $event => (removePath('movie_paths', item.value))
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(item.title), 1)
                                  ]),
                                  _: 2
                                }, 1032, ["onClick:close"]))
                              : (index === 2)
                                ? (_openBlock(), _createElementBlock("span", _hoisted_130, " +" + _toDisplayString((model.movie_paths || []).length - 2), 1))
                                : _createCommentVNode("", true)
                          ]),
                          _: 1
                        }, 8, ["modelValue", "items", "loading"])
                      ]),
                      _createElementVNode("div", _hoisted_131, [
                        _cache[269] || (_cache[269] = _createElementVNode("div", { class: "cell-label" }, "剧集目录（可多选）", -1)),
                        _createVNode(_component_v_select, {
                          modelValue: model.series_paths,
                          "onUpdate:modelValue": _cache[55] || (_cache[55] = $event => ((model.series_paths) = $event)),
                          items: seriesChoices.value,
                          loading: pathsLoading.value,
                          multiple: "",
                          chips: "",
                          "closable-chips": "",
                          density: "comfortable",
                          variant: "outlined",
                          "hide-details": "",
                          "no-data-text": "未读取到剧集类媒体库",
                          class: "path-select",
                          "menu-props": { attach: 'body', location: 'bottom start' }
                        }, {
                          selection: _withCtx(({ item, index }) => [
                            (index < 2)
                              ? (_openBlock(), _createBlock(_component_v_chip, {
                                  key: 0,
                                  size: "small",
                                  closable: "",
                                  class: "ma-1",
                                  "onClick:close": $event => (removePath('series_paths', item.value))
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(item.title), 1)
                                  ]),
                                  _: 2
                                }, 1032, ["onClick:close"]))
                              : (index === 2)
                                ? (_openBlock(), _createElementBlock("span", _hoisted_132, " +" + _toDisplayString((model.series_paths || []).length - 2), 1))
                                : _createCommentVNode("", true)
                          ]),
                          _: 1
                        }, 8, ["modelValue", "items", "loading"])
                      ])
                    ]),
                    (otherLibraries.value.length)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_133, [
                          _cache[270] || (_cache[270] = _createElementVNode("span", { class: "other-libs__label" }, "其他媒体库（未计入电影/剧集）：", -1)),
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(otherLibraries.value, (item) => {
                            return (_openBlock(), _createElementBlock("span", {
                              key: item.path,
                              class: "other-libs__item"
                            }, _toDisplayString(item.library || item.path), 1))
                          }), 128))
                        ]))
                      : _createCommentVNode("", true),
                    _createElementVNode("div", _hoisted_134, " 已选电影 " + _toDisplayString((model.movie_paths || []).length) + " 个 · 剧集 " + _toDisplayString((model.series_paths || []).length) + " 个 ", 1)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[271] || (_cache[271] = [
                    _createTextVNode("排除目录", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _cache[272] || (_cache[272] = _createElementVNode("div", { class: "hint-block" }, " 填写不想扫描的目录，一行一个，需使用绝对路径（以 / 开头）。 命中的目录会连同其下所有子目录一起跳过，适用于花絮、样片、合集、待整理下载目录等。 ", -1)),
                    _createVNode(_component_v_textarea, {
                      modelValue: excludeText.value,
                      "onUpdate:modelValue": _cache[56] || (_cache[56] = $event => ((excludeText).value = $event)),
                      class: "mt-3",
                      rows: "5",
                      "auto-grow": "",
                      density: "compact",
                      variant: "outlined",
                      "hide-details": "",
                      placeholder: "/media/movie/extras\n/media/downloads"
                    }, null, 8, ["modelValue"]),
                    _createElementVNode("div", _hoisted_135, [
                      _createTextVNode(" 已填写 " + _toDisplayString(excludeCount.value) + " 条有效的排除目录 ", 1),
                      (excludeInvalid.value)
                        ? (_openBlock(), _createElementBlock("span", _hoisted_136, "（" + _toDisplayString(excludeInvalid.value) + " 条不是绝对路径，已忽略）", 1))
                        : _createCommentVNode("", true)
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            })
          ], 512), [
            [_vShow, tab.value === 'library']
          ]),
          _withDirectives(_createElementVNode("div", _hoisted_137, [
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[273] || (_cache[273] = [
                    _createTextVNode("扫描", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _cache[293] || (_cache[293] = _createElementVNode("div", { class: "hint-block" }, "不打开“扫描时边扫边补”，扫描只检查不写入：遍历目录、配对同目录字幕、读取内封轨道，得到“谁缺中文字幕”的清单。", -1)),
                    _createElementVNode("div", _hoisted_138, [
                      _createElementVNode("div", _hoisted_139, [
                        _cache[274] || (_cache[274] = _createElementVNode("div", { class: "cell-label" }, "扫描周期方式", -1)),
                        _createVNode(_component_v_select, {
                          modelValue: model.scan_mode,
                          "onUpdate:modelValue": _cache[57] || (_cache[57] = $event => ((model.scan_mode) = $event)),
                          density: "compact",
                          variant: "outlined",
                          "hide-details": "",
                          items: [{ title: '固定间隔', value: 'interval' }, { title: '指定时间(cron)', value: 'assign' }]
                        }, null, 8, ["modelValue"]),
                        _cache[275] || (_cache[275] = _createElementVNode("div", { class: "cell-hint" }, "固定间隔＝每 N 小时扫一次；指定时间＝按 cron 定点扫", -1))
                      ]),
                      _createElementVNode("div", _hoisted_140, [
                        _createElementVNode("div", _hoisted_141, _toDisplayString(model.scan_mode === 'interval' ? '扫描间隔（小时）' : 'cron 表达式'), 1),
                        (model.scan_mode === 'interval')
                          ? (_openBlock(), _createBlock(_component_v_text_field, {
                              key: 0,
                              modelValue: model.scan_interval_hours,
                              "onUpdate:modelValue": _cache[58] || (_cache[58] = $event => ((model.scan_interval_hours) = $event)),
                              modelModifiers: { number: true },
                              type: "number",
                              density: "compact",
                              variant: "outlined",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]))
                          : (_openBlock(), _createBlock(_component_v_text_field, {
                              key: 1,
                              modelValue: model.scan_cron,
                              "onUpdate:modelValue": _cache[59] || (_cache[59] = $event => ((model.scan_cron) = $event)),
                              density: "compact",
                              variant: "outlined",
                              "hide-details": "",
                              placeholder: "0 4 * * *"
                            }, null, 8, ["modelValue"])),
                        _cache[276] || (_cache[276] = _createElementVNode("div", { class: "cell-hint" }, "当前生效的自动扫描周期，如 0 4 * * * 表示每天 04:00", -1))
                      ]),
                      _createElementVNode("div", _hoisted_142, [
                        _cache[277] || (_cache[277] = _createElementVNode("div", { class: "cell-label" }, "扫描并发线程", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.threads,
                          "onUpdate:modelValue": _cache[60] || (_cache[60] = $event => ((model.threads) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[278] || (_cache[278] = _createElementVNode("div", { class: "cell-hint" }, "同时处理几个文件；越大越快，但更吃磁盘 IO", -1))
                      ]),
                      _createElementVNode("div", _hoisted_143, [
                        _cache[279] || (_cache[279] = _createElementVNode("div", { class: "cell-label" }, "最大目录深度", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.max_depth,
                          "onUpdate:modelValue": _cache[61] || (_cache[61] = $event => ((model.max_depth) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[280] || (_cache[280] = _createElementVNode("div", { class: "cell-hint" }, "电影/片名(年份)/文件 这类结构 3~4 层足够", -1))
                      ]),
                      _createElementVNode("div", _hoisted_144, [
                        _cache[281] || (_cache[281] = _createElementVNode("div", { class: "cell-label" }, "跳过最近入库天数", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.skip_recent_days,
                          "onUpdate:modelValue": _cache[62] || (_cache[62] = $event => ((model.skip_recent_days) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[282] || (_cache[282] = _createElementVNode("div", { class: "cell-hint" }, "最近 N 天新增的文件先不检查，0 表示不跳过", -1))
                      ]),
                      _createElementVNode("div", _hoisted_145, [
                        _cache[283] || (_cache[283] = _createElementVNode("div", { class: "cell-label" }, "额外视频扩展名", -1)),
                        _createVNode(_component_v_text_field, {
                          "model-value": (model.custom_video_exts || []).join(','),
                          density: "compact",
                          variant: "outlined",
                          "hide-details": "",
                          placeholder: "如 mk3d,mts,webm",
                          "onUpdate:modelValue": _cache[63] || (_cache[63] = (v) => model.custom_video_exts = String(v).split(',').map(s => s.trim()).filter(Boolean))
                        }, null, 8, ["model-value"]),
                        _cache[284] || (_cache[284] = _createElementVNode("div", { class: "cell-hint" }, " 英文逗号分隔。扫描默认只认 mkv / mp4 / ts / m2ts / avi / mov / wmv / flv / rmvb / mpeg / mpg / m4v / iso， 其他格式（如 mk3d/mts/webm）写在这里才会被扫描 ", -1))
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_146, [
                      _createElementVNode("div", _hoisted_147, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.chinese_media_satisfied,
                          "onUpdate:modelValue": _cache[64] || (_cache[64] = $event => ((model.chinese_media_satisfied) = $event)),
                          label: "中文原生影片视为已满足",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[285] || (_cache[285] = _createElementVNode("div", { class: "switch-hint" }, " 国语/粤语等中文原生影片本来就不需要中文字幕，开启后不再算作缺口，避免白下载 ", -1))
                      ]),
                      _createElementVNode("div", _hoisted_148, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.season_search_per_episode,
                          "onUpdate:modelValue": _cache[65] || (_cache[65] = $event => ((model.season_search_per_episode) = $event)),
                          label: "「全部集」逐集检索",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[286] || (_cache[286] = _createElementVNode("div", { class: "switch-hint" }, [
                          _createTextVNode(" 关闭（默认）：选「全部集」时只搜一次季包，几秒出结果，适合拿整季资源。"),
                          _createElementVNode("br"),
                          _createTextVNode(" 开启：按该季每一集分别检索再合并，能找出只按单集命名的资源，但 4 集约需 100 秒。 ")
                        ], -1))
                      ]),
                      _createElementVNode("div", _hoisted_149, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.movie_cn_first,
                          "onUpdate:modelValue": _cache[66] || (_cache[66] = $event => ((model.movie_cn_first) = $event)),
                          label: "电影优先用中文名检索",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[287] || (_cache[287] = _createElementVNode("div", { class: "switch-hint" }, [
                          _createTextVNode(" 开启（默认）：电影先用中文片名搜，英文名排在后面兜底，中文站命中率更高。"),
                          _createElementVNode("br"),
                          _createTextVNode(" 关闭：按英文名优先的老做法。 ")
                        ], -1))
                      ]),
                      _createElementVNode("div", _hoisted_150, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.movie_strict_cn,
                          "onUpdate:modelValue": _cache[67] || (_cache[67] = $event => ((model.movie_strict_cn) = $event)),
                          label: "电影严格模式（只用中文名）",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[288] || (_cache[288] = _createElementVNode("div", { class: "switch-hint" }, " 开启后电影只用中文片名检索，搜不到就放弃、不会退回英文名。 适合担心「用英文名搜到同名外国片」的情况；代价是冷门片可能搜不到字幕。 ", -1))
                      ]),
                      _createElementVNode("div", _hoisted_151, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.auto_fill_after_scan,
                          "onUpdate:modelValue": _cache[68] || (_cache[68] = $event => ((model.auto_fill_after_scan) = $event)),
                          label: "扫描时边扫边补",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[289] || (_cache[289] = _createElementVNode("div", { class: "switch-hint" }, [
                          _createTextVNode(" 开启后扫到一个缺口就立刻交给下载线程，扫描与下载并行，补齐与写入全部由插件自动完成； 此时「媒体库」里的“补齐”“补齐所选”和「下载队列」里的“执行补齐”按钮会置灰不可点，避免重复提交。"),
                          _createElementVNode("br"),
                          _createTextVNode(" 关闭后扫描只检查不下载，缺口进入下载队列，由你手动点补齐按钮决定补哪些。 ")
                        ], -1))
                      ]),
                      _createElementVNode("div", _hoisted_152, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.skip_chinese_movie,
                          "onUpdate:modelValue": _cache[69] || (_cache[69] = $event => ((model.skip_chinese_movie) = $event)),
                          label: "跳过华语电影",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[290] || (_cache[290] = _createElementVNode("div", { class: "switch-hint" }, "华语片通常自带中字或本就中文对白，勾选后不检查", -1))
                      ]),
                      _createElementVNode("div", _hoisted_153, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.skip_chinese_series,
                          "onUpdate:modelValue": _cache[70] || (_cache[70] = $event => ((model.skip_chinese_series) = $event)),
                          label: "跳过华语剧集",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[291] || (_cache[291] = _createElementVNode("div", { class: "switch-hint" }, "同上，作用于剧集", -1))
                      ]),
                      _createElementVNode("div", _hoisted_154, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.skip_specials,
                          "onUpdate:modelValue": _cache[71] || (_cache[71] = $event => ((model.skip_specials) = $event)),
                          label: "跳过剧集第0季/特殊季的字幕",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[292] || (_cache[292] = _createElementVNode("div", { class: "switch-hint" }, " 打开后，剧集第 0 季（Specials / 特别篇等特殊季）的文件仍会在媒体库里展示，但不进入下载队列， 也不计入「缺少字幕」的统计（总览缺口数与作品卡片的缺口中都不包含它们） ", -1))
                      ])
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[294] || (_cache[294] = [
                    _createTextVNode("任务队列（下载周期限制，防止封号）", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _cache[311] || (_cache[311] = _createElementVNode("div", { class: "hint-block" }, "控制补字幕的节奏：从扫描结果里挑出现在可以补的片子，并限制“多久补一个、失败几次放弃”。", -1)),
                    _createElementVNode("div", _hoisted_155, [
                      _createElementVNode("div", _hoisted_156, [
                        _cache[295] || (_cache[295] = _createElementVNode("div", { class: "cell-label" }, "下载间隔（秒）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.fill_interval_seconds,
                          "onUpdate:modelValue": _cache[72] || (_cache[72] = $event => ((model.fill_interval_seconds) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": "",
                          disabled: !model.auto_fill_after_scan
                        }, null, 8, ["modelValue", "disabled"]),
                        _createElementVNode("div", _hoisted_157, _toDisplayString(model.auto_fill_after_scan
                    ? '扫描时边扫边补，每个任务之间等待的秒数；0 表示不等待，间隔太短容易触发站点风控'
                    : '需先在「扫描」里开启「扫描时边扫边补」'), 1)
                      ]),
                      _createElementVNode("div", _hoisted_158, [
                        _cache[296] || (_cache[296] = _createElementVNode("div", { class: "cell-label" }, "单条最大重试次数（1-5）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.max_retry_times,
                          "onUpdate:modelValue": _cache[73] || (_cache[73] = $event => ((model.max_retry_times) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[297] || (_cache[297] = _createElementVNode("div", { class: "cell-hint" }, "同一视频失败达到此数后优先级排到末尾", -1))
                      ]),
                      _createElementVNode("div", _hoisted_159, [
                        _cache[298] || (_cache[298] = _createElementVNode("div", { class: "cell-label" }, "单任务超时（秒）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.one_job_time_out,
                          "onUpdate:modelValue": _cache[74] || (_cache[74] = $event => ((model.one_job_time_out) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[299] || (_cache[299] = _createElementVNode("div", { class: "cell-hint" }, "单个视频超过此时长即放弃，防止卡住整个队列", -1))
                      ]),
                      _createElementVNode("div", _hoisted_160, [
                        _cache[300] || (_cache[300] = _createElementVNode("div", { class: "cell-label" }, "任务间隔（秒）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.interval_seconds,
                          "onUpdate:modelValue": _cache[75] || (_cache[75] = $event => ((model.interval_seconds) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[301] || (_cache[301] = _createElementVNode("div", { class: "cell-hint" }, "两个视频之间的等待；实际取 1~2 倍随机值，避免规律请求", -1))
                      ]),
                      _createElementVNode("div", _hoisted_161, [
                        _cache[302] || (_cache[302] = _createElementVNode("div", { class: "cell-label" }, "入库过期天数", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.expiration_days,
                          "onUpdate:modelValue": _cache[76] || (_cache[76] = $event => ((model.expiration_days) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[303] || (_cache[303] = _createElementVNode("div", { class: "cell-hint" }, "老片超过此天数且从未尝试过就不自动补", -1))
                      ]),
                      _createElementVNode("div", _hoisted_162, [
                        _cache[304] || (_cache[304] = _createElementVNode("div", { class: "cell-label" }, "新片 x 天内也补（天）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.download_sub_during_x_days,
                          "onUpdate:modelValue": _cache[77] || (_cache[77] = $event => ((model.download_sub_during_x_days) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[305] || (_cache[305] = _createElementVNode("div", { class: "cell-hint" }, "新入库片子的补字幕窗口，0 表示新片一律跳过", -1))
                      ]),
                      _createElementVNode("div", _hoisted_163, [
                        _cache[306] || (_cache[306] = _createElementVNode("div", { class: "cell-label" }, "同一视频重试间隔（小时）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.one_sub_download_interval_hours,
                          "onUpdate:modelValue": _cache[78] || (_cache[78] = $event => ((model.one_sub_download_interval_hours) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[307] || (_cache[307] = _createElementVNode("div", { class: "cell-hint" }, "同一视频两次尝试至少间隔这么久，避免连续轰炸字幕站", -1))
                      ]),
                      _createElementVNode("div", _hoisted_164, [
                        _cache[308] || (_cache[308] = _createElementVNode("div", { class: "cell-label" }, "失败超过 N 天后自动忽略（天）", -1)),
                        _createVNode(_component_v_text_field, {
                          modelValue: model.ignore_failed_after_days,
                          "onUpdate:modelValue": _cache[79] || (_cache[79] = $event => ((model.ignore_failed_after_days) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[309] || (_cache[309] = _createElementVNode("div", { class: "cell-hint" }, "失败任务超过此天数仍没补上，自动改为「忽略」，避免队列越积越多；0 表示不自动忽略", -1))
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_165, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.auto_requeue_failed,
                        "onUpdate:modelValue": _cache[80] || (_cache[80] = $event => ((model.auto_requeue_failed) = $event)),
                        label: "失败任务到期后自动重新排队",
                        "hide-details": "",
                        inset: "",
                        density: "compact",
                        color: "primary"
                      }, null, 8, ["modelValue"]),
                      _cache[310] || (_cache[310] = _createElementVNode("div", { class: "switch-hint" }, [
                        _createTextVNode(" 开启后，状态为「失败」的任务在距上次尝试超过「同一视频重试间隔」的时长后， 自动改回「等待下载」并清空该次的重试进度，交给下载线程重新尝试，无需手动处理。"),
                        _createElementVNode("br"),
                        _createTextVNode(" 关闭时失败任务会一直停在「失败」，需要在下载队列里手动改状态才会再试。 ")
                      ], -1))
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            })
          ], 512), [
            [_vShow, tab.value === 'scan']
          ]),
          _withDirectives(_createElementVNode("div", _hoisted_166, [
            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(providerList.value, (provider) => {
              return (_openBlock(), _createBlock(_component_v_card, {
                key: provider.id,
                variant: "flat",
                class: "block"
              }, {
                default: _withCtx(() => [
                  _createVNode(_component_v_card_text, null, {
                    default: _withCtx(() => [
                      _createElementVNode("div", _hoisted_167, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.providers[provider.id].enabled,
                          "onUpdate:modelValue": $event => ((model.providers[provider.id].enabled) = $event),
                          label: provider.name,
                          color: "primary",
                          density: "compact",
                          "hide-details": "",
                          inset: ""
                        }, null, 8, ["modelValue", "onUpdate:modelValue", "label"]),
                        (provider.auth && AUTH_LABELS[provider.auth])
                          ? (_openBlock(), _createBlock(_component_v_chip, {
                              key: 0,
                              size: "x-small",
                              variant: "tonal",
                              color: AUTH_LABELS[provider.auth].color,
                              class: "ml-2"
                            }, {
                              default: _withCtx(() => [
                                _createTextVNode(_toDisplayString(AUTH_LABELS[provider.auth].text), 1)
                              ]),
                              _: 2
                            }, 1032, ["color"]))
                          : _createCommentVNode("", true),
                        _createVNode(_component_v_btn, {
                          size: "x-small",
                          variant: "text",
                          onClick: $event => (runTest(provider.id))
                        }, {
                          default: _withCtx(() => [...(_cache[312] || (_cache[312] = [
                            _createTextVNode("测试", -1)
                          ]))]),
                          _: 1
                        }, 8, ["onClick"]),
                        (testResult[provider.id])
                          ? (_openBlock(), _createElementBlock("span", _hoisted_168, _toDisplayString(testResult[provider.id]), 1))
                          : _createCommentVNode("", true)
                      ]),
                      (model.providers[provider.id].enabled)
                        ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                            _createElementVNode("div", _hoisted_169, _toDisplayString(provider.desc), 1),
                            (provider.auth_note)
                              ? (_openBlock(), _createElementBlock("div", _hoisted_170, " 鉴权方式：" + _toDisplayString(provider.auth_note), 1))
                              : _createCommentVNode("", true),
                            (provider.id !== 'moviepilot')
                              ? (_openBlock(), _createElementBlock("div", _hoisted_171, [
                                  _createVNode(_component_v_switch, {
                                    modelValue: model.providers[provider.id].use_proxy,
                                    "onUpdate:modelValue": $event => ((model.providers[provider.id].use_proxy) = $event),
                                    label: "使用代理",
                                    color: "primary",
                                    "hide-details": "",
                                    inset: "",
                                    density: "compact",
                                    disabled: !model.proxy_enabled
                                  }, null, 8, ["modelValue", "onUpdate:modelValue", "disabled"]),
                                  _createElementVNode("span", _hoisted_172, _toDisplayString(model.proxy_enabled
                  ? '关闭则直连。部分站点经代理会被拒绝，建议关闭'
                  : '代理总开关已关闭，所有来源强制直连'), 1)
                                ]))
                              : _createCommentVNode("", true),
                            _createElementVNode("div", _hoisted_173, [
                              _createElementVNode("div", _hoisted_174, [
                                _cache[313] || (_cache[313] = _createElementVNode("div", { class: "cell-label" }, "站点地址 / 接口根地址", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: model.providers[provider.id].root_url,
                                  "onUpdate:modelValue": $event => ((model.providers[provider.id].root_url) = $event),
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[314] || (_cache[314] = _createElementVNode("div", { class: "cell-hint" }, "该来源的访问根地址", -1))
                              ]),
                              _createElementVNode("div", _hoisted_175, [
                                _cache[315] || (_cache[315] = _createElementVNode("div", { class: "cell-label" }, "搜索路径（可含 %s）", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: model.providers[provider.id].search_url,
                                  "onUpdate:modelValue": $event => ((model.providers[provider.id].search_url) = $event),
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[316] || (_cache[316] = _createElementVNode("div", { class: "cell-hint" }, "%s 会被替换为片名", -1))
                              ]),
                              _createElementVNode("div", _hoisted_176, [
                                _cache[317] || (_cache[317] = _createElementVNode("div", { class: "cell-label" }, "每日自动上限（-1 不限）", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: model.providers[provider.id].daily_download_limit,
                                  "onUpdate:modelValue": $event => ((model.providers[provider.id].daily_download_limit) = $event),
                                  modelModifiers: { number: true },
                                  type: "number",
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[318] || (_cache[318] = _createElementVNode("div", { class: "cell-hint" }, "自动补齐每天最多从该源下载几次，防止超限被封", -1))
                              ]),
                              _createElementVNode("div", _hoisted_177, [
                                _cache[319] || (_cache[319] = _createElementVNode("div", { class: "cell-label" }, "每日手动上限（-1 不限）", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: model.providers[provider.id].manual_daily_limit,
                                  "onUpdate:modelValue": $event => ((model.providers[provider.id].manual_daily_limit) = $event),
                                  modelModifiers: { number: true },
                                  type: "number",
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[320] || (_cache[320] = _createElementVNode("div", { class: "cell-hint" }, "放大镜检索后手动选定的下载单独计数，不占用自动上限", -1))
                              ]),
                              _createElementVNode("div", _hoisted_178, [
                                _cache[321] || (_cache[321] = _createElementVNode("div", { class: "cell-label" }, "请求间隔（秒）", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: model.providers[provider.id].min_interval_seconds,
                                  "onUpdate:modelValue": $event => ((model.providers[provider.id].min_interval_seconds) = $event),
                                  modelModifiers: { number: true },
                                  type: "number",
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[322] || (_cache[322] = _createElementVNode("div", { class: "cell-hint" }, "两次请求该源之间的最短间隔", -1))
                              ])
                            ]),
                            (CREDENTIAL_FIELDS[provider.id])
                              ? (_openBlock(), _createElementBlock("div", _hoisted_179, [
                                  _createElementVNode("div", _hoisted_180, [
                                    _createElementVNode("div", _hoisted_181, _toDisplayString(CREDENTIAL_FIELDS[provider.id].label) + _toDisplayString(credentialStateText(provider.id)), 1),
                                    _createVNode(_component_v_text_field, {
                                      modelValue: model[CREDENTIAL_FIELDS[provider.id].field],
                                      "onUpdate:modelValue": $event => ((model[CREDENTIAL_FIELDS[provider.id].field]) = $event),
                                      density: "compact",
                                      variant: "outlined",
                                      "hide-details": "",
                                      placeholder: credentialPlaceholder(provider.id)
                                    }, null, 8, ["modelValue", "onUpdate:modelValue", "placeholder"]),
                                    _createElementVNode("div", _hoisted_182, _toDisplayString(CREDENTIAL_FIELDS[provider.id].hint), 1)
                                  ])
                                ]))
                              : _createCommentVNode("", true),
                            (provider.id === 'opensubtitles')
                              ? (_openBlock(), _createElementBlock("div", _hoisted_183, [
                                  _createElementVNode("div", _hoisted_184, [
                                    _cache[323] || (_cache[323] = _createElementVNode("div", { class: "cell-label" }, "用户名（可选）", -1)),
                                    _createVNode(_component_v_text_field, {
                                      modelValue: model.opensubtitles_username,
                                      "onUpdate:modelValue": _cache[81] || (_cache[81] = $event => ((model.opensubtitles_username) = $event)),
                                      density: "compact",
                                      variant: "outlined",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue"]),
                                    _cache[324] || (_cache[324] = _createElementVNode("div", { class: "cell-hint" }, "用于提高每日配额", -1))
                                  ]),
                                  _createElementVNode("div", _hoisted_185, [
                                    _cache[325] || (_cache[325] = _createElementVNode("div", { class: "cell-label" }, "密码（可选）", -1)),
                                    _createVNode(_component_v_text_field, {
                                      modelValue: model.opensubtitles_password,
                                      "onUpdate:modelValue": _cache[82] || (_cache[82] = $event => ((model.opensubtitles_password) = $event)),
                                      density: "compact",
                                      variant: "outlined",
                                      "hide-details": "",
                                      placeholder: "留空表示不修改"
                                    }, null, 8, ["modelValue"]),
                                    _cache[326] || (_cache[326] = _createElementVNode("div", { class: "cell-hint" }, "与用户名配合使用", -1))
                                  ])
                                ]))
                              : _createCommentVNode("", true),
                            (provider.id === 'subtitlecat')
                              ? (_openBlock(), _createBlock(_component_v_switch, {
                                  key: 4,
                                  modelValue: model.subtitlecat_include_translations,
                                  "onUpdate:modelValue": _cache[83] || (_cache[83] = $event => ((model.subtitlecat_include_translations) = $event)),
                                  label: "包含机器翻译页",
                                  "hide-details": "",
                                  inset: "",
                                  density: "compact"
                                }, null, 8, ["modelValue"]))
                              : _createCommentVNode("", true)
                          ], 64))
                        : _createCommentVNode("", true)
                    ]),
                    _: 2
                  }, 1024)
                ]),
                _: 2
              }, 1024))
            }), 128))
          ], 512), [
            [_vShow, tab.value === 'providers']
          ]),
          _withDirectives(_createElementVNode("div", _hoisted_186, [
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[327] || (_cache[327] = [
                    _createTextVNode("语言优先级", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_187, [
                      _createElementVNode("div", _hoisted_188, [
                        _cache[328] || (_cache[328] = _createElementVNode("div", { class: "priority-label" }, "目标语言（点击启用或停用，至少保留一个）", -1)),
                        _createElementVNode("div", _hoisted_189, [
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(languageOptions.value, (item) => {
                            return (_openBlock(), _createElementBlock("button", {
                              key: item.value,
                              type: "button",
                              class: _normalizeClass(["fmt-chip", { on: (model.target_langs || []).includes(item.value) }]),
                              onClick: $event => (toggleTargetLanguage(item.value))
                            }, _toDisplayString(item.title), 11, _hoisted_190))
                          }), 128))
                        ])
                      ]),
                      _createVNode(_component_v_switch, {
                        modelValue: model.accept_bilingual,
                        "onUpdate:modelValue": _cache[84] || (_cache[84] = $event => ((model.accept_bilingual) = $event)),
                        label: "双语字幕算满足",
                        "hide-details": "",
                        inset: ""
                      }, null, 8, ["modelValue"]),
                      _createElementVNode("div", _hoisted_191, [
                        _cache[329] || (_cache[329] = _createElementVNode("div", { class: "cell-label" }, "自动多字幕处理", -1)),
                        _createVNode(_component_v_select, {
                          modelValue: model.multi_subtitle_mode,
                          "onUpdate:modelValue": _cache[85] || (_cache[85] = $event => ((model.multi_subtitle_mode) = $event)),
                          density: "compact",
                          variant: "outlined",
                          "hide-details": "",
                          items: MULTI_MODES
                        }, null, 8, ["modelValue"]),
                        _createElementVNode("div", _hoisted_192, _toDisplayString(multiModeHint.value), 1)
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_193, [
                      _cache[330] || (_cache[330] = _createElementVNode("div", { class: "priority-label" }, "语言优先级（点击启用或停用，顺序即优先级）", -1)),
                      _createElementVNode("div", _hoisted_194, [
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(model.language_priority || [], (item, index) => {
                          return (_openBlock(), _createElementBlock("button", {
                            key: item,
                            type: "button",
                            class: "fmt-chip on",
                            onClick: $event => (toggleLanguagePriority(item))
                          }, [
                            _createElementVNode("span", _hoisted_196, _toDisplayString(index + 1), 1),
                            _createTextVNode(" " + _toDisplayString(LANGUAGE_LABEL_MAP[item] || item) + " ", 1),
                            _createVNode(_component_v_icon, {
                              size: "12",
                              icon: "mdi-close",
                              class: "ml-1"
                            })
                          ], 8, _hoisted_195))
                        }), 128)),
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(disabledLanguages.value, (item) => {
                          return (_openBlock(), _createElementBlock("button", {
                            key: 'off-' + item,
                            type: "button",
                            class: "fmt-chip",
                            onClick: $event => (toggleLanguagePriority(item))
                          }, _toDisplayString(LANGUAGE_LABEL_MAP[item] || item), 9, _hoisted_197))
                        }), 128))
                      ])
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[331] || (_cache[331] = [
                    _createTextVNode("格式与命名", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_198, [
                      _createElementVNode("div", _hoisted_199, [
                        _cache[332] || (_cache[332] = _createElementVNode("div", { class: "cell-label" }, "字幕类型优先级", -1)),
                        _createVNode(_component_v_select, {
                          modelValue: model.sub_type_priority,
                          "onUpdate:modelValue": _cache[86] || (_cache[86] = $event => ((model.sub_type_priority) = $event)),
                          modelModifiers: { number: true },
                          items: [{ title: '自动', value: 0 }, { title: 'SRT 优先', value: 1 }, { title: 'ASS/SSA 优先', value: 2 }],
                          density: "compact",
                          variant: "outlined",
                          "hide-details": ""
                        }, null, 8, ["modelValue"]),
                        _cache[333] || (_cache[333] = _createElementVNode("div", { class: "cell-hint" }, "自动＝按格式优先级判断；也可强制偏好 SRT 或 ASS", -1))
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_200, [
                      _cache[334] || (_cache[334] = _createElementVNode("div", { class: "cell-label" }, "字幕保存的命名格式", -1)),
                      _createElementVNode("div", _hoisted_201, [
                        (_openBlock(), _createElementBlock(_Fragment, null, _renderList(NAME_FORMATS, (opt) => {
                          return _createElementVNode("label", {
                            key: opt.value,
                            class: _normalizeClass(["format-option", { picked: Number(model.sub_name_formatter) === opt.value }])
                          }, [
                            _createElementVNode("input", {
                              type: "radio",
                              value: opt.value,
                              checked: Number(model.sub_name_formatter) === opt.value,
                              onChange: $event => (model.sub_name_formatter = opt.value)
                            }, null, 40, _hoisted_202),
                            _createElementVNode("span", _hoisted_203, [
                              _createElementVNode("span", _hoisted_204, _toDisplayString(opt.title), 1),
                              _createElementVNode("span", _hoisted_205, _toDisplayString(opt.desc), 1)
                            ])
                          ], 2)
                        }), 64))
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_206, [
                      _cache[335] || (_cache[335] = _createElementVNode("div", { class: "priority-label" }, "格式优先级（点击启用或停用，顺序即优先级）", -1)),
                      _createElementVNode("div", _hoisted_207, [
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(model.format_priority || [], (item, index) => {
                          return (_openBlock(), _createElementBlock("button", {
                            key: item,
                            type: "button",
                            class: "fmt-chip on",
                            onClick: $event => (toggleFormat(item))
                          }, [
                            _createElementVNode("span", _hoisted_209, _toDisplayString(index + 1), 1),
                            _createTextVNode(" " + _toDisplayString(FORMAT_LABEL_MAP[item] || item.toUpperCase()) + " ", 1),
                            _createVNode(_component_v_icon, {
                              size: "12",
                              icon: "mdi-close",
                              class: "ml-1"
                            })
                          ], 8, _hoisted_208))
                        }), 128)),
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(disabledFormats.value, (item) => {
                          return (_openBlock(), _createElementBlock("button", {
                            key: 'off-' + item,
                            type: "button",
                            class: "fmt-chip",
                            onClick: $event => (toggleFormat(item))
                          }, _toDisplayString(item.toUpperCase()), 9, _hoisted_210))
                        }), 128))
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_211, [
                      _createElementVNode("div", _hoisted_212, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.overwrite,
                          "onUpdate:modelValue": _cache[87] || (_cache[87] = $event => ((model.overwrite) = $event)),
                          label: "已有非中文字幕时替换",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[336] || (_cache[336] = _createElementVNode("div", { class: "switch-hint" }, "关闭则只补缺失，不动已有的外挂字幕", -1))
                      ]),
                      _createElementVNode("div", _hoisted_213, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.save_multi_sub,
                          "onUpdate:modelValue": _cache[88] || (_cache[88] = $event => ((model.save_multi_sub) = $event)),
                          label: "保存多个来源的 Top1 字幕",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[337] || (_cache[337] = _createElementVNode("div", { class: "switch-hint" }, "开启后每个来源各存一份最优字幕，便于对比", -1))
                      ]),
                      _createElementVNode("div", _hoisted_214, [
                        _createVNode(_component_v_switch, {
                          modelValue: model.save_full_season_tmp_subtitles,
                          "onUpdate:modelValue": _cache[89] || (_cache[89] = $event => ((model.save_full_season_tmp_subtitles) = $event)),
                          label: "保留整季缓存字幕",
                          "hide-details": "",
                          inset: "",
                          density: "compact"
                        }, null, 8, ["modelValue"]),
                        _cache[338] || (_cache[338] = _createElementVNode("div", { class: "switch-hint" }, "整季下载的中间文件留在缓存目录，不自动清理", -1))
                      ])
                    ])
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[339] || (_cache[339] = [
                    _createTextVNode("字幕编码处理（chardet）", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_215, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.encoding_enabled,
                        "onUpdate:modelValue": _cache[90] || (_cache[90] = $event => ((model.encoding_enabled) = $event)),
                        label: "自动转换字幕文件编码",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[340] || (_cache[340] = _createElementVNode("div", { class: "switch-hint" }, " 把新下载字幕的文本编码统一成目标编码。GBK 字幕在部分播放器或刮削工具里会显示乱码， 统一转 UTF-8 兼容性最好；非特殊情况不建议改 ", -1))
                    ]),
                    (model.encoding_enabled)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_216, [
                          _createVNode(_component_v_switch, {
                            "model-value": encodingBatch.running,
                            label: "启动一次全量转换",
                            "hide-details": "",
                            inset: "",
                            density: "compact",
                            "onUpdate:modelValue": toggleEncodingBatch
                          }, null, 8, ["model-value"]),
                          _cache[341] || (_cache[341] = _createElementVNode("div", { class: "switch-hint" }, " 把扫描目录里现有的外挂字幕全部按目标编码重新写一遍（转换前逐个备份为 .bak，已经是目标编码的跳过）。 打开后立即开始，转完自动关闭；转码期间可在下面看进度。 ", -1)),
                          (encodingBatchStarted.value)
                            ? (_openBlock(), _createElementBlock("div", _hoisted_217, [
                                _createVNode(_component_v_progress_linear, {
                                  "model-value": encodingBatchPercent.value,
                                  height: "6",
                                  rounded: "",
                                  color: "primary"
                                }, null, 8, ["model-value"]),
                                _createElementVNode("div", _hoisted_218, [
                                  _createElementVNode("span", null, _toDisplayString(encodingBatchText.value), 1),
                                  (encodingBatch.phase !== 'finished')
                                    ? (_openBlock(), _createElementBlock("span", _hoisted_219, _toDisplayString(encodingBatchPercent.value) + "%", 1))
                                    : _createCommentVNode("", true)
                                ])
                              ]))
                            : _createCommentVNode("", true)
                        ]))
                      : _createCommentVNode("", true),
                    (model.encoding_enabled)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_220, [
                          (_openBlock(), _createElementBlock(_Fragment, null, _renderList(ENCODING_OPTIONS, (opt) => {
                            return _createElementVNode("label", {
                              key: opt.value,
                              class: _normalizeClass(["radio-item", { picked: model.encoding_target === opt.value }])
                            }, [
                              _createElementVNode("input", {
                                type: "radio",
                                value: opt.value,
                                checked: model.encoding_target === opt.value,
                                onChange: $event => (model.encoding_target = opt.value)
                              }, null, 40, _hoisted_221),
                              _createElementVNode("span", null, _toDisplayString(opt.title), 1)
                            ], 2)
                          }), 64))
                        ]))
                      : _createCommentVNode("", true),
                    (model.encoding_enabled)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                          _createElementVNode("div", _hoisted_222, [
                            _createElementVNode("div", _hoisted_223, [
                              _cache[343] || (_cache[343] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                              _cache[344] || (_cache[344] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                              _createElementVNode("span", _hoisted_224, [
                                _createVNode(_component_v_btn, {
                                  size: "x-small",
                                  variant: "text",
                                  "prepend-icon": "mdi-refresh",
                                  onClick: loadTextlibStatus
                                }, {
                                  default: _withCtx(() => [...(_cache[342] || (_cache[342] = [
                                    _createTextVNode("刷新", -1)
                                  ]))]),
                                  _: 1
                                })
                              ])
                            ]),
                            _createElementVNode("div", _hoisted_225, [
                              _cache[345] || (_cache[345] = _createElementVNode("span", { class: "dep-name" }, "chardet", -1)),
                              _createElementVNode("span", {
                                class: _normalizeClass(["dep-state", chardetStatus.value && chardetStatus.value.chardet_available ? 'ok' : 'bad'])
                              }, _toDisplayString(chardetStatus.value && chardetStatus.value.chardet_available ? '✓' : '✗'), 3),
                              _createElementVNode("span", _hoisted_226, _toDisplayString(chardetStatusText.value), 1)
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_227, [
                            _cache[346] || (_cache[346] = _createTextVNode(" 当前容器：架构 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((chardetStatus.value && chardetStatus.value.arch) || '未知'), 1),
                            _cache[347] || (_cache[347] = _createTextVNode(" · Python ", -1)),
                            _createElementVNode("code", null, _toDisplayString((chardetStatus.value && chardetStatus.value.python_version) || '未知'), 1),
                            _cache[348] || (_cache[348] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((chardetStatus.value && chardetStatus.value.python_tag) || 'cpXXX'), 1),
                            _cache[349] || (_cache[349] = _createTextVNode(" 与本机架构） ", -1))
                          ]),
                          _createElementVNode("div", _hoisted_228, [
                            _createElementVNode("div", _hoisted_229, [
                              _cache[351] || (_cache[351] = _createTextVNode("chardet ", -1)),
                              (chardetStatus.value && chardetStatus.value.chardet_available)
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[350] || (_cache[350] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_230, [
                              _cache[352] || (_cache[352] = _createElementVNode("div", { class: "cell-label" }, "chardet 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.chardet_dir,
                                "onUpdate:modelValue": _cache[91] || (_cache[91] = $event => ((model.chardet_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/chardet",
                                onBlur: loadTextlibStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_231, _toDisplayString(chardetStatusText.value), 1)
                            ]),
                            _createElementVNode("div", _hoisted_232, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: chardetInstalling.value,
                                onClick: installChardet
                              }, {
                                default: _withCtx(() => [...(_cache[353] || (_cache[353] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadTextlibStatus
                              }, {
                                default: _withCtx(() => [...(_cache[354] || (_cache[354] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: chardetInstalling.value || !chardetStatus.value || !chardetStatus.value.chardet_available,
                                onClick: uninstallChardet
                              }, {
                                default: _withCtx(() => [...(_cache[355] || (_cache[355] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            (chardetMessage.value)
                              ? (_openBlock(), _createBlock(_component_v_alert, {
                                  key: 0,
                                  type: chardetOk.value ? 'success' : 'error',
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mt-2",
                                  style: {"white-space":"pre-line"}
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(chardetMessage.value), 1)
                                  ]),
                                  _: 1
                                }, 8, ["type"]))
                              : _createCommentVNode("", true),
                            _createElementVNode("div", _hoisted_233, [
                              _createElementVNode("div", _hoisted_234, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[92] || (_cache[92] = $event => (toggleGuide('G8-on')))
                                }, [
                                  _cache[356] || (_cache[356] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G8-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_235, [...(_cache[357] || (_cache[357] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, "容器能访问 pypi.org 时点「安装 / 修复」，插件会自动从 PyPI 下载 chardet 装到上面的目录"),
                                    _createElementVNode("li", null, "装完自动清除导入缓存并试导入，状态显示「可用」即完成"),
                                    _createElementVNode("li", null, "未安装时编码判定会改用内置兜底：识别 BOM 与 UTF-8，判不出来的一律按 GBK 处理（BIG5、Shift-JIS 等少见编码可能误判）")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G8-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_236, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[93] || (_cache[93] = $event => (toggleGuide('G8-off')))
                                }, [
                                  _cache[358] || (_cache[358] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G8-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_237, [...(_cache[359] || (_cache[359] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, [
                                      _createElementVNode("strong", null, "chardet 是纯 Python 包，不分架构"),
                                      _createTextVNode("： "),
                                      _createElementVNode("a", {
                                        href: "https://pypi.org/project/chardet/#files",
                                        target: "_blank",
                                        rel: "noopener"
                                      }, "下载页"),
                                      _createTextVNode(" 里选 "),
                                      _createElementVNode("code", null, "chardet-X.Y.Z-py3-none-any.whl"),
                                      _createTextVNode("，或用 "),
                                      _createElementVNode("code", null, "uv pip download chardet -d ./wheels"),
                                      _createTextVNode(" 下载 ")
                                    ]),
                                    _createElementVNode("li", null, "把下载到的 .whl 上传到上面的目录，再点一次「安装 / 修复」——联网失败会自动改用目录内的 whl"),
                                    _createElementVNode("li", null, "点「刷新状态」确认显示「可用」")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G8-off']]
                                ])
                              ])
                            ])
                          ])
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[360] || (_cache[360] = [
                    _createTextVNode("简繁转换（opencc）", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_238, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.zh_enabled,
                        "onUpdate:modelValue": _cache[94] || (_cache[94] = $event => ((model.zh_enabled) = $event)),
                        label: "简、繁字幕互转",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[361] || (_cache[361] = _createElementVNode("div", { class: "switch-hint" }, " 把字幕文字在简体与繁体之间转换（只换字形，不换用语，如「軟體」→「软体」）。 ", -1))
                    ]),
                    (model.zh_enabled)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_239, [
                          _createVNode(_component_v_switch, {
                            "model-value": zhBatch.running,
                            label: "启动一次全量转换",
                            "hide-details": "",
                            inset: "",
                            density: "compact",
                            disabled: zhBatchStarting.value,
                            "onUpdate:modelValue": toggleZhBatch
                          }, null, 8, ["model-value", "disabled"]),
                          _cache[362] || (_cache[362] = _createElementVNode("div", { class: "switch-hint" }, " 把扫描目录里现有的外挂字幕全部按下面选择的方向转一遍（只换字形，不换用语），转换前逐个备份为 .bak。 打开后立即开始，转完自动关闭；期间可在下面看进度。 ", -1)),
                          (zhBatchStarted.value)
                            ? (_openBlock(), _createElementBlock("div", _hoisted_240, [
                                _createVNode(_component_v_progress_linear, {
                                  "model-value": zhBatchPercent.value,
                                  height: "6",
                                  rounded: "",
                                  color: "primary"
                                }, null, 8, ["model-value"]),
                                _createElementVNode("div", _hoisted_241, [
                                  _createElementVNode("span", null, _toDisplayString(zhBatchText.value), 1),
                                  (zhBatch.phase !== 'finished')
                                    ? (_openBlock(), _createElementBlock("span", _hoisted_242, _toDisplayString(zhBatchPercent.value) + "%", 1))
                                    : _createCommentVNode("", true)
                                ])
                              ]))
                            : _createCommentVNode("", true)
                        ]))
                      : _createCommentVNode("", true),
                    (model.zh_enabled)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_243, [
                          (_openBlock(), _createElementBlock(_Fragment, null, _renderList(ZH_OPTIONS, (opt) => {
                            return _createElementVNode("label", {
                              key: opt.value,
                              class: _normalizeClass(["radio-item", { picked: model.subtitle_zh_convert === opt.value }])
                            }, [
                              _createElementVNode("input", {
                                type: "radio",
                                value: opt.value,
                                checked: model.subtitle_zh_convert === opt.value,
                                onChange: $event => (model.subtitle_zh_convert = opt.value)
                              }, null, 40, _hoisted_244),
                              _createElementVNode("span", null, _toDisplayString(opt.title), 1)
                            ], 2)
                          }), 64))
                        ]))
                      : _createCommentVNode("", true),
                    (model.zh_enabled)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                          _createElementVNode("div", _hoisted_245, [
                            _createElementVNode("div", _hoisted_246, [
                              _cache[364] || (_cache[364] = _createElementVNode("span", { class: "dep-name" }, "依赖总览", -1)),
                              _cache[365] || (_cache[365] = _createElementVNode("span", { class: "dep-hint" }, "各项是否可用，点右侧「刷新」重新检测", -1)),
                              _createElementVNode("span", _hoisted_247, [
                                _createVNode(_component_v_btn, {
                                  size: "x-small",
                                  variant: "text",
                                  "prepend-icon": "mdi-refresh",
                                  onClick: loadTextlibStatus
                                }, {
                                  default: _withCtx(() => [...(_cache[363] || (_cache[363] = [
                                    _createTextVNode("刷新", -1)
                                  ]))]),
                                  _: 1
                                })
                              ])
                            ]),
                            _createElementVNode("div", _hoisted_248, [
                              _cache[366] || (_cache[366] = _createElementVNode("span", { class: "dep-name" }, "opencc", -1)),
                              _createElementVNode("span", {
                                class: _normalizeClass(["dep-state", openccStatus.value && openccStatus.value.opencc_available ? 'ok' : 'bad'])
                              }, _toDisplayString(openccStatus.value && openccStatus.value.opencc_available ? '✓' : '✗'), 3),
                              _createElementVNode("span", _hoisted_249, _toDisplayString(openccStatusText.value), 1)
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_250, [
                            _cache[367] || (_cache[367] = _createTextVNode(" 当前容器：架构 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.arch) || '未知'), 1),
                            _cache[368] || (_cache[368] = _createTextVNode(" · Python ", -1)),
                            _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.python_version) || '未知'), 1),
                            _cache[369] || (_cache[369] = _createTextVNode(" （离线安装的 wheel 文件名须包含 ", -1)),
                            _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.python_tag) || 'cpXXX'), 1),
                            _cache[370] || (_cache[370] = _createTextVNode(" 与本机架构） ", -1))
                          ]),
                          _createElementVNode("div", _hoisted_251, [
                            _createElementVNode("div", _hoisted_252, [
                              _cache[372] || (_cache[372] = _createTextVNode("opencc ", -1)),
                              (openccStatus.value && openccStatus.value.opencc_available)
                                ? (_openBlock(), _createBlock(_component_v_chip, {
                                    key: 0,
                                    color: "success",
                                    size: "small",
                                    variant: "tonal"
                                  }, {
                                    default: _withCtx(() => [...(_cache[371] || (_cache[371] = [
                                      _createTextVNode("已就绪", -1)
                                    ]))]),
                                    _: 1
                                  }))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("div", _hoisted_253, [
                              _cache[373] || (_cache[373] = _createElementVNode("div", { class: "cell-label" }, "opencc 安装目录", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.opencc_dir,
                                "onUpdate:modelValue": _cache[95] || (_cache[95] = $event => ((model.opencc_dir) = $event)),
                                density: "compact",
                                variant: "outlined",
                                "hide-details": "",
                                placeholder: "/config/tools/opencc",
                                onBlur: loadTextlibStatus
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_254, _toDisplayString(openccStatusText.value), 1)
                            ]),
                            _createElementVNode("div", _hoisted_255, [
                              _createVNode(_component_v_btn, {
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download-box",
                                size: "small",
                                loading: openccInstalling.value,
                                onClick: installOpencc
                              }, {
                                default: _withCtx(() => [...(_cache[374] || (_cache[374] = [
                                  _createTextVNode("安装 / 修复", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                "prepend-icon": "mdi-refresh",
                                size: "small",
                                onClick: loadTextlibStatus
                              }, {
                                default: _withCtx(() => [...(_cache[375] || (_cache[375] = [
                                  _createTextVNode("刷新状态", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                variant: "text",
                                color: "error",
                                size: "x-small",
                                disabled: openccInstalling.value || !openccStatus.value || !openccStatus.value.opencc_available,
                                onClick: uninstallOpencc
                              }, {
                                default: _withCtx(() => [...(_cache[376] || (_cache[376] = [
                                  _createTextVNode("卸载", -1)
                                ]))]),
                                _: 1
                              }, 8, ["disabled"])
                            ]),
                            (openccMessage.value)
                              ? (_openBlock(), _createBlock(_component_v_alert, {
                                  key: 0,
                                  type: openccOk.value ? 'success' : 'error',
                                  variant: "tonal",
                                  density: "compact",
                                  class: "mt-2",
                                  style: {"white-space":"pre-line"}
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(openccMessage.value), 1)
                                  ]),
                                  _: 1
                                }, 8, ["type"]))
                              : _createCommentVNode("", true),
                            _createElementVNode("div", _hoisted_256, [
                              _createElementVNode("div", _hoisted_257, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[96] || (_cache[96] = $event => (toggleGuide('G9-on')))
                                }, [
                                  _cache[377] || (_cache[377] = _createElementVNode("span", { class: "install-guide__title" }, "在线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G9-on'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_258, [...(_cache[378] || (_cache[378] = [
                                  _createElementVNode("ol", { class: "install-guide__list" }, [
                                    _createElementVNode("li", null, "容器能访问 pypi.org 时点「安装 / 修复」，插件按当前容器架构与 Python 版本自动选择并下载对应 wheel"),
                                    _createElementVNode("li", null, "装完自动清除导入缓存并试导入，状态显示「可用（OpenCC x.y.z）」即完成"),
                                    _createElementVNode("li", null, "未安装时繁体字幕仍会被识别为中文并照常入库，只是保持繁体原样不转换")
                                  ], -1)
                                ]))], 512), [
                                  [_vShow, guideOpen['G9-on']]
                                ])
                              ]),
                              _createElementVNode("div", _hoisted_259, [
                                _createElementVNode("div", {
                                  class: "install-guide__acc-head",
                                  onClick: _cache[97] || (_cache[97] = $event => (toggleGuide('G9-off')))
                                }, [
                                  _cache[379] || (_cache[379] = _createElementVNode("span", { class: "install-guide__title" }, "离线安装", -1)),
                                  _createVNode(_component_v_icon, { size: "18" }, {
                                    default: _withCtx(() => [
                                      _createTextVNode(_toDisplayString(guideOpen['G9-off'] ? 'mdi-chevron-up' : 'mdi-chevron-down'), 1)
                                    ]),
                                    _: 1
                                  })
                                ]),
                                _withDirectives(_createElementVNode("div", _hoisted_260, [
                                  _createElementVNode("ol", _hoisted_261, [
                                    _createElementVNode("li", null, [
                                      _cache[380] || (_cache[380] = _createElementVNode("strong", null, "opencc 是 C++ 扩展，必须选与容器「架构 + Python 版本」完全匹配的 wheel", -1)),
                                      _cache[381] || (_cache[381] = _createTextVNode("，选错装完仍不可用。 当前容器：架构 ", -1)),
                                      _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.arch) || '未知'), 1),
                                      _cache[382] || (_cache[382] = _createTextVNode(" · Python ", -1)),
                                      _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.python_version) || '未知'), 1),
                                      _cache[383] || (_cache[383] = _createTextVNode(" （文件名需含 ", -1)),
                                      _createElementVNode("code", null, _toDisplayString((openccStatus.value && openccStatus.value.python_tag) || 'cpXXX'), 1),
                                      _cache[384] || (_cache[384] = _createTextVNode(" 与对应架构） ", -1))
                                    ]),
                                    _cache[385] || (_cache[385] = _createElementVNode("li", null, [
                                      _createTextVNode(" 在 "),
                                      _createElementVNode("a", {
                                        href: "https://pypi.org/project/opencc/#files",
                                        target: "_blank",
                                        rel: "noopener"
                                      }, "opencc 下载页"),
                                      _createTextVNode(" 选文件：x86_64 取含 "),
                                      _createElementVNode("code", null, "manylinux"),
                                      _createTextVNode(" + "),
                                      _createElementVNode("code", null, "x86_64"),
                                      _createTextVNode(" 的，ARM64 取含 "),
                                      _createElementVNode("code", null, "aarch64"),
                                      _createTextVNode(" 的 ")
                                    ], -1)),
                                    _cache[386] || (_cache[386] = _createElementVNode("li", null, [
                                      _createTextVNode(" 或在联网机器上 "),
                                      _createElementVNode("code", null, "uv pip download opencc -d ./wheels"),
                                      _createTextVNode("（架构不同时加 "),
                                      _createElementVNode("code", null, "--python-platform aarch64-manylinux2014"),
                                      _createTextVNode(" 之类的参数） ")
                                    ], -1)),
                                    _cache[387] || (_cache[387] = _createElementVNode("li", null, "把 .whl 上传到上面的目录，再点一次「安装 / 修复」；刷新状态确认「可用」", -1))
                                  ])
                                ], 512), [
                                  [_vShow, guideOpen['G9-off']]
                                ])
                              ])
                            ])
                          ])
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[388] || (_cache[388] = [
                    _createTextVNode("AI 翻译", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_262, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.ai_translate_enabled,
                        "onUpdate:modelValue": _cache[98] || (_cache[98] = $event => ((model.ai_translate_enabled) = $event)),
                        label: "非中文字幕自动 AI 翻译",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[389] || (_cache[389] = _createElementVNode("div", { class: "switch-hint" }, " 搜索到的字幕都不是中文时，调用 MoviePilot 内置 AI（当前模型）译成简体中文， 另存为带「AI-翻译」标记的外挂字幕；已有的人工中文字幕不会被覆盖。 ", -1))
                    ]),
                    (model.ai_translate_enabled)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                          _createElementVNode("div", _hoisted_263, [
                            _createElementVNode("div", _hoisted_264, [
                              _cache[390] || (_cache[390] = _createElementVNode("div", { class: "cell-label" }, "只搜到非中文字幕满多少天才翻译（天）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.ai_translate_days,
                                "onUpdate:modelValue": _cache[99] || (_cache[99] = $event => ((model.ai_translate_days) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                min: "0",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[391] || (_cache[391] = _createElementVNode("div", { class: "cell-hint" }, " 连续这么多天都只能搜到非中文字幕才交给 AI 翻译；0 表示只要有非中文候选就翻译。 点海报上的灰色 AI 标记可对单部影片跳过此限制。 ", -1))
                            ]),
                            _createElementVNode("div", _hoisted_265, [
                              _cache[392] || (_cache[392] = _createElementVNode("div", { class: "cell-label" }, "每日翻译上限（部）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.ai_translate_daily_limit,
                                "onUpdate:modelValue": _cache[100] || (_cache[100] = $event => ((model.ai_translate_daily_limit) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                min: "0",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[393] || (_cache[393] = _createElementVNode("div", { class: "cell-hint" }, "每天最多翻译多少部；0 表示不限。用于控制费用", -1))
                            ]),
                            _createElementVNode("div", _hoisted_266, [
                              _cache[394] || (_cache[394] = _createElementVNode("div", { class: "cell-label" }, "每轮翻译上限（部）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.ai_translate_per_run_limit,
                                "onUpdate:modelValue": _cache[101] || (_cache[101] = $event => ((model.ai_translate_per_run_limit) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                min: "0",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[395] || (_cache[395] = _createElementVNode("div", { class: "cell-hint" }, "一次补齐任务里最多翻译几部，避免长时间占用队列；0 表示不限", -1))
                            ]),
                            _createElementVNode("div", _hoisted_267, [
                              _cache[396] || (_cache[396] = _createElementVNode("div", { class: "cell-label" }, "调用间隔（秒）", -1)),
                              _createVNode(_component_v_text_field, {
                                modelValue: model.ai_translate_min_interval,
                                "onUpdate:modelValue": _cache[102] || (_cache[102] = $event => ((model.ai_translate_min_interval) = $event)),
                                modelModifiers: { number: true },
                                type: "number",
                                min: "0",
                                density: "compact",
                                variant: "outlined",
                                "hide-details": ""
                              }, null, 8, ["modelValue"]),
                              _cache[397] || (_cache[397] = _createElementVNode("div", { class: "cell-hint" }, "两次模型请求之间的最小间隔，防止触发限速", -1))
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_268, [
                            _createVNode(_component_v_switch, {
                              modelValue: model.ai_translate_embedded,
                              "onUpdate:modelValue": _cache[103] || (_cache[103] = $event => ((model.ai_translate_embedded) = $event)),
                              label: "内封字幕只有非中文时，抽取并翻译成外挂",
                              "hide-details": "",
                              inset: "",
                              density: "compact"
                            }, null, 8, ["modelValue"]),
                            _cache[398] || (_cache[398] = _createElementVNode("div", { class: "switch-hint" }, " 视频内嵌的若是文本字幕（SRT/ASS 等），可直接抽取并翻译；PGS 图形字幕无法取文本，会跳过。 ", -1))
                          ]),
                          _createElementVNode("div", _hoisted_269, [
                            _cache[400] || (_cache[400] = _createElementVNode("div", null, [
                              _createElementVNode("div", { class: "cell-label" }, "翻译时间"),
                              _createElementVNode("div", { class: "cell-hint" }, " 只有落在这些时间段内才会调用 AI（DeepSeek 高峰时段价格是空闲时段的两倍）。 不添加任何规则时不受时间限制；起止时间可跨零点，例如 18:00-09:00。 ")
                            ], -1)),
                            _createVNode(_component_v_btn, {
                              size: "small",
                              variant: "tonal",
                              color: "primary",
                              "prepend-icon": "mdi-plus",
                              onClick: addAiWindow
                            }, {
                              default: _withCtx(() => [...(_cache[399] || (_cache[399] = [
                                _createTextVNode(" 添加时间段 ", -1)
                              ]))]),
                              _: 1
                            })
                          ]),
                          (!(model.ai_translate_windows || []).length)
                            ? (_openBlock(), _createElementBlock("div", _hoisted_270, " 未设置时间窗：全天允许 AI 翻译 "))
                            : _createCommentVNode("", true),
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList((model.ai_translate_windows || []), (win, index) => {
                            return (_openBlock(), _createElementBlock("div", {
                              key: index,
                              class: "ai-window-row"
                            }, [
                              _createElementVNode("div", _hoisted_271, [
                                (_openBlock(), _createElementBlock(_Fragment, null, _renderList(WEEK_LABELS, (label, day) => {
                                  return _createElementVNode("button", {
                                    key: day,
                                    type: "button",
                                    class: _normalizeClass(["ai-day-chip", { on: (win.days || []).includes(day) }]),
                                    onClick: $event => (toggleAiDay(win, day))
                                  }, _toDisplayString(label), 11, _hoisted_272)
                                }), 64))
                              ]),
                              _createElementVNode("div", _hoisted_273, [
                                _createVNode(_component_v_text_field, {
                                  modelValue: win.start,
                                  "onUpdate:modelValue": $event => ((win.start) = $event),
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": "",
                                  placeholder: "18:00",
                                  class: "ai-time-field"
                                }, null, 8, ["modelValue", "onUpdate:modelValue"]),
                                _cache[401] || (_cache[401] = _createElementVNode("span", { class: "ai-time-sep" }, "至", -1)),
                                _createVNode(_component_v_text_field, {
                                  modelValue: win.end,
                                  "onUpdate:modelValue": $event => ((win.end) = $event),
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": "",
                                  placeholder: "09:00",
                                  class: "ai-time-field"
                                }, null, 8, ["modelValue", "onUpdate:modelValue"])
                              ]),
                              _createElementVNode("div", _hoisted_274, _toDisplayString(aiDaysText(win.days)) + " " + _toDisplayString(win.start) + "-" + _toDisplayString(win.end), 1),
                              _createVNode(_component_v_btn, {
                                icon: "mdi-delete-outline",
                                size: "x-small",
                                variant: "text",
                                color: "error",
                                onClick: $event => (removeAiWindow(index))
                              }, null, 8, ["onClick"])
                            ]))
                          }), 128)),
                          _createElementVNode("div", _hoisted_275, [
                            _createVNode(_component_v_btn, {
                              variant: "text",
                              "prepend-icon": "mdi-refresh",
                              size: "small",
                              onClick: loadAiStatus
                            }, {
                              default: _withCtx(() => [...(_cache[402] || (_cache[402] = [
                                _createTextVNode("刷新状态", -1)
                              ]))]),
                              _: 1
                            })
                          ]),
                          _createElementVNode("div", _hoisted_276, _toDisplayString(aiStatusText.value), 1)
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            })
          ], 512), [
            [_vShow, tab.value === 'language']
          ]),
          _withDirectives(_createElementVNode("div", _hoisted_277, [
            _createVNode(_component_v_card, {
              variant: "flat",
              class: "block"
            }, {
              default: _withCtx(() => [
                _createVNode(_component_v_card_title, { class: "block-title" }, {
                  default: _withCtx(() => [...(_cache[403] || (_cache[403] = [
                    _createTextVNode("代理", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_card_text, null, {
                  default: _withCtx(() => [
                    _createElementVNode("div", _hoisted_278, [
                      _createVNode(_component_v_switch, {
                        modelValue: model.proxy_enabled,
                        "onUpdate:modelValue": _cache[104] || (_cache[104] = $event => ((model.proxy_enabled) = $event)),
                        label: "启用代理",
                        "hide-details": "",
                        inset: "",
                        density: "compact"
                      }, null, 8, ["modelValue"]),
                      _cache[404] || (_cache[404] = _createElementVNode("div", { class: "switch-hint" }, " 关闭后所有字幕来源一律直连，各来源的「使用代理」开关也会失效 ", -1))
                    ]),
                    (model.proxy_enabled)
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                          _createElementVNode("div", _hoisted_279, [
                            _cache[405] || (_cache[405] = _createElementVNode("div", { class: "cell-label" }, "代理模式", -1)),
                            _createVNode(_component_v_select, {
                              modelValue: model.proxy_mode,
                              "onUpdate:modelValue": _cache[105] || (_cache[105] = $event => ((model.proxy_mode) = $event)),
                              items: PROXY_MODES,
                              "item-title": "title",
                              "item-value": "value",
                              density: "compact",
                              variant: "outlined",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _createElementVNode("div", _hoisted_280, _toDisplayString(proxyModeHint.value), 1)
                          ]),
                          (model.proxy_mode === 'custom')
                            ? (_openBlock(), _createElementBlock("div", _hoisted_281, [
                                _createVNode(_component_v_select, {
                                  modelValue: model.proxy_protocol,
                                  "onUpdate:modelValue": _cache[106] || (_cache[106] = $event => ((model.proxy_protocol) = $event)),
                                  items: ['http', 'https', 'socks5', 'socks5h'],
                                  label: "代理协议",
                                  density: "compact",
                                  variant: "outlined",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"]),
                                _createElementVNode("div", _hoisted_282, [
                                  _cache[406] || (_cache[406] = _createElementVNode("div", { class: "cell-label" }, "代理地址", -1)),
                                  _createVNode(_component_v_text_field, {
                                    modelValue: model.proxy_address,
                                    "onUpdate:modelValue": _cache[107] || (_cache[107] = $event => ((model.proxy_address) = $event)),
                                    density: "compact",
                                    variant: "outlined",
                                    "hide-details": "",
                                    placeholder: "如 192.168.1.10 或 proxy.example.com"
                                  }, null, 8, ["modelValue"])
                                ]),
                                _createElementVNode("div", _hoisted_283, [
                                  _cache[407] || (_cache[407] = _createElementVNode("div", { class: "cell-label" }, "代理端口", -1)),
                                  _createVNode(_component_v_text_field, {
                                    modelValue: model.proxy_port,
                                    "onUpdate:modelValue": _cache[108] || (_cache[108] = $event => ((model.proxy_port) = $event)),
                                    modelModifiers: { number: true },
                                    type: "number",
                                    density: "compact",
                                    variant: "outlined",
                                    "hide-details": "",
                                    placeholder: "如 7890"
                                  }, null, 8, ["modelValue"])
                                ]),
                                _createElementVNode("div", _hoisted_284, [
                                  _createVNode(_component_v_switch, {
                                    modelValue: model.proxy_need_auth,
                                    "onUpdate:modelValue": _cache[109] || (_cache[109] = $event => ((model.proxy_need_auth) = $event)),
                                    label: "需要账号密码",
                                    "hide-details": "",
                                    inset: "",
                                    density: "compact"
                                  }, null, 8, ["modelValue"])
                                ]),
                                (model.proxy_need_auth)
                                  ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                                      _createVNode(_component_v_text_field, {
                                        modelValue: model.proxy_username,
                                        "onUpdate:modelValue": _cache[110] || (_cache[110] = $event => ((model.proxy_username) = $event)),
                                        label: "代理用户名",
                                        density: "compact",
                                        variant: "outlined",
                                        "hide-details": ""
                                      }, null, 8, ["modelValue"]),
                                      _createVNode(_component_v_text_field, {
                                        modelValue: model.proxy_password,
                                        "onUpdate:modelValue": _cache[111] || (_cache[111] = $event => ((model.proxy_password) = $event)),
                                        label: "代理密码",
                                        density: "compact",
                                        variant: "outlined",
                                        "hide-details": "",
                                        placeholder: "留空表示不修改"
                                      }, null, 8, ["modelValue"])
                                    ], 64))
                                  : _createCommentVNode("", true)
                              ]))
                            : _createCommentVNode("", true),
                          (model.proxy_mode === 'custom' && (!model.proxy_address || !model.proxy_port))
                            ? (_openBlock(), _createBlock(_component_v_alert, {
                                key: 1,
                                type: "warning",
                                variant: "tonal",
                                density: "compact",
                                class: "mt-2"
                              }, {
                                default: _withCtx(() => [...(_cache[408] || (_cache[408] = [
                                  _createTextVNode(" 自定义代理需要同时填写地址与端口，否则相关请求将直连 ", -1)
                                ]))]),
                                _: 1
                              }))
                            : _createCommentVNode("", true)
                        ], 64))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ]),
              _: 1
            })
          ], 512), [
            [_vShow, tab.value === 'network']
          ])
        ], 64))
  ]))
}
}

};
const SettingsPane = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-9d25247c"]]);

export { SettingsPane as S, _export_sfc as _, getOverview as a, stopTask as b, callPlugin as c, getMedia as d, getMediaDetail as e, fixTimeline as f, getBootstrap as g, getQueue as h, getConfig as i, startFill as j, queueTask as k, setApi as l, queueAction as q, startScan as s };
