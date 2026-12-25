<script setup>
/**
 * 下载队列：待处理目标与历史记录（来源用量在总览页展示）。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { getConfig, getQueue, queueAction, queueTask, startFill } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})

const loading = ref(true)
const error = ref('')
const message = ref('')
const queue = ref([])


const progress = ref({})
const config = ref({})

let timer = null

// ---- 队列筛选、勾选与任务详情 ----
const filterStatus = ref('all')
// 「队列 / 已完成」两栏切换
const activeTab = ref('queue')
const filterKind = ref('all')
const filterPriority = ref('all')
const filterKeyword = ref('')
// 「修改状态」下拉的当前选择
const filterStatusAction = ref('ignored')
const selectedPaths = ref([])
const taskDialog = ref(false)
const taskDetail = ref(null)
const taskLoading = ref(false)
const acting = ref(false)

const STATUS_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '等待下载', value: 'waiting' },
  { title: '下载中', value: 'running' },
  { title: '待重试', value: 'retry' },
  { title: '失败', value: 'failed' },
  { title: '忽略', value: 'ignored' },
]

// 「修改状态」是人工干预入口：只允许在「等待下载」和「忽略」之间切换，
// 已完成 / 待重试 / 下载中 都由插件自己维护，手动改成这些状态没有意义
const STATUS_ACTION_OPTIONS = [
  { title: '等待下载', value: 'waiting' },
  { title: '忽略', value: 'ignored' },
]
const KIND_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '电影', value: 'movie' },
  { title: '电视剧', value: 'tv' },
]
const PRIORITY_OPTIONS = [
  { title: '全部', value: 'all' },
  { title: '低（7-9）', value: 'low' },
  { title: '中（4-6）', value: 'mid' },
  { title: '高（0-3）', value: 'high' },
]

// 状态标签配色
const STATUS_COLOR = {
  waiting: 'default',
  running: 'info',
  done: 'success',
  // 待重试是「这次没成功、还会再来」，用琥珀色与真正的失败区分
  retry: 'deep-orange-lighten-1',
  failed: 'error',
  ignored: 'warning',
}

// 各状态的任务数，用于队列标题行
const counts = computed(() => {
  const result = { waiting: 0, running: 0, done: 0, retry: 0, failed: 0, ignored: 0 }
  for (const item of queue.value || []) {
    const key = item.status || 'waiting'
    if (key in result) result[key] += 1
  }
  return result
})

// 已完成的任务单独一栏，不再混在主队列里
const doneQueue = computed(() => (queue.value || []).filter(i => i.status === 'done'))
// 主队列：排除已完成
const pendingQueue = computed(() => (queue.value || []).filter(i => i.status !== 'done'))

// 按状态 / 类型 / 优先级 / 关键字过滤后的队列（主队列，不含已完成）
const visibleQueue = computed(() => {
  // v-text-field 的 clearable 在清空时会写回 null/undefined，这里统一兜底成字符串
  const keyword = String(filterKeyword.value ?? '').trim().toLowerCase()
  return pendingQueue.value.filter((item) => {
    if (filterStatus.value !== 'all' && item.status !== filterStatus.value) return false
    if (filterKind.value !== 'all') {
      const isTv = Number(item.season || 0) > 0
      if ((filterKind.value === 'tv') !== isTv) return false
    }
    const priority = Number(item.priority ?? 5)
    if (filterPriority.value === 'high' && priority > 3) return false
    if (filterPriority.value === 'mid' && (priority < 4 || priority > 6)) return false
    if (filterPriority.value === 'low' && priority < 7) return false
    if (keyword) {
      const text = `${item.title || ''} ${item.name || ''} ${item.category || ''}`.toLowerCase()
      if (!text.includes(keyword)) return false
    }
    return true
  })
})

// 已完成栏同样支持关键字搜索，便于在大量完成记录里定位
const visibleDone = computed(() => {
  const keyword = String(filterKeyword.value ?? '').trim().toLowerCase()
  if (!keyword) return doneQueue.value
  return doneQueue.value.filter((item) => {
    const text = `${item.title || ''} ${item.name || ''} ${item.category || ''}`.toLowerCase()
    return text.includes(keyword)
  })
})

const allVisibleSelected = computed(() => {
  const paths = visibleQueue.value.map(item => item.path)
  return paths.length > 0 && paths.every(path => selectedPaths.value.includes(path))
})

const someVisibleSelected = computed(() => {
  const paths = visibleQueue.value.map(item => item.path)
  return selectedPaths.value.length > 0 && !allVisibleSelected.value && paths.some(p => selectedPaths.value.includes(p))
})

function toggleRow(item) {
  const path = item && item.path
  if (!path) return
  const index = selectedPaths.value.indexOf(path)
  if (index >= 0) selectedPaths.value.splice(index, 1)
  else selectedPaths.value.push(path)
}

function toggleAll(value) {
  const paths = visibleQueue.value.map(item => item.path)
  if (value) {
    const merged = new Set([...selectedPaths.value, ...paths])
    selectedPaths.value = Array.from(merged)
  } else {
    selectedPaths.value = selectedPaths.value.filter(path => !paths.includes(path))
  }
}

// 批量操作：状态或优先级
async function doAction(action, status) {
  if (!selectedPaths.value.length) {
    message.value = '请先勾选任务'
    return
  }
  acting.value = true
  try {
    const payload = { action, paths: [...selectedPaths.value] }
    if (status) payload.status = status
    const data = await queueAction(payload)
    message.value = (data && data.message) || '已提交'
    await load()
  } catch (err) {
    message.value = '操作失败：' + (err && err.message ? err.message : err)
  } finally {
    acting.value = false
  }
}

// 打开任务详情（含逐条日志）
async function openTask(item) {
  if (!item || !item.path) return
  taskDialog.value = true
  taskLoading.value = true
  taskDetail.value = null
  try {
    const data = await queueTask(item.path)
    taskDetail.value = (data && data.task) || null
  } catch (err) {
    message.value = '读取任务详情失败：' + (err && err.message ? err.message : err)
    taskDialog.value = false
  } finally {
    taskLoading.value = false
  }
}

function fmtTime(value) {
  return value ? String(value).replace('T', ' ') : '—'
}

const running = computed(() => Boolean(progress.value.running))
// 是否开启「扫描时边扫边补」：开启后补齐全由插件自动完成，手动补齐按钮置灰
const autoFillAfterScan = computed(() => Boolean((config.value && (config.value.model || config.value) || {}).auto_fill_after_scan))
const percent = computed(() => {
  const p = progress.value || {}
  if (!p.total) return running.value ? 5 : 0
  return Math.min(100, Math.round(((p.done || 0) / p.total) * 100))
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [queueData, configData] = await Promise.all([getQueue(), getConfig()])
    queue.value = (queueData && queueData.queue) || []


    progress.value = (queueData && queueData.progress) || {}
    config.value = configData || {}
  } catch (err) {
    error.value = '读取队列失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
    if (running.value && !timer) {
      timer = window.setInterval(async () => {
        await load()
        if (!running.value && timer) {
          window.clearInterval(timer)
          timer = null
        }
      }, 4000)
    }
  }
}

async function fillNow() {
  try {
    const data = await startFill({ limit: 0 })
    message.value = (data && data.message) || '已提交'
    await load()
  } catch (err) {
    message.value = '提交失败：' + (err && err.message ? err.message : err)
  }
}

onMounted(load)
onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>下载队列</h2>
        <p>
          间隔 {{ config.interval_seconds || 10 }}s · 单条重试间隔 {{ config.one_sub_download_interval_hours || 12 }}h ·
          重试上限 {{ config.max_retry_times || 3 }} 次
        </p>
        <!-- 只保留预演状态提示：真写模式不必再说明，避免与已移除的按钮产生误导 -->
        <p v-if="config.dry_run" class="mode-hint">
          <v-chip size="x-small" color="warning" variant="tonal" label>预演</v-chip>
          <span>只搜索不落盘，历史里记录首选来源</span>
        </p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" @click="load">刷新</v-btn>
        <v-btn color="success" variant="tonal" prepend-icon="mdi-play"
               :disabled="running || autoFillAfterScan"
               :title="autoFillAfterScan ? '已开启「扫描时边扫边补」，补齐全由插件自动完成' : ''"
               @click="fillNow">执行补齐</v-btn>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>
    <v-alert v-if="message" type="info" variant="tonal" density="compact">{{ message }}</v-alert>

    <v-card v-if="running" variant="flat" class="block">
      <v-card-text>
        <v-progress-linear :model-value="percent" height="10" rounded color="primary" />
        <div class="progress-text">{{ progress.current || '' }}（{{ progress.done || 0 }} / {{ progress.total || 0 }}）</div>
      </v-card-text>
    </v-card>

    <!-- 队列 / 已完成：两栏用标签页切换，避免在手机上上下堆叠 -->
    <v-tabs v-model="activeTab" density="compact" show-arrows>
      <v-tab value="queue">队列（{{ pendingQueue.length }}）</v-tab>
      <v-tab value="done">已完成（{{ doneQueue.length }}）</v-tab>
    </v-tabs>
    <v-divider />

    <v-window v-model="activeTab" :touch="false" class="mt-2">
      <v-window-item value="queue">
        <v-alert type="info" variant="tonal" density="compact" class="mb-2">
          共 {{ pendingQueue.length }} 项 · 等待 {{ counts.waiting }} · 下载中 {{ counts.running }} · 待重试 {{ counts.retry }} · 失败 {{ counts.failed }} · 忽略 {{ counts.ignored }}
        </v-alert>

        <!-- 批量操作区 -->
        <!-- 批量操作区：两行两列，与下方筛选区同宽同高 -->
        <div class="queue-actions">
          <v-btn variant="tonal" density="comfortable" prepend-icon="mdi-arrow-up-bold"
                 :loading="acting" class="action-btn" @click="doAction('up')">升级</v-btn>
          <v-btn variant="tonal" density="comfortable" prepend-icon="mdi-arrow-down-bold"
                 :loading="acting" class="action-btn" @click="doAction('down')">降级</v-btn>
          <v-select v-model="filterStatusAction" :items="STATUS_ACTION_OPTIONS"
                   item-title="title" item-value="value" density="comfortable" variant="outlined" hide-details
                   placeholder="选择状态" class="action-select" />
          <v-btn variant="tonal" density="comfortable" :loading="acting" class="action-btn"
                 @click="doAction('status', filterStatusAction)">修改状态</v-btn>
        </div>

        <!-- 筛选区：固定四列，状态 / 类型 / 优先级 / 搜索 各占一格 -->
        <div class="queue-filters">
          <v-select v-model="filterStatus" :items="STATUS_OPTIONS" item-title="title" item-value="value"
                   density="comfortable" variant="outlined" hide-details placeholder="状态" />
          <v-select v-model="filterKind" :items="KIND_OPTIONS" item-title="title" item-value="value"
                   density="comfortable" variant="outlined" hide-details placeholder="类型" />
          <v-select v-model="filterPriority" :items="PRIORITY_OPTIONS" item-title="title" item-value="value"
                   density="comfortable" variant="outlined" hide-details placeholder="优先级" />
          <v-text-field v-model="filterKeyword" density="comfortable" variant="outlined" hide-details
                       placeholder="输入关键字搜索" clearable />
        </div>

        <v-alert v-if="loading" type="info" variant="tonal" density="compact">加载中…</v-alert>
        <v-alert v-else-if="!visibleQueue.length" type="info" variant="tonal" density="compact">没有符合条件的条目。</v-alert>
        <div v-else class="queue-table-wrap">
          <v-table density="compact" class="queue-table">
            <thead>
              <tr>
                <th class="col-check">
                  <v-checkbox-btn :model-value="allVisibleSelected" :indeterminate="someVisibleSelected"
                                hide-details density="compact" @update:model-value="toggleAll" />
                </th>
                <th class="col-shrink">状态</th>
                <th class="col-shrink">类型</th>
                <th class="col-name">名称</th>
                <th class="col-shrink">优先级</th>
                <th class="col-shrink">创建时间</th>
                <th class="col-shrink">更新时间</th>
                <th class="col-error">错误信息</th>
                <th class="col-shrink">下载次数</th>
                <th class="col-shrink">重试次数</th>
                <th class="col-shrink">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in visibleQueue" :key="item.path">
                <td class="col-check">
                  <v-checkbox-btn :model-value="selectedPaths.includes(item.path)" hide-details density="compact"
                                @update:model-value="toggleRow(item)" />
                </td>
                <td class="col-shrink">
                  <v-chip size="x-small" :color="STATUS_COLOR[item.status] || 'default'" variant="flat">
                    {{ item.status_text }}
                  </v-chip>
                </td>
                <td class="col-shrink text-caption">{{ Number(item.season || 0) > 0 ? '电视剧' : '电影' }}</td>
                <td class="col-name">
                  <div>{{ item.title }}</div>
                  <div class="text-caption text-medium-emphasis">{{ item.name }}</div>
                </td>
                <td class="col-shrink text-caption">{{ item.priority }}</td>
                <td class="col-shrink text-caption">{{ fmtTime(item.created_at) }}</td>
                <td class="col-shrink text-caption">{{ fmtTime(item.updated_at) }}</td>
                <td class="col-error text-caption text-error">{{ item.error || '—' }}</td>
                <td class="col-shrink text-caption">{{ item.downloads || 0 }}</td>
                <td class="col-shrink text-caption">{{ item.retries || 0 }}</td>
                <td class="col-shrink">
                  <v-btn size="x-small" variant="text" @click="openTask(item)">详情</v-btn>
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>
      </v-window-item>

      <v-window-item value="done">
        <v-alert type="info" variant="tonal" density="compact" class="mb-2">
          共 {{ doneQueue.length }} 项 · 全部补齐成功，可在此查看结果与详情
        </v-alert>
        <v-text-field v-model="filterKeyword" density="compact" variant="outlined" hide-details
                    placeholder="输入关键字搜索" class="mb-2" clearable />
        <v-alert v-if="loading" type="info" variant="tonal" density="compact">加载中…</v-alert>
        <v-alert v-else-if="!visibleDone.length" type="info" variant="tonal" density="compact">暂无已完成的任务。</v-alert>
        <div v-else class="queue-table-wrap">
          <v-table density="compact" class="queue-table">
            <thead>
              <tr>
                <th class="col-shrink">类型</th>
                <th class="col-name">名称</th>
                <th class="col-shrink">优先级</th>
                <th class="col-shrink">创建时间</th>
                <th class="col-shrink">完成时间</th>
                <th class="col-shrink">来源</th>
                <th class="col-shrink">下载次数</th>
                <th class="col-shrink">AI</th>
                <th class="col-shrink">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in visibleDone" :key="'d-' + item.path">
                <td class="col-shrink text-caption">{{ Number(item.season || 0) > 0 ? '电视剧' : '电影' }}</td>
                <td class="col-name">
                  <div>{{ item.title }}</div>
                  <div class="text-caption text-medium-emphasis">{{ item.name }}</div>
                </td>
                <td class="col-shrink text-caption">{{ item.priority }}</td>
                <td class="col-shrink text-caption">{{ fmtTime(item.created_at) }}</td>
                <td class="col-shrink text-caption">{{ fmtTime(item.updated_at) }}</td>
                <td class="col-shrink text-caption">{{ item.provider || '—' }}</td>
                <td class="col-shrink text-caption">{{ item.downloads || 0 }}</td>
                <td class="col-shrink text-caption">
                  <!-- AI 译文单独标注，避免和人工中文字幕混为一谈 -->
                  <v-chip v-if="item.ai" size="x-small" variant="tonal" color="success"
                          prepend-icon="mdi-robot-outline">AI</v-chip>
                  <span v-else>—</span>
                </td>
                <td class="col-shrink">
                  <v-btn size="x-small" variant="text" @click="openTask(item)">详情</v-btn>
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>
      </v-window-item>
    </v-window>



    <!-- 任务详情 -->
    <v-dialog v-model="taskDialog" max-width="720" scrollable>
      <v-card>
        <v-card-title class="detail-title">
          任务详情
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" @click="taskDialog = false" />
        </v-card-title>
        <v-card-text>
          <div v-if="taskLoading" class="empty">加载中…</div>
          <template v-else-if="taskDetail">
            <div class="detail-grid">
              <div class="detail-row"><span>状态</span><b>{{ taskDetail.status_text || '—' }}</b></div>
              <div class="detail-row"><span>类型</span><b>{{ Number(taskDetail.season || 0) > 0 ? '电视剧' : '电影' }}</b></div>
              <div class="detail-row"><span>名称</span><b>{{ taskDetail.name || '—' }}</b></div>
              <div class="detail-row"><span>路径</span><b class="detail-path">{{ taskDetail.path || '—' }}</b></div>
              <div class="detail-row"><span>分类</span><b>{{ taskDetail.category || '—' }}</b></div>
              <div class="detail-row"><span>优先级</span><b>{{ taskDetail.priority }}</b></div>
              <div class="detail-row"><span>任务创建时间</span><b>{{ fmtTime(taskDetail.created_at) }}</b></div>
              <div class="detail-row"><span>更新时间</span><b>{{ fmtTime(taskDetail.updated_at) }}</b></div>
              <div class="detail-row"><span>最近尝试</span><b>{{ fmtTime(taskDetail.last_attempt) }}</b></div>
              <div class="detail-row"><span>错误信息</span><b>{{ taskDetail.error || '—' }}</b></div>
              <div class="detail-row"><span>下载次数</span><b>{{ taskDetail.downloads || 0 }}</b></div>
              <div class="detail-row"><span>重试次数</span><b>{{ taskDetail.retries || 0 }}</b></div>
              <div class="detail-row"><span>最近结果</span><b>{{ taskDetail.last_result || '—' }}</b></div>
            </div>
            <div class="detail-logs">
              <div class="detail-logs__title">任务日志</div>
              <div v-if="!(taskDetail.logs || []).length" class="empty">暂无日志</div>
              <div v-for="(log, index) in taskDetail.logs" :key="index" class="log-line"
                   :class="{ error: log.level === 'ERROR' }">
                <span class="log-time">[{{ log.at }}]</span>
                <span class="log-level">[{{ log.level }}]</span>
                <span class="log-text">{{ log.message }}</span>
              </div>
            </div>
          </template>
        </v-card-text>
      </v-card>
    </v-dialog>

  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.05rem; font-weight: 600; }
.pane-head p { margin: 2px 0 0; font-size: 0.75rem; opacity: 0.7; }
.mode-hint { display: flex; align-items: center; gap: 6px; }
.pane-actions { display: flex; gap: 8px; }
.block { border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 10px; }
.block-title { font-size: 13px; font-weight: 600; padding: 10px 14px 0; }
.progress-text { font-size: 12px; opacity: 0.7; margin-block-start: 6px; }

/* 批量操作区：两行两列，与下方筛选区同一套网格节奏 */
.queue-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-block-end: 8px;
}
/* 按钮轮廓与下拉框一致：48px 高、8px 圆角；配色保持 tonal 不变 */
.queue-actions .action-btn {
  block-size: 48px;
  /* 轮廓形状与下拉框完全一致：同圆角、同高度 */
  border-radius: 8px !important;
  box-shadow: none;
}
.queue-actions .action-select { inline-size: 100%; min-inline-size: 0; }
/* 下拉框高度对齐按钮 */
.queue-actions :deep(.v-field) { block-size: 48px; border-radius: 8px; }
.queue-actions :deep(.v-field__input) { min-block-size: 48px; }

