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

export { _export_sfc as _, loadMkvToolnix as a, loadPageData as b, clean as c, reviewConvert as d, reviewSkip as e, reviewChoose as f, loadConfig as g, saveConfig as h, installMkvToolnix as i, loadOptions as l, rescan as r, setApi as s };
