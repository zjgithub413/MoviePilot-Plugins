<script>
/**
 * 错误边界：插件内部渲染出错时只在自己区域内提示，绝不冒泡到宿主前端。
 *
 * 宿主前端把插件组件当作普通组件挂载，插件抛出未捕获异常时整个 Vue 应用会卸载，
 * 表现为页面跳回登录界面。这一层负责兜住，并把崩溃现场写进 sessionStorage，
 * 这样即使页面被踢走，下次打开也能看到上次崩溃的原因。
 */
import { defineComponent, onErrorCaptured, onMounted, ref } from 'vue'

const STORAGE_KEY = 'bdmv.lastError'
const failure = ref(null)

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
    )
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
  const raw = window.sessionStorage.getItem(STORAGE_KEY)
  if (!raw) return null
  const saved = JSON.parse(raw)
  const at = new Date(saved && saved.at).getTime()
  if (!at || Date.now() - at > 5 * 60 * 1000) return null
  return { message: String((saved && saved.message) || '未知错误'), stack: String((saved && saved.stack) || '') }
}

function reset() {
  failure.value = null
}

function reload() {
  window.location.reload()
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
  const text = String(message || '')
  if (/Can't find variable|is not defined|before initialization/i.test(text)) {
    return '本次失败可能是页面里其它组件或插件刚崩过留下的记录，点「重试」重新加载本页即可。'
  }
  if (/Loading chunk|dynamically imported module|Failed to fetch|Importing a module script failed/i.test(text)) {
    return '前端资源没有取到，通常是版本刚更新、旧缓存还在。刷新页面即可加载新版本。'
  }
  return '如果每次打开都这样，请点「刷新页面」；仍不行就把这段记录发给助手排查。'
}

export default defineComponent({
  name: 'PluginBoundary',
  setup() {
    onErrorCaptured((err) => {
      remember(err)
      failure.value = {
        message: describeError(err),
        stack: String((err && err.stack) || '').split('\n').slice(0, 4).join('\n'),
      }
      // 返回 false 阻止向上冒泡
      return false
    })

    onMounted(() => {
      try {
        const saved = lastCrash()
        if (saved) {
          failure.value = { message: '上次崩溃记录：' + saved.message, stack: saved.stack }
        }
        window.sessionStorage.removeItem(STORAGE_KEY)
      } catch (e) {
        // 忽略解析错误
      }
    })

    return { failure, reset, reload, hintOf }
  },
})
</script>

<template>
  <div v-if="failure" class="bdmv-fallback">
    <v-alert type="error" variant="tonal">
      原盘封装页面渲染出错，已隔离，不影响其它页面。
      <div class="bdmv-fallback__message">{{ failure.message }}</div>
      <div class="bdmv-fallback__hint">{{ hintOf(failure.message) }}</div>
      <pre v-if="failure.stack" class="bdmv-fallback__stack">{{ failure.stack }}</pre>
      <div class="bdmv-fallback__actions">
        <v-btn size="small" variant="tonal" @click="reset">重试</v-btn>
        <v-btn size="small" variant="text" @click="reload">刷新页面</v-btn>
      </div>
    </v-alert>
  </div>
  <slot v-else />
</template>

<style scoped>
.bdmv-fallback {
  padding: 16px;
}
.bdmv-fallback__message {
  margin-block-start: 6px;
  font-size: 12px;
  word-break: break-all;
}
.bdmv-fallback__hint {
  margin-block-start: 4px;
  font-size: 12px;
  opacity: 0.85;
}
.bdmv-fallback__stack {
  margin: 6px 0 0;
  font-size: 11px;
  opacity: 0.7;
  white-space: pre-wrap;
}
.bdmv-fallback__actions {
  display: flex;
  gap: 8px;
  margin-block-start: 10px;
}
</style>
