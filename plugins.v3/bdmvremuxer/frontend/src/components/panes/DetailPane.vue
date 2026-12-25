<script setup>
/**
 * 整理明细：海报墙展示已完成/已跳过的原盘；点海报进入详情，查看封装结果，
 * 并可重检成品信息、试算/执行订阅优先级、重检原盘动态范围、从执行历史恢复记录。
 */
import { computed, ref, watch } from 'vue'
import {
  lockApply, lockBatch, lockCheck, recheckOutput, recheckVideo, restoreDone,
} from '../../api.js'

const props = defineProps({
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  refreshTick: { type: Number, default: 0 },
})

const emit = defineEmits(['refresh', 'notify', 'notify-error'])

const keyword = ref('')
const sortKey = ref('time')
const sortDesc = ref({ time: true, source: true, size: true })
const detail = ref(null)
const detailId = ref('')
const busy = ref('')
const lockResult = ref(null)
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null)

const SORT_OPTIONS = [
  { title: '整理时间', value: 'time' },
  { title: '原盘体积', value: 'source' },
  { title: '封装体积', value: 'size' },
  { title: '影片名', value: 'title' },
]

const doneItems = computed(() => (props.items || []).filter(row => row.status === 'done' || row.status === 'skipped'))

const rows = computed(() => {
  const key = String(keyword.value || '').trim().toLowerCase()
  const list = doneItems.value.filter(row => {
    if (!key) return true
    const text = `${row.display_title || ''} ${row.title || ''} ${row.movie_dir || ''} ${row.output_name || ''} ${row.pack_detail || ''}`.toLowerCase()
    return text.includes(key)
  })
  const field = sortKey.value
  const desc = Boolean(sortDesc.value[field])
  return list.sort((a, b) => {
    let diff
    if (field === 'size') diff = outputSizeValue(a) - outputSizeValue(b)
    else if (field === 'source') diff = sourceSizeValue(a) - sourceSizeValue(b)
    else if (field === 'title') diff = String(a.display_title || '').localeCompare(String(b.display_title || ''), 'zh')
    else diff = detailTime(a).localeCompare(detailTime(b))
    return desc ? -diff : diff
  })
})

const detailRow = computed(() => {
  if (!detailId.value) return null
  return doneItems.value.find(row => row.id === detailId.value) || detail.value || null
})

// 同片的多条整理记录：以片名/目录为键，组内按整理时间倒序（最新在前）
const detailGroup = computed(() => {
  if (!detailRow.value) return []
  const key = groupKey(detailRow.value)
  return doneItems.value
    .filter(row => groupKey(row) === key)
    .sort((a, b) => detailTime(b).localeCompare(detailTime(a)))
})

/**
 * 计算同片分组键：优先电影目录，其次片名。
 * @param {object} row 任务行
 * @returns {string} 分组键
 */
function groupKey(row) {
  return String((row && (row.movie_dir || row.display_title || row.title)) || '')
}

/**
 * 切换到同片的另一条整理记录。
 * @param {object} row 目标记录
 */
function switchRecord(row) {
  if (!row || !row.id) return
  detailId.value = row.id
  detail.value = row
  lockResult.value = null
}

function openDetail(row) {
  // 点开的是同片较早的一条记录时，默认展示同一部片里最新的一条（记录切换条里可切回）
  const key = groupKey(row)
  const group = doneItems.value
    .filter(r => groupKey(r) === key)
    .sort((a, b) => detailTime(b).localeCompare(detailTime(a)))
  const latest = group.length ? group[0] : row
  detail.value = latest
  detailId.value = latest ? latest.id : ''
  lockResult.value = null
}

function closeDetail() {
  detailId.value = ''
  detail.value = null
  lockResult.value = null
}

function toggleSort(key) {
  if (sortKey.value === key) {
    sortDesc.value[key] = !sortDesc.value[key]
    return
  }
  sortKey.value = key
}

function outputSizeValue(row) {
  const size = Number((row && row.output_size) || 0)
  return Number.isFinite(size) && size > 0 ? size : 0
}

function sourceSizeValue(row) {
  const size = Number((row && row.size) || 0)
  return Number.isFinite(size) && size > 0 ? size : 0
}

