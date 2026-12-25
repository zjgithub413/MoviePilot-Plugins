import { createApp } from 'vue'
import AppPage from './components/AppPage.vue'
import Config from './components/Config.vue'

// 宿主把 index-*.js 当作插件默认模块；默认导出 AppPage，同时命名导出配置组件。
export { Config }
export default AppPage

if (typeof document !== 'undefined') {
  const mount = document.getElementById('app')
  if (mount) createApp(AppPage, { api: null, pluginId: 'MovieDuplicateLimiter', navKey: 'main' }).mount(mount)
}