/* 筛选区：固定四列，控件与批量操作区同高 */
.queue-filters {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-block-end: 10px;
}
.queue-filters :deep(.v-field) { block-size: 48px; border-radius: 8px; }
.queue-filters :deep(.v-field__input) { min-block-size: 48px; }
.queue-filters :deep(.v-field__input),
.queue-filters :deep(.v-select__selection) {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-inline-size: 0;
}
.queue-filters :deep(.v-field) { min-inline-size: 0; }

.queue-table :deep(thead th) {
  position: sticky;
  top: 0;
  z-index: 2;
  background: rgb(var(--v-theme-surface));
  white-space: nowrap;
}
.queue-table :deep(td) { vertical-align: top; }
.queue-table :deep(.col-check) { inline-size: 44px; text-align: center; padding-inline: 4px; }
/* 表格紧凑化：所有列按内容自动收紧，不留大片空白 */
.queue-table :deep(thead th),
.queue-table :deep(tbody td) { padding: 6px 8px; }
.queue-table :deep(.col-shrink) {
  inline-size: 1%;
  white-space: nowrap;
}
/* 错误信息可能很长，限宽 + 省略号，避免把该列撑得过宽 */
.queue-table :deep(.col-error) {
  inline-size: 1%;
  max-inline-size: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
/* 名称列也给固定上限的宽度，不让它吃掉全部剩余空间；
   表格整体按内容收缩，横向滚动查看，不会出现大片空白 */
.queue-table :deep(.col-name) {
  inline-size: 1%;
  white-space: nowrap;
  max-inline-size: 380px;
}
.queue-table :deep(.col-name > div) {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-inline-size: 380px;
}
/* 表格宽度按内容决定：内容窄时不留空白，内容宽时才出现横向滚动 */
.queue-table { inline-size: auto; min-inline-size: 100%; }

.queue-table-wrap {
  /* 表格限高 + 内部滚动，避免几十上百条把页面拉得无限长。
     横向滚动看宽表，纵向滚动看长列表，两者都要开。 */
  max-block-size: calc(100dvh - 420px);
  min-block-size: 220px;
  overflow: auto;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 10px;
  /* 手机上横向拖动只滚动表格，不触发页面切换手势 */
  touch-action: pan-x pan-y;
  overscroll-behavior-x: contain;
  overscroll-behavior-y: contain;
  -webkit-overflow-scrolling: touch;
}
.cell-title { font-weight: 500; }
.cell-sub { font-size: 11px; opacity: 0.65; max-inline-size: 340px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.empty { text-align: center; padding: 26px; opacity: 0.6; }
.tag { font-size: 11px; padding: 1px 8px; border-radius: 10px; background: rgba(var(--v-theme-on-surface), 0.1); }
.tag.ok { background: rgba(var(--v-theme-success), 0.16); color: rgb(var(--v-theme-success)); }
.tag.warn { background: rgba(var(--v-theme-warning), 0.16); color: rgb(var(--v-theme-warning)); }
.tag.danger { background: rgba(var(--v-theme-error), 0.16); color: rgb(var(--v-theme-error)); }

/* 队列工具栏与新增列 */
/* 「队列 / 已完成」标签页切换 */
.queue-tab.active .link {
  color: rgb(var(--v-theme-primary));
  cursor: pointer;
  font-size: 12px;
}
.link:hover { text-decoration: underline; }

/* 状态标签配色 */
.tag.waiting { background: rgba(var(--v-theme-on-surface), 0.12); }
.tag.running { background: rgba(var(--v-theme-info), 0.18); color: rgb(var(--v-theme-info)); }
.tag.done { background: rgba(var(--v-theme-success), 0.16); color: rgb(var(--v-theme-success)); }
.tag.retry { background: rgba(255, 152, 0, 0.18); color: rgb(230, 120, 0); }
.tag.failed { background: rgba(var(--v-theme-error), 0.16); color: rgb(var(--v-theme-error)); }
.tag.ignored { background: rgba(var(--v-theme-warning), 0.16); color: rgb(var(--v-theme-warning)); }

/* 任务详情弹窗 */
.detail-title { display: flex; align-items: center; font-size: 15px; }
.detail-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 8px 20px;
  margin-block-end: 14px;
}
.detail-row { display: flex; gap: 10px; font-size: 13px; }
.detail-row > span { inline-size: 96px; flex: none; opacity: 0.65; }
.detail-row > b { font-weight: 500; overflow-wrap: anywhere; }
.detail-path { font-family: monospace; font-size: 12px; }
.detail-logs {
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
  padding: 10px 12px;
  background: rgba(var(--v-theme-on-surface), 0.03);
  max-block-size: 320px;
  overflow: auto;
  font-family: monospace;
  font-size: 12px;
}
.detail-logs__title { font-weight: 600; margin-block-end: 6px; font-family: inherit; }
.log-line { display: flex; gap: 6px; line-height: 1.6; }
.log-line.error { color: rgb(var(--v-theme-error)); }
.log-time { opacity: 0.6; }
.log-level { opacity: 0.75; }
.log-text { overflow-wrap: anywhere; }
@media (max-width: 699px) {
  .queue-table-wrap {
    max-block-size: calc(100dvh - 320px);
    min-block-size: 180px;
  }
  .queue-table :deep(thead th),
  .queue-table :deep(td) { white-space: nowrap; }
  /* 手机上筛选区折成两列，每格都有足够宽度，文字不会被压竖 */
  .queue-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  /* 手机上保持两行两列，不折行 */
  .queue-actions { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
