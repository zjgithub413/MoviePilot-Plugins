<script setup>
/**
 * 原盘封装侧栏入口：桌面左侧分区导航，手机折叠为顶部下拉。
 * 分区：总览、待整理、整理明细、设置。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import PluginBoundary from './PluginBoundary.vue'
import OverviewPane from './panes/OverviewPane.vue'
import PendingPane from './panes/PendingPane.vue'
import DetailPane from './panes/DetailPane.vue'
import SettingsPane from './panes/SettingsPane.vue'
import { loadPageData, setApi, scan, stopAllTasks, stopCurrentTask } from '../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
  navKey: { type: String, default: 'main' },
})

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'pending', title: '待整理', icon: 'mdi-disc-alert' },
  { key: 'detail', title: '整理明细', icon: 'mdi-movie-open-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
]

const active = ref('overview')
const loading = ref(false)
const submitting = ref(false)
const stopping = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null)
const report = ref({})
const items = ref([])
const pending = ref([])
const summary = ref({})
const processMode = ref('manual')
const progress = ref({ running: false, percent: 0, done: 0, success: 0, failed: 0, total: 0, item_percent: 0, current: '', stage: '', current_id: '' })
const choices = ref({})
// 是否已提醒过「任务结束」，用于刷新列表时触发子组件更新
const refreshTick = ref(0)
// 记录扫描阶段进度：扫描与整理展示不同按钮
let timer = null
let pollIdle = false
// 防止进度数据变化过快时频繁刷新页面
const pendingCount = computed(() => (pending.value || []).length)
const doneCount = computed(() => (items.value || []).filter(row => row.status === 'done' || row.status === 'skipped').length)

const isScanning = computed(() => {
  const p = progress.value || {}
  const stage = String(p.stage || '')
  const current = String(p.current || '')
  return stage.includes('扫描') || stage.includes('检查') || current.includes('扫描')
})

/**
 * 读取页面数据。
 *
 * @param {boolean} quiet 是否静默刷新（不显示加载状态）
 */
async function refresh(quiet = false) {
  if (!quiet) loading.value = true
  errorMessage.value = ''
  try {
    const data = await loadPageData()
    report.value = (data && data.report) || {}
    items.value = (data && data.items) || []
    pending.value = (data && data.pending) || []
    summary.value = (data && data.summary) || {}
    processMode.value = (data && data.process_mode) || 'manual'
    progress.value = (data && data.progress) || progress.value
    refreshTick.value += 1
    if (progress.value.running) startPolling()
    else if (pollIdle) stopPolling()
  } catch (err) {
    errorMessage.value = '读取数据失败：' + (err && err.message ? err.message : err)
    if (progress.value.running) startPolling()
  } finally {
    loading.value = false
  }
}

/**
 * 启动轮询：进度运行时每 3 秒刷新一次。
 */
function startPolling() {
  if (timer) return
  pollIdle = false
  timer = window.setInterval(async () => {
    try {
      await refresh(true)
      if (!progress.value.running) {
        pollIdle = true
        window.clearInterval(timer)
        timer = null
      }
    } catch (err) {
      // 单次读取失败不中断轮询
      pollIdle = false
    }
  }, 3000)
}

/**
 * 停止轮询。
 */
function stopPolling() {
  if (timer) {
    window.clearInterval(timer)
    timer = null
  }
  pollIdle = true
}

/**
 * 提交扫描任务。
 */
async function startScan() {
  submitting.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    const data = await scan()
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '提交扫描失败'
      return
    }
    successMessage.value = (data && data.message) || '已提交扫描任务'
    await refresh(true)
    startPolling()
  } catch (err) {
    errorMessage.value = '提交扫描失败：' + (err && err.message ? err.message : err)
  } finally {
    submitting.value = false
  }
}

/**
 * 弹出页面内确认框，返回用户是否确认。
 *
 * @param {string} message 确认文案
 * @param {object} options 可选 { title, confirmText, cancelText, destructive }
 * @returns {Promise<boolean>} 用户是否确认
 */
function askConfirm(message, options = {}) {
  return new Promise(resolve => {
    confirmState.value = {
      message,
      title: options.title || '请确认',
      confirmText: options.confirmText || '确定',
      cancelText: options.cancelText || '取消',
      destructive: !!options.destructive,
      resolve,
    }
  })
}

/**
 * 结束当前确认框并返回结果。
 *
 * @param {boolean} confirmed 是否确认
 */
function resolveConfirm(confirmed) {
  const state = confirmState.value
  confirmState.value = null
  if (state && typeof state.resolve === 'function') state.resolve(confirmed)
}

