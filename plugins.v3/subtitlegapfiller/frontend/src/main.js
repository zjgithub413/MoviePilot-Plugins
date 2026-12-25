/**
 * 开发预览入口。
 *
 * 打包产物里的样式与组件全部由宿主提供：这里不再引入 vuetify/styles，
 * 也不注册 Vuetify 组件——宿主已加载过一份，插件再注入会重复全局样式并导致宿主前端崩溃。
 */
import { createApp } from 'vue'
import AppPage from './components/AppPage.vue'

createApp(AppPage).mount('#app')
