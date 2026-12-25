<script setup>
/**
 * 总览：最近检查、进度、清理概况与快捷入口。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { loadPageData, rescan as submitRescan } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['refresh', 'goto'])

const localData = ref(props.data || {})
const loading = ref(false)
const scanning = ref(false)
const error = ref('')
const message = ref('')
let timer = null

const report = computed(() => (localData.value && localData.value.report) || {})
const pending = computed(() => (localData.value && localData.value.pending) || [])
const review = computed(() => (localData.value && localData.value.review) || [])
const reviewExtra = computed(() => (localData.value && localData.value.review_extra) || [])
const progress = computed(() => (localData.value && localData.value.progress) || {})
const summary = computed(() => {
  const r = report.value || {}
  return {
    time: r.time || '暂无记录',
    mode: (localData.value && localData.value.clean_mode) === 'manual' ? '手动清理' : '自动清理',
    mappings: (localData.value && localData.value.mapping_count) || 0,
    checked: r.entry_count || 0,
    duplicates: r.duplicate_count || 0,
    cleaned: r.cleaned_count || 0,
    handled: r.handled_count || 0,
    pending: pending.value.length,
    review: review.value.length,
  }
})

const progressText = computed(() => {
  const p = progress.value || {}
  return p.current || (p.running ? '正在扫描…' : '空闲')
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    localData.value = (await loadPageData()) || {}
  } catch (err) {
    error.value = '读取检查结果失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
  }
}

async function doScan() {
  scanning.value = true
  error.value = ''
  message.value = ''
  try {
    const data = await submitRescan()
    message.value = (data && data.message) || '已提交扫描任务'
    startPolling()
  } catch (err) {
    error.value = '提交扫描失败：' + (err && err.message ? err.message : err)
  } finally {
    scanning.value = false
  }
}

function startPolling() {
  stopPolling()
  timer = window.setInterval(async () => {
    try {
      const data = await loadPageData()
      localData.value = data || {}
      if (!(data && data.progress && data.progress.running)) {
        stopPolling()
      }
    } catch (err) {
      stopPolling()
    }
  }, 3000)
}

function stopPolling() {
  if (timer) {
    window.clearInterval(timer)
    timer = null
  }
}

onMounted(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data
  else await load()
  if (progress.value && progress.value.running) startPolling()
})

onBeforeUnmount(() => stopPolling())
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>总览</h2>
        <p>同一部电影同时存在多个版本时，按规则组保留优先级最高的版本</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="load">刷新</v-btn>
        <v-btn color="primary" variant="tonal" prepend-icon="mdi-radar" :loading="scanning" :disabled="progress.running" @click="doScan">
          立即扫描
        </v-btn>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>
    <v-alert v-if="message" type="success" variant="tonal" density="compact">{{ message }}</v-alert>

    <v-card v-if="progress.running" variant="tonal" class="block">
      <v-card-title class="block-title">当前任务</v-card-title>
      <v-card-text>
        <div class="progress-row">
          <div class="progress-head">
            <span class="progress-label">正在扫描：{{ progressText }}</span>
            <span class="progress-percent">{{ progress.percent || 0 }}%</span>
          </div>
          <v-progress-linear :model-value="progress.percent || 0" :indeterminate="!progress.total" height="10" rounded color="primary" />
          <div class="progress-text">{{ progress.done || 0 }} / {{ progress.total || '…' }}</div>
        </div>
      </v-card-text>
    </v-card>

    <div class="stat-grid">
      <v-card variant="flat" class="stat-card" @click="emit('goto', 'pending')">
        <div class="stat-label">待清理</div>
        <div class="stat-value">{{ summary.pending }}</div>
        <div class="stat-hint">手动清理模式下需确认后删除</div>
      </v-card>
      <v-card variant="flat" class="stat-card" @click="emit('goto', 'review')">
        <div class="stat-label">待人工对比</div>
        <div class="stat-value">{{ summary.review }}</div>
        <div class="stat-hint">{{ reviewExtra.length }} 部由待清理转入</div>
      </v-card>
      <v-card variant="flat" class="stat-card">
        <div class="stat-label">最近检查</div>
        <div class="stat-value stat-value--sm">{{ summary.time }}</div>
        <div class="stat-hint">{{ summary.mode }} · {{ summary.mappings }} 组映射</div>
      </v-card>
      <v-card variant="flat" class="stat-card">
        <div class="stat-label">检查电影目录</div>
        <div class="stat-value">{{ summary.checked }}</div>
        <div class="stat-hint">重复 {{ summary.duplicates }} · 已处理 {{ summary.handled }}</div>
      </v-card>
    </div>

    <v-card variant="flat" class="block">
      <v-card-title class="block-title">清理概况</v-card-title>
      <v-card-text>
        <div class="kv"><span>清理模式</span><strong>{{ summary.mode }}</strong></div>
        <div class="kv"><span>映射组</span><strong>{{ summary.mappings }} 组</strong></div>
        <div class="kv"><span>重复条目</span><strong>{{ summary.duplicates }}</strong></div>
        <div class="kv"><span>历史已清理</span><strong>{{ summary.cleaned }} 部</strong></div>
        <div class="kv"><span>本次已处理</span><strong>{{ summary.handled }}</strong></div>
      </v-card-text>
    </v-card>

  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 14px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.15rem; font-weight: 600; }
.pane-head p { margin: 3px 0 0; font-size: 0.78rem; opacity: 0.7; }
.pane-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.block { border-radius: 12px; }
.block-title { font-size: 0.95rem; font-weight: 600; padding-bottom: 0; }
.progress-row { display: flex; flex-direction: column; gap: 6px; }
.progress-head { display: flex; justify-content: space-between; align-items: center; }
.progress-percent { font-family: monospace; }
.progress-text { font-size: 12px; opacity: 0.75; }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
.stat-card { padding: 14px; cursor: pointer; border-radius: 12px; }
.stat-label { font-size: 12px; opacity: 0.65; }
.stat-value { font-size: 1.5rem; font-weight: 600; line-height: 1.3; }
.stat-value--sm { font-size: 1rem; }
.stat-hint { font-size: 11px; opacity: 0.6; margin-top: 2px; }
.kv { display: flex; justify-content: space-between; padding: 6px 0; font-size: 0.86rem; border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.kv:last-child { border-bottom: 0; }
</style>