/**
 * 停止当前影片的整理。
 */
async function stopCurrent() {
  if (!(await askConfirm('停止当前影片的整理？会清理已生成的临时文件，原盘保持不动。', { title: '停止当前任务', confirmText: '停止', destructive: true }))) return
  stopping.value = true
  try {
    const data = await stopCurrentTask()
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '停止失败'
    } else {
      successMessage.value = (data && data.message) || '已请求停止当前影片'
      await refresh(true)
    }
  } catch (err) {
    errorMessage.value = '停止失败：' + (err && err.message ? err.message : err)
  } finally {
    stopping.value = false
  }
}

/**
 * 停止全部任务（扫描阶段无需确认）。
 */
async function stopAll() {
  if (!isScanning.value && !(await askConfirm('停止全部整理任务？已完成的影片不受影响，未开始的会标记为手动停止。', { title: '停止全部任务', confirmText: '全部停止', destructive: true }))) return
  stopping.value = true
  try {
    const data = await stopAllTasks()
    if (data && data.success === false) {
      errorMessage.value = (data && data.message) || '停止失败'
    } else {
      successMessage.value = (data && data.message) || '已请求停止全部任务'
      await refresh(true)
    }
  } catch (err) {
    errorMessage.value = '停止失败：' + (err && err.message ? err.message : err)
  } finally {
    stopping.value = false
  }
}

/**
 * 收到子页面操作结果提示。
 *
 * @param {string} text 提示文案
 */
function notify(text) {
  successMessage.value = text || ''
  refresh(true)
}

/**
 * 收到子页面错误提示。
 *
 * @param {string} text 错误文案
 */
function notifyError(text) {
  errorMessage.value = text || ''
}

onMounted(async () => {
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api)
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  await refresh()
})

onUnmounted(stopPolling)
</script>

<template>
  <PluginBoundary>
    <div class="bdmv-page">
      <header class="bdmv-header">
        <div class="bdmv-identity">
          <v-icon icon="mdi-disc" color="primary" size="28" />
          <div>
            <h1>原盘封装</h1>
            <p>扫描媒体库中的蓝光原盘电影，逐部无损转封装为MKV并整理刮削，完成后删除原盘文件</p>
          </div>
        </div>
      </header>

      <v-select
        class="bdmv-mobile-select"
        :model-value="active"
        :items="SECTIONS"
        item-title="title"
        item-value="key"
        placeholder="选择分区"
        hide-details
        @update:model-value="(value) => (active = value)"
      >
        <template #item="{ props: itemProps, item }">
          <v-list-item v-bind="itemProps" :prepend-icon="item.raw.icon" />
        </template>
        <template #selection="{ item }">
          <span class="bdmv-mobile-selected">{{ item.raw.title }}</span>
        </template>
      </v-select>

      <div class="bdmv-layout">
        <aside class="bdmv-rail">
          <div class="bdmv-rail-head">
            <span class="text-subtitle-2">分区</span>
          </div>
          <div class="bdmv-rail-list">
            <button
              v-for="section in SECTIONS"
              :key="section.key"
              type="button"
              class="bdmv-rail-item"
              :class="{ 'bdmv-rail-item--active': section.key === active }"
              :aria-pressed="section.key === active"
              @click="active = section.key"
            >
              <v-icon :icon="section.icon" size="20" />
              <span>{{ section.title }}</span>
              <span v-if="section.key === 'pending' && pendingCount" class="bdmv-badge">{{ pendingCount }}</span>
              <span v-else-if="section.key === 'detail' && doneCount" class="bdmv-count">{{ doneCount }}</span>
            </button>
          </div>
          <div class="bdmv-rail-foot">
            <div class="bdmv-foot-label">最近检查</div>
            <div class="bdmv-foot-value">{{ summary.last_check || '尚未扫描' }}</div>
            <div class="bdmv-foot-label mt-1">运行状态</div>
            <div class="bdmv-foot-value">{{ progress.running ? (isScanning ? '扫描中' : '整理中') : '空闲' }}</div>
          </div>
        </aside>

        <main class="bdmv-workspace">
          <v-alert v-if="errorMessage" type="error" variant="tonal" density="compact" closable class="mb-2" @click:close="errorMessage = ''">{{ errorMessage }}</v-alert>
          <v-alert v-if="successMessage" type="success" variant="tonal" density="compact" closable class="mb-2" @click:close="successMessage = ''">{{ successMessage }}</v-alert>

          <OverviewPane
            v-if="active === 'overview'"
            :report="report"
            :items="items"
            :pending="pending"
            :summary="summary"
            :progress="progress"
            :process-mode="processMode"
            :loading="loading"
            :stopping="stopping"
            :is-scanning="isScanning"
            @refresh="refresh()"
            @scan="startScan"
            @stop-current="stopCurrent"
            @stop-all="stopAll"
            @goto="(key) => (active = key)"
            @notify="notify"
            @notify-error="notifyError"
          />
          <PendingPane
            v-else-if="active === 'pending'"
            :pending="pending"
            :progress="progress"
            :process-mode="processMode"
            :loading="loading"
            :choices="choices"
            :refresh-tick="refreshTick"
            @refresh="refresh(true)"
            @notify="notify"
            @notify-error="notifyError"
            @choice="(payload) => (choices = { ...choices, ...payload })"
          />
          <DetailPane
            v-else-if="active === 'detail'"
            :items="items"
            :loading="loading"
            :refresh-tick="refreshTick"
            @refresh="refresh(true)"
            @notify="notify"
            @notify-error="notifyError"
          />
          <SettingsPane
            v-else
            :api="api"
            :plugin-id="pluginId"
            @notify="notify"
            @notify-error="notifyError"
          />
        </main>
      </div>

      <!-- 页面内确认框：不使用 window.confirm，兼容 iOS WebView -->
      <v-dialog :model-value="!!confirmState" max-width="420" @update:model-value="(v) => !v && resolveConfirm(false)">
        <v-card v-if="confirmState">
          <v-card-title class="text-subtitle-1">{{ confirmState.title }}</v-card-title>
          <v-card-text>{{ confirmState.message }}</v-card-text>
          <v-card-actions>
            <v-spacer />
            <v-btn variant="text" @click="resolveConfirm(false)">{{ confirmState.cancelText }}</v-btn>
            <v-btn :color="confirmState.destructive ? 'error' : 'primary'" variant="flat" @click="resolveConfirm(true)">{{ confirmState.confirmText }}</v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>
    </div>
  </PluginBoundary>
