/**
 * 页面错误防护：隔离渲染与数据处理异常，避免用户被意外跳出当前页面。
 *
 * 这里只处理本插件页面内的异常，不改变宿主的登录与路由逻辑。
 */

/**
 * 包装异步动作，捕获异常后交给页面提示，而不是抛出未处理的 Promise 拒绝。
 *
 * @param {Function} action 待执行的异步动作
 * @param {Function} onError 错误提示回调
 * @returns {Function} 包装后的函数
 */
export function guard(action, onError) {
  return async (...args) => {
    try {
      return await action(...args)
    } catch (err) {
      const message = err && err.message ? err.message : String(err)
      if (typeof onError === 'function') onError(message)
      return undefined
    }
  }
}

/**
 * 为元素安全地绑定嵌套属性访问，避免因数据缺字段抛错导致白屏。
 *
 * @param {object} source 数据对象
 * @param {string} fallback 默认值
 * @returns {object} 原始对象
 */
export function safeObject(source, fallback = {}) {
  return source && typeof source === 'object' ? source : fallback
}
