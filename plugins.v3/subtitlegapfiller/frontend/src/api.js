/**
 * 插件前端 API 封装。
 *
 * 插件接口由后端「软鉴权」保护：拿不到宿主身份也不返回 401，而是以 200 返回内存快照。
 * 所以前端不需要任何凭据，也不需要 API 密钥——直接同源请求即可。
 *
 * 唯一要注意的是绝不能主动制造 401：宿主前端有全局 401 拦截器，收到 401 会清掉登录态
 * 并把用户踢回登录页。这里把 401/403 统一翻译成插件内的普通错误。
 */

export const PLUGIN_ID = 'SubtitleGapFiller'

let injectedApi = null

/**
 * 记录宿主注入的 api 客户端。
 *
 * @param {object} api 宿主客户端
 */
export function setApi(api) {
  if (api && typeof api.get === 'function') injectedApi = api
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
export async function callPlugin(path, method = 'GET', body) {
  const relative = String(path).replace(/^\/+/, '')
  if (injectedApi) {
    try {
      const target = `plugin/${PLUGIN_ID}/${relative}`
      if (method === 'GET') return unwrap(await injectedApi.get(target))
      return unwrap(await injectedApi.post(target, body || {}))
    } catch (err) {
      const message = String((err && err.message) || '')
      if (!/401|403|404|not a function|undefined/i.test(message)) throw err
    }
  }
  const init = { method, credentials: 'include', headers: { Accept: 'application/json' } }
  if (body !== undefined && body !== null) {
    init.headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(body)
  }
  return readResponse(await fetch(`/api/v1/plugin/${PLUGIN_ID}/${relative}`, init))
}

export const getStatus = () => callPlugin('status')
export const getBootstrap = (path) => callPlugin(`bootstrap${path ? `?path=${encodeURIComponent(path)}` : ''}`)
export const getOverview = () => callPlugin('overview')
export const getMedia = (params) => callPlugin(`media?${new URLSearchParams(params || {}).toString()}`)
export const getMediaDetail = (key) => callPlugin(`media_detail?key=${encodeURIComponent(key)}`)
export const getLibrary = (params) => callPlugin(`library?${new URLSearchParams(params || {}).toString()}`)
export const getQueue = () => callPlugin('queue')
export const getConfig = () => callPlugin('config')
export const saveConfig = (config) => callPlugin('config', 'POST', config)
export const getOptions = () => callPlugin('options')
export const getMediaServers = () => callPlugin('media_servers')
export const getLibraryPaths = (servers) => callPlugin(`library_paths?server=${encodeURIComponent(servers || '')}`)
// mode 与 path 走查询参数：宿主注入的 api 客户端在 POST 时请求体可能被中间件消费，
// 只放 body 会读不到，导致 mode 永远回落成 full。
export const startScan = (path, mode = 'full') => callPlugin(
  `scan?path=${encodeURIComponent(path || '')}&mode=${encodeURIComponent(mode)}`,
  'POST',
  {})
export const startFill = (payload) => callPlugin('fill', 'POST', payload || {})
export const stopTask = () => callPlugin('stop', 'POST', {})
export const clearRecords = () => callPlugin('clear_records', 'POST', {})
export const testProvider = (provider) => callPlugin('test_provider', 'POST', { provider })
export const fixTimeline = (payload) => callPlugin('fix_timeline', 'POST', payload || {})
export const getTimelineStatus = () => callPlugin('timeline_status')
// 调轴第三方依赖（pysubs2 / webrtcvad-wheels / numpy）：状态、安装、卸载
export const getTimelibStatus = () => callPlugin('timelib_status')
// 图形字幕（PGS）OCR 的运行前提：tesseract + pyav
export const getPgsStatus = () => callPlugin('pgs_status')
export const installTimelib = (packages) => callPlugin('timelib_install', 'POST', packages ? { packages } : {})
export const uninstallTimelib = (packages) => callPlugin('timelib_uninstall', 'POST', packages ? { packages } : {})
export const getSevenZipStatus = () => callPlugin('sevenzip_status')

export const queueAction = (payload) => callPlugin('queue_action', 'POST', payload || {})
export const queueTask = (path) => callPlugin('queue_task?path=' + encodeURIComponent(path))
