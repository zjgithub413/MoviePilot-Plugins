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

export { _export_sfc as _, loadMkvToolnix as a, loadOptions as b, loadPreview as c, resetFailed as d, recheckOutput as e, restoreDone as f, lockCheck as g, lockApply as h, installMkvToolnix as i, loadConfig as j, saveConfig as k, loadMountCapability as l, loadPageData as m, stopAllTasks as n, stopCurrentTask as o, processItems as p, scan as q, recheckVideo as r, setApi as s };
