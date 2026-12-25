<script setup>
/**
 * 总览：摘要卡片、运行进度与快捷入口。
 */
import { computed } from 'vue'

const props = defineProps({
  report: { type: Object, default: () => ({}) },
  items: { type: Array, default: () => [] },
  pending: { type: Array, default: () => [] },
  summary: { type: Object, default: () => ({}) },
  progress: { type: Object, default: () => ({}) },
  processMode: { type: String, default: 'manual' },
  loading: { type: Boolean, default: false },
  stopping: { type: Boolean, default: false },
  isScanning: { type: Boolean, default: false },
})

const emit = defineEmits(['refresh', 'scan', 'stop-current', 'stop-all', 'goto', 'notify', 'notify-error'])

const doneItems = computed(() => (props.items || []).filter(row => row.status === 'done' || row.status === 'skipped'))
const runningRow = computed(() => (props.items || []).find(row => row.status === 'running') || null)
const failedCount = computed(() => (props.pending || []).filter(row => row.status === 'failed').length)

const cards = computed(() => [
  { label: '最近检查', value: (props.summary || {}).last_check || '暂无记录' },
  { label: '检查媒体库 / 下载', value: `${(props.summary || {}).libraries || 0} 个 / ${(props.summary || {}).download_dirs || 0} 个` },
  { label: '检查电影目录', value: `${(props.summary || {}).movie_dirs || 0} 个` },
  { label: '原盘 总数 / 已处理 / 待整理', value: `${(props.summary || {}).disc_count || 0} / ${(props.summary || {}).processed || 0} / ${(props.summary || {}).pending || 0}` },
])

const modeText = computed(() => (props.processMode === 'auto' ? '自动整理' : '手动整理'))
const totalSize = computed(() => {
  const bytes = (props.items || []).reduce((acc, row) => acc + (Number(row.size) || 0), 0)
  if (!bytes) return '-'
  const gb = bytes / 1024 ** 3
  return gb >= 1024 ? `${(gb / 1024).toFixed(1)} TB` : `${gb.toFixed(1)} GB`
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>总览</h2>
        <p>扫描与整理的整体状态，当前模式：{{ modeText }}（{{ processMode === 'manual' ? '进入待整理由你确认' : '扫描后自动开始整理' }}）</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="emit('refresh')">刷新</v-btn>
        <v-btn color="primary" variant="flat" prepend-icon="mdi-radar" @click="emit('scan')">立即扫描</v-btn>
      </div>
    </div>

    <v-alert v-if="(summary.errors || []).length" type="warning" variant="tonal" density="compact">
      {{ (summary.errors || []).join('；') }}
    </v-alert>

    <v-row dense>
      <v-col v-for="card in cards" :key="card.label" cols="6" md="3">
        <v-card variant="tonal" class="pa-3">
          <div class="text-caption text-medium-emphasis">{{ card.label }}</div>
          <div class="text-body-1">{{ card.value }}</div>
        </v-card>
      </v-col>
    </v-row>

    <v-card v-if="progress.running" variant="tonal" class="pa-3">
      <div class="d-flex align-center mb-1">
        <v-icon icon="mdi-filmstrip-box-multiple" size="18" class="me-2" />
        <span class="text-body-2">
          正在处理：{{ progress.current || '准备中' }}
          <span v-if="progress.stage" class="text-medium-emphasis">（{{ progress.stage }}）</span>
        </span>
        <v-spacer />
        <span class="text-caption">{{ progress.done }} / {{ progress.total || '…' }}</span>
      </div>
      <v-progress-linear :model-value="progress.percent || 0" color="primary" height="8" rounded />
      <div class="mt-2 d-flex align-center">
        <span class="text-caption text-medium-emphasis me-2">
          当前影片：{{ runningRow ? runningRow.display_title : progress.current || '-' }}
          <span v-if="runningRow">· {{ runningRow.stage }}</span>
        </span>
        <v-spacer />
        <span class="text-caption">{{ progress.item_percent || 0 }}%</span>
      </div>
      <v-progress-linear :model-value="progress.item_percent || 0" color="info" height="6" rounded class="mt-1" />
      <div v-if="!isScanning" class="text-caption text-medium-emphasis mt-1">
        任务逐部串行执行（已执行 {{ progress.done || 0 }}/{{ progress.total || 0 }}，成功 {{ progress.success || 0 }}，失败 {{ progress.failed || 0 }}）
      </div>
      <div class="mt-2 d-flex align-center flex-wrap" style="gap: 8px">
        <v-btn v-if="isScanning" size="small" variant="flat" color="error" prepend-icon="mdi-stop" :loading="stopping" @click="emit('stop-all')">停止扫描</v-btn>
        <template v-else>
          <v-btn size="small" variant="tonal" color="warning" prepend-icon="mdi-stop-circle-outline" :loading="stopping" @click="emit('stop-current')">停止当前任务</v-btn>
          <v-btn size="small" variant="flat" color="error" prepend-icon="mdi-stop" :loading="stopping" @click="emit('stop-all')">停止全部任务</v-btn>
        </template>
      </div>
    </v-card>

    <div class="stat-grid">
      <v-card variant="tonal" class="stat-card" role="button" tabindex="0" @click="emit('goto', 'pending')" @keyup.enter="emit('goto', 'pending')">
        <div class="stat-icon"><v-icon icon="mdi-disc-alert" size="26" /></div>
        <div>
          <div class="stat-label">待整理</div>
          <div class="stat-value">{{ pending.length }}</div>
          <div class="stat-sub">其中失败 {{ failedCount }}</div>
        </div>
      </v-card>
      <v-card variant="tonal" class="stat-card" role="button" tabindex="0" @click="emit('goto', 'detail')" @keyup.enter="emit('goto', 'detail')">
        <div class="stat-icon"><v-icon icon="mdi-movie-open-check-outline" size="26" /></div>
        <div>
          <div class="stat-label">整理明细</div>
          <div class="stat-value">{{ doneItems.length }}</div>
          <div class="stat-sub">已封装影片</div>
        </div>
      </v-card>
      <v-card variant="tonal" class="stat-card stat-card--plain">
        <div class="stat-icon"><v-icon icon="mdi-harddisk" size="26" /></div>
        <div>
          <div class="stat-label">原盘体积合计</div>
          <div class="stat-value">{{ totalSize }}</div>
          <div class="stat-sub">全部记录</div>
        </div>
      </v-card>
    </div>

  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.15rem; font-weight: 600; }
.pane-head p { margin: 3px 0 0; font-size: 0.78rem; opacity: 0.7; }
.pane-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.stat-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.stat-card { display: flex; align-items: center; gap: 12px; padding: 14px; cursor: pointer; }
.stat-icon { display: grid; place-items: center; inline-size: 42px; block-size: 42px; border-radius: 12px; background: rgba(var(--v-theme-primary), 0.14); color: rgb(var(--v-theme-primary)); }
.stat-label { font-size: 12px; opacity: 0.7; }
.stat-value { font-size: 1.25rem; font-weight: 600; line-height: 1.2; }
.stat-sub { font-size: 11px; opacity: 0.6; }
@media (max-width: 699px) {
  .stat-grid { grid-template-columns: 1fr; }
}
.stat-card--plain { cursor: default; }
</style>