</template>

<style scoped>
.bdmv-page { display: flex; flex-direction: column; gap: 14px; padding: 16px; min-inline-size: 0; }
.bdmv-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.bdmv-identity { display: flex; align-items: center; gap: 10px; }
.bdmv-identity h1 { margin: 0; font-size: 1.35rem; font-weight: 600; line-height: 1.25; }
.bdmv-identity p { margin: 2px 0 0; font-size: 0.75rem; opacity: 0.7; }
.bdmv-header-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.bdmv-mobile-select { display: none; }
.bdmv-layout { display: grid; grid-template-columns: minmax(12.5rem, 0.28fr) minmax(0, 1.72fr); align-items: start; gap: 18px; min-inline-size: 0; }
.bdmv-rail { position: sticky; top: 76px; display: flex; flex-direction: column; gap: 10px; max-block-size: calc(100dvh - 104px); padding: 12px; overflow-y: auto; border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 12px; }
.bdmv-rail-head { display: flex; align-items: center; justify-content: space-between; padding-inline: 4px; }
.bdmv-rail-list { display: flex; flex-direction: column; gap: 6px; }
.bdmv-rail-item { appearance: none; display: flex; align-items: center; gap: 10px; inline-size: 100%; padding: 10px 12px; border: 1px solid transparent; border-radius: 10px; color: rgb(var(--v-theme-on-surface)); background: transparent; font: inherit; text-align: start; cursor: pointer; transition: background-color 0.15s ease, border-color 0.15s ease; }
.bdmv-rail-item:hover { background: rgba(var(--v-theme-on-surface), 0.06); }
.bdmv-rail-item--active { border-color: rgba(var(--v-theme-primary), 0.35); background: rgba(var(--v-theme-primary), 0.12); font-weight: 600; }
.bdmv-badge { margin-inline-start: auto; padding: 0 7px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(var(--v-theme-warning), 0.18); color: rgb(var(--v-theme-warning)); }
.bdmv-count { margin-inline-start: auto; font-size: 11px; opacity: 0.6; }
.bdmv-rail-foot { margin-block-start: auto; padding: 8px 4px 0; border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.bdmv-foot-label { font-size: 11px; opacity: 0.6; }
.bdmv-foot-value { font-size: 12px; opacity: 0.85; }
.bdmv-workspace { min-inline-size: 0; }

@media (max-width: 959px) {
  .bdmv-page { padding: 12px; }
  .bdmv-rail { display: none; }
  .bdmv-mobile-select { display: block; }
  .bdmv-layout { grid-template-columns: 1fr; }
}
</style>