function detailTime(row) {
  return String((row && (row.finished_at || row.checked_at)) || '')
}

function outputSizeText(row) {
  const size = outputSizeValue(row)
  if (!size) return '-'
  const gb = size / 1024 ** 3
  if (gb >= 1) return `${gb.toFixed(1)}GB`
  return `${Math.max(1, Math.round(size / 1024 ** 2))}MB`
}

function statusColor(status) {
  if (status === 'done') return 'success'
  if (status === 'skipped') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

/**
 * 把动态范围拆成单独的标签（如 "DV + HDR10" → ["DV", "HDR10"]）。
 * @param {string} range 动态范围文本
 * @returns {string[]} 各标签文本
 */
function rangeList(range) {
  return String(range || '')
    .split('+')
    .map(part => part.trim())
    .filter(Boolean)
}

function rangeColor(range) {
  const value = String(range || '').toUpperCase()
  if (value.includes('DV')) return 'deep-purple'
  if (value.includes('HDR') || value.includes('HLG')) return 'amber'
  return 'grey'
}

function discType(row) {
  if (row && row.disc_format === 'dvd') return 'DVD'
  if (row && (row.from_image || row.image_path)) return 'ISO'
  return 'BDMV'
}

function discTypeColor(row) {
  const kind = discType(row)
  if (kind === 'ISO') return 'info'
  if (kind === 'DVD') return 'warning'
  return 'secondary'
}

function sourceText(row) {
  const kind = row.source === 'download' ? '下载' : '媒体库'
  const text = row.source_name ? `${kind}：${row.source_name}` : kind
  return row.from_image ? `${text} · 镜像` : text
}

/**
 * 重检全部已完成任务的成品信息（体积、动态范围、最佳音轨）。
 */
async function doRecheckOutput() {
  busy.value = 'recheck-output'
  try {
    const data = await recheckOutput()
    if (data && data.success === false) {
      emit('notify-error', '重检成品失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', `成品信息重检完成：${(data && data.checked) || 0} 部`)
    emit('refresh')
  } catch (err) {
    emit('notify-error', '重检成品失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
  }
}

/**
 * 重检待整理原盘的动态范围与最佳音轨。
 */
async function doRecheckVideo() {
  busy.value = 'recheck-video'
  try {
    const data = await recheckVideo()
    if (data && data.success === false) {
      emit('notify-error', '重检原盘失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', `原盘动态范围重检完成：${(data && data.checked) || 0} 部`)
    emit('refresh')
  } catch (err) {
    emit('notify-error', '重检原盘失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
  }
}

/**
 * 从执行历史恢复已完成任务记录。
 */
async function doRestoreDone() {
  busy.value = 'restore'
  try {
    const data = await restoreDone()
    if (data && data.success === false) {
      emit('notify-error', '恢复记录失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', (data && data.message) || '已从执行历史恢复记录')
    emit('refresh')
  } catch (err) {
    emit('notify-error', '恢复记录失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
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
 * 批量处理订阅优先级：默认只试算，confirm 后写库。
 * @param {boolean} applyWrite 是否写库
 */
async function doLockBatch(applyWrite) {
  if (applyWrite && !(await askConfirm('确认对已完成的全部影片写入订阅优先级？该操作会修改订阅优先级。', { title: '写入订阅优先级', confirmText: '确认写入', destructive: true }))) return
  busy.value = applyWrite ? 'lock-batch-write' : 'lock-batch'
  try {
    const data = await lockBatch({ apply: applyWrite })
    if (data && data.success === false) {
      emit('notify-error', '批量处理失败：' + ((data && data.message) || '未知原因'))
      return
    }
    const count = (data && data.details && data.details.length) || 0
    emit('notify', `${applyWrite ? '已写入' : '已试算'} ${count} 部影片的订阅优先级`)
    emit('refresh')
  } catch (err) {
    emit('notify-error', '批量处理失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
  }
}

/**
 * 单部影片试算订阅优先级（只读）。
 * @param {object} row 任务
 */
async function doLockCheck(row) {
  if (!row) return
  busy.value = 'lock-check'
  lockResult.value = null
  try {
    const data = await lockCheck({ id: row.id })
    if (data && data.success === false) {
      emit('notify-error', '试算失败：' + ((data && data.message) || '未知原因'))
      return
    }
    lockResult.value = data
  } catch (err) {
    emit('notify-error', '试算失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
  }
}

/**
 * 单部影片执行订阅优先级锁定（写库，需确认）。
 * @param {object} row 任务
 */
async function doLockApply(row) {
  if (!row) return
  const label = row.display_title || row.title || ''
  if (!(await askConfirm(`确认对《${label}》写入订阅优先级？该操作会修改该影片订阅的优先级。`, { title: '写入订阅优先级', confirmText: '确认写入', destructive: true }))) return
  busy.value = 'lock-apply'
  try {
    const data = await lockApply({ id: row.id })
    if (data && data.success === false) {
      emit('notify-error', '写入失败：' + ((data && data.message) || '未知原因'))
      return
    }
    lockResult.value = data
    emit('notify', (data && data.message) || '订阅优先级处理完成')
    emit('refresh')
  } catch (err) {
    emit('notify-error', '写入失败：' + (err && err.message ? err.message : err))
  } finally {
    busy.value = ''
  }
}

watch(() => props.refreshTick, () => {
  if (detailId.value) {
    const fresh = doneItems.value.find(row => row.id === detailId.value)
    if (fresh) detail.value = fresh
  }
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>整理明细（{{ doneItems.length }}）</h2>
        <p>点海报查看封装结果与刮削/清理情况，可尝试订阅优先级、重检成品信息</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="emit('refresh')">刷新</v-btn>
        <v-btn variant="tonal" size="small" prepend-icon="mdi-text-box-search-outline" :loading="busy === 'recheck-output'" @click="doRecheckOutput">重检成品</v-btn>
        <v-btn variant="tonal" size="small" prepend-icon="mdi-backup-restore" :loading="busy === 'restore'" @click="doRestoreDone">从历史恢复</v-btn>
      </div>
    </div>

    <div class="filter-bar">
      <v-text-field v-model="keyword" density="compact" variant="outlined" hide-details placeholder="搜索片名 / 目录 / 封装明细" clearable class="filter-search" />
      <div class="sort-chips">
        <v-chip
          v-for="option in SORT_OPTIONS"
          :key="option.value"
          size="small"
          :variant="sortKey === option.value ? 'flat' : 'tonal'"
          :color="sortKey === option.value ? 'primary' : undefined"
          @click="toggleSort(option.value)"
        >
          {{ option.title }}
          <v-icon v-if="sortKey === option.value" end size="14">{{ sortDesc[option.value] ? 'mdi-arrow-down' : 'mdi-arrow-up' }}</v-icon>
        </v-chip>
      </div>
    </div>

    <v-alert v-if="loading && !doneItems.length" type="info" variant="tonal" density="compact">加载中…</v-alert>
    <v-alert v-else-if="!doneItems.length" type="info" variant="tonal" density="compact">
      暂无已完成整理的影片。完成整理后会在此显示封装结果。
    </v-alert>
    <v-alert v-else-if="!rows.length" type="info" variant="tonal" density="compact">没有符合条件的影片。</v-alert>
    <div v-else class="poster-grid">
      <article v-for="row in rows" :key="row.id" class="poster-card">
        <div class="poster-frame" role="button" tabindex="0" @click="openDetail(row)" @keyup.enter="openDetail(row)">
          <img v-if="row.poster_url" :src="row.poster_url" :alt="row.display_title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-movie-open" size="34" />
            <span>{{ row.display_title }}</span>
          </div>
          <div class="poster-tags">
            <span class="poster-badge" :class="`badge-${row.status}`">{{ row.status === 'skipped' ? '已跳过' : '已完成' }}</span>
            <span v-for="part in rangeList(row.output_range)" :key="part" class="poster-range" :class="`range-${part}`">{{ part }}</span>
          </div>
        </div>
        <div class="poster-meta">
          <div class="poster-title" :title="row.display_title">{{ row.display_title }}</div>
          <div class="poster-sub">{{ outputSizeText(row) }}<span v-if="row.output_range_text"> · {{ row.output_range_text }}</span></div>
        </div>
      </article>
    </div>

    <!-- 详情弹窗 -->
    <v-dialog :model-value="!!detailRow" max-width="820" scrollable @update:model-value="(v) => !v && closeDetail()">
      <v-card v-if="detailRow">
        <v-card-title class="d-flex align-center">
          <v-icon icon="mdi-movie-open-check" class="me-2" :color="detailRow.status === 'skipped' ? 'warning' : 'success'" />
          <span class="text-subtitle-1">{{ detailRow.display_title }}</span>
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" size="small" @click="closeDetail" />
        </v-card-title>
        <v-divider />
        <v-card-text>
          <div v-if="detailGroup.length > 1" class="record-switch">
            <span class="record-switch-label">本片共 {{ detailGroup.length }} 条整理记录（新在前）</span>
            <div class="record-list">
              <button
                v-for="rec in detailGroup"
                :key="rec.id"
                type="button"
                class="record-item"
                :class="{ 'record-item--active': rec.id === detailRow.id }"
                @click="switchRecord(rec)"
              >
                <span>{{ detailTime(rec) || '-' }}</span>
                <span class="record-item-size">{{ outputSizeText(rec) }}</span>
                <span v-if="rec.output_range" class="record-item-range">{{ rec.output_range }}</span>
              </button>
            </div>
          </div>
          <div class="detail-top">
            <div class="detail-poster">
              <img v-if="detailRow.poster_url" :src="detailRow.poster_url" :alt="detailRow.display_title" />
              <div v-else class="poster-placeholder"><v-icon icon="mdi-movie-open" size="34" /><span>{{ detailRow.display_title }}</span></div>
            </div>
            <div class="detail-head-info">
              <div class="detail-chips">
                <v-chip size="small" :color="statusColor(detailRow.status)" variant="flat">{{ detailRow.status_text }}</v-chip>
                <v-chip size="small" :color="discTypeColor(detailRow)" variant="flat">{{ discType(detailRow) }}</v-chip>
                <v-chip v-if="detailRow.output_range" size="small" :color="rangeColor(detailRow.output_range)" variant="tonal">{{ detailRow.output_range }}</v-chip>
                <v-chip v-if="detailRow.output_audio" size="small" variant="tonal">{{ detailRow.output_audio }}</v-chip>
              </div>
              <div class="text-caption text-medium-emphasis mt-2">成品：{{ detailRow.output_name || '-' }}</div>
              <div class="text-caption text-medium-emphasis">{{ outputSizeText(detailRow) }} · {{ detailRow.duration_text || '-' }} · 原盘 {{ detailRow.size_text || '-' }}</div>
            </div>
          </div>

          <div class="detail-grid">
            <div class="detail-row"><span>成品文件</span>{{ detailRow.output_name || '-' }}</div>
            <div class="detail-row"><span>成品体积</span>{{ outputSizeText(detailRow) }}</div>
            <div class="detail-row"><span>原盘体积</span>{{ detailRow.size_text || '-' }}</div>
            <div class="detail-row detail-row--stack">
              <span>封装后动态范围</span>
              <div>{{ detailRow.output_range || '-' }}<div v-if="detailRow.output_range_text" class="detail-sub">{{ detailRow.output_range_text }}</div></div>
            </div>
            <div class="detail-row"><span>封装后最佳音轨</span>{{ detailRow.output_audio || '-' }}</div>
            <div class="detail-row"><span>主播放列表</span>{{ detailRow.playlist_name || '-' }}</div>
            <div class="detail-row"><span>片长</span>{{ detailRow.duration_text || '-' }}</div>
            <div class="detail-row"><span>来源</span>{{ sourceText(detailRow) }}</div>
            <div class="detail-row"><span>整理时间</span>{{ detailRow.finished_at || '-' }}</div>
            <div class="detail-row"><span>检查时间</span>{{ detailRow.checked_at || '-' }}</div>
            <div class="detail-row"><span>整理结果</span>{{ detailRow.message || '-' }}</div>
            <div v-if="detailRow.scrape_text" class="detail-row"><span>刮削</span>{{ detailRow.scrape_text }}</div>
            <div v-if="detailRow.cleaned_text" class="detail-row"><span>清理</span>{{ detailRow.cleaned_text }}</div>
            <div v-if="detailRow.lock_text" class="detail-row"><span>订阅优先级</span>{{ detailRow.lock_text }}</div>
            <div v-if="detailRow.pack_detail" class="detail-row"><span>封装明细</span>{{ detailRow.pack_detail }}</div>
            <div class="detail-row"><span>电影目录</span>{{ detailRow.movie_dir || '-' }}</div>
            <div class="detail-row"><span>输出目录</span>{{ detailRow.output_dir || '-' }}</div>
            <div v-if="detailRow.image_path" class="detail-row"><span>镜像文件</span>{{ detailRow.image_path }}</div>
            <div v-if="detailRow.mount_text" class="detail-row"><span>挂载状态</span>{{ detailRow.mount_text }}</div>
          </div>

          <v-alert v-if="lockResult" type="info" variant="tonal" density="compact" class="mt-3">
            <div>订阅：{{ lockResult.subscribe_name || '-' }}</div>
            <div>原始优先级 → 目标：{{ lockResult.old_priority ?? '-' }} → {{ lockResult.new_priority ?? '-' }}</div>
            <div v-if="lockResult.target_rule">目标规则：{{ lockResult.target_rule }}</div>
            <div v-if="lockResult.message">{{ lockResult.message }}</div>
          </v-alert>
        </v-card-text>
        <v-divider />
        <v-card-actions class="flex-wrap" style="gap: 8px">
          <v-btn variant="tonal" prepend-icon="mdi-calculator" :loading="busy === 'lock-check'" @click="doLockCheck(detailRow)">试算订阅优先级</v-btn>
          <v-btn variant="tonal" color="warning" prepend-icon="mdi-lock-plus" :loading="busy === 'lock-apply'" @click="doLockApply(detailRow)">执行订阅优先级</v-btn>
          <v-spacer />
          <v-btn variant="text" @click="closeDetail">关闭</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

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
  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.15rem; font-weight: 600; }
.pane-head p { margin: 3px 0 0; font-size: 0.78rem; opacity: 0.7; }
.pane-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.filter-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.filter-search { flex: 1 1 220px; min-inline-size: 160px; }
.sort-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.sort-chips .v-chip { cursor: pointer; user-select: none; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame { position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer; }
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75; }
.poster-tags { position: absolute; inset-block-start: 8px; inset-inline-start: 8px; inset-inline-end: 8px; display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
.poster-badge { display: inline-block; padding: 1px 8px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgb(var(--v-theme-success)); color: rgb(var(--v-theme-on-success)); }
.poster-badge.badge-skipped { background: rgb(var(--v-theme-warning)); color: rgb(var(--v-theme-on-warning)); }
.poster-range { display: inline-block; max-inline-size: 100%; padding: 0 6px; border-radius: 8px; font-size: 10px; line-height: 18px; background: rgba(0, 0, 0, 0.55); color: #fff; word-break: break-word; }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-title { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.68; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.record-switch { display: flex; flex-direction: column; gap: 4px; margin-block-end: 10px; }
.record-switch-label { font-size: 12px; opacity: 0.7; }
.record-list { display: flex; flex-wrap: wrap; gap: 6px; }
.record-item { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 9px; border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); background: transparent; color: rgb(var(--v-theme-on-surface)); font: inherit; font-size: 12px; cursor: pointer; }
.record-item:hover { background: rgba(var(--v-theme-on-surface), 0.06); }
.record-item--active { border-color: rgba(var(--v-theme-primary), 0.5); background: rgba(var(--v-theme-primary), 0.14); font-weight: 600; }
.record-item-size, .record-item-range { opacity: 0.7; }
.detail-top { display: flex; gap: 14px; margin-block-end: 12px; align-items: flex-start; }
.detail-poster { flex: 0 0 110px; aspect-ratio: 2 / 3; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); }
.detail-poster img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.detail-head-info { flex: 1 1 auto; min-inline-size: 0; }
.detail-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.detail-grid { display: flex; flex-direction: column; }
.detail-row { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px; padding: 5px 0; font-size: 0.86rem; word-break: break-all; border-block-end: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.detail-row > span { opacity: 0.65; }
.detail-row--stack { align-items: start; }
.detail-row .detail-sub { font-size: 0.78rem; opacity: 0.7; margin-top: 2px; line-height: 1.35; }
@media (max-width: 699px) {
  .poster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  .detail-poster { flex-basis: 84px; }
}
</style>
