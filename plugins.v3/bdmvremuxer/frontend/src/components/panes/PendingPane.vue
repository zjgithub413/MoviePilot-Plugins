<script setup>
/**
 * 待整理：海报墙展示待整理（含失败）的原盘；点海报进入详情，可预览选择播放列表/音轨/字幕、
 * 单独或批量开始整理、恢复失败记录、重新检测原盘动态范围。
 */
import { computed, ref, watch } from 'vue'
import PreviewDialog from '../PreviewDialog.vue'
import { processItems, recheckVideo, resetFailed } from '../../api.js'

const props = defineProps({
  pending: { type: Array, default: () => [] },
  progress: { type: Object, default: () => ({}) },
  processMode: { type: String, default: 'manual' },
  loading: { type: Boolean, default: false },
  choices: { type: Object, default: () => ({}) },
  refreshTick: { type: Number, default: 0 },
})

const emit = defineEmits(['refresh', 'notify', 'notify-error', 'choice'])

const submitting = ref(false)
const resetting = ref(false)
const rechecking = ref(false)
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null)
const selectedIds = ref([])
const detail = ref(null)
const detailId = ref('')
const previewOpen = ref(false)
const previewItem = ref(null)
const keyword = ref('')
const onlyFailed = ref(false)
const sortKey = ref('time')

const SORT_OPTIONS = [
  { title: '最近检查在前', value: 'time' },
  { title: '原盘体积从大到小', value: 'size' },
  { title: '影片名', value: 'title' },
]

// 按检查时间由近到远，缺时间的排最后
const rows = computed(() => {
  const list = [...(props.pending || [])]
  const key = String(keyword.value || '').trim().toLowerCase()
  const filtered = list.filter(row => {
    if (onlyFailed.value && row.status !== 'failed') return false
    if (!key) return true
    const text = `${row.display_title || ''} ${row.title || ''} ${row.movie_dir || ''} ${row.source_name || ''}`.toLowerCase()
    return text.includes(key)
  })
  return filtered.sort((a, b) => {
    if (sortKey.value === 'size') return (Number(b.size) || 0) - (Number(a.size) || 0)
    if (sortKey.value === 'title') return String(a.display_title || '').localeCompare(String(b.display_title || ''), 'zh')
    return String(b.checked_at || '').localeCompare(String(a.checked_at || ''))
  })
})

const failedCount = computed(() => (props.pending || []).filter(row => row.status === 'failed').length)

const selectedCount = computed(() => selectedIds.value.filter(id => rows.value.some(r => r.id === id)).length)

// 在「全部整理」前提供「整理已选」；按钮排列与样式与批量操作栏一致

/**
 * 勾选/取消海报右下角的选择圆点。
 *
 * @param {object} row 任务
 */
function toggleSelect(row) {
  const id = row && row.id
  if (!id) return
  const idx = selectedIds.value.indexOf(id)
  if (idx >= 0) selectedIds.value.splice(idx, 1)
  else selectedIds.value.push(id)
}

/**
 * 判断任务是否已被勾选。
 *
 * @param {object} row 任务
 * @returns {boolean} 是否已选
 */
function isSelected(row) {
  return !!(row && row.id && selectedIds.value.includes(row.id))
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
 * 提交整理已勾选的待处理原盘。
 */
function startSelected() {
  const targets = rows.value.filter(row => isSelected(row)).map(row => row.id)
  if (!targets.length) {
    emit('notify-error', '请先勾选要整理的原盘')
    return
  }
  return startProcess(targets, props.choices || null, '')
}

// 点开的详情项目始终取最新列表里的版本，进度会实时变化
const detailRow = computed(() => {
  if (!detailId.value) return null
  return (props.pending || []).find(row => row.id === detailId.value) || detail.value || null
})

function openDetail(row) {
  detail.value = row
  detailId.value = row ? row.id : ''
}

function closeDetail() {
  detailId.value = ''
  detail.value = null
  previewOpen.value = false
}

/**
 * 状态颜色。
 * @param {string} status 状态
 */
function statusColor(status) {
  if (status === 'failed') return 'error'
  if (status === 'running') return 'info'
  if (status === 'canceled') return 'deep-orange'
  return 'warning'
}

/**
 * 载体类型。
 * @param {object} row 任务
 */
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

function sourceText(row) {
  const kind = row.source === 'download' ? '下载' : '媒体库'
  const text = row.source_name ? `${kind}：${row.source_name}` : kind
  return row.from_image ? `${text} · ISO 镜像` : text
}

/**
 * 判断任务是否为多盘合并（同一部电影多个盘）。
 * @param {object} row 任务
 */
function isMultiDisc(row) {
  return !!(row && row.discs_merged && Array.isArray(row.discs) && row.discs.length > 1)
}

/**
 * 盘的展示名（Disc N）。
 * @param {object} disc 盘信息
 * @param {number} index 序号
 */
function discTitle(disc, index) {
  if (disc && (disc.disc_label || disc.disc_number)) return disc.disc_label || `Disc ${disc.disc_number}`
  return `Disc ${index + 1}`
}

/**
 * 盘的正片段数（多篇时如「2 段」）。
 * @param {object} disc 盘信息
 */
function discPartCount(disc) {
  return (disc && Array.isArray(disc.parts)) ? disc.parts.length : 0
}

/**
 * 盘的总时长文本。
 * @param {object} disc 盘信息
 */
/**
 * 多盘 — 某张盘的手动选择摘要（播放列表 / 音轨数 / 字幕数），未选择时返回空串。
 * @param {object} disc 盘信息
 */
function discChoiceSummary(disc) {
  if (!disc) return ''
  const parts = []
  if (disc.chosen_playlist) parts.push('播放列表 ' + disc.chosen_playlist)
  if (disc.audio_chosen) parts.push('音轨 ' + ((disc.chosen_audio || []).length || 1) + ' 条')
  if (disc.subtitle_chosen) parts.push('字幕 ' + (disc.chosen_subtitles || []).length + ' 条')
  return parts.join(' / ')
}

function discDuration(disc) {
  const total = Number((disc && disc.duration) || 0)
  if (!total) return ''
  return total >= 3600 ? `${Math.floor(total / 3600)} 小时 ${Math.round((total % 3600) / 60)} 分钟` : `${Math.round(total / 60)} 分钟`
}

function failReason(row) {
  if (!row || row.status !== 'failed') return ''
  const text = String(row.message || '').replace(/^处理失败：/, '').trim()
  return text || '未知原因'
}

function sizeValue(row) {
  return Number((row && row.size) || 0)
}

/**
 * 提交整理任务。
 * @param {string[]} ids 任务标识列表
 * @param {object|null} choices 逐项选择
 * @param {string} label 确认标题
 */
async function startProcess(ids, choices, label) {
  const targets = (ids || []).filter(Boolean)
  if (!targets.length) {
    emit('notify-error', '没有可整理的待处理原盘')
    return
  }
  if (!(await askConfirm(`确认开始整理${label ? `《${label}》` : ` ${targets.length} 部电影`}？任务将逐部串行执行。`, { title: '开始整理', confirmText: '开始整理' }))) return
  submitting.value = true
  try {
    const picked = {}
    if (choices && Object.keys(choices).length) {
      targets.forEach(id => { if (choices[id]) picked[id] = choices[id] })
    } else {
      targets.forEach(id => { if (props.choices && props.choices[id]) picked[id] = props.choices[id] })
    }
    const data = await processItems(targets, Object.keys(picked).length ? picked : null)
    if (data && data.success === false) {
      emit('notify-error', '提交整理失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', (data && data.message) || '已提交整理任务')
    if (targets.length === 1 && detailId.value === targets[0]) closeDetail()
    const submitted = new Set(targets)
    selectedIds.value = selectedIds.value.filter(id => !submitted.has(id))
    emit('refresh')
  } catch (err) {
    emit('notify-error', '提交整理失败：' + (err && err.message ? err.message : err))
  } finally {
    submitting.value = false
  }
}

function startOne(row) {
  return startProcess([row.id], props.choices || null, row.display_title || row.title || '')
}

/**
 * 重置失败记录为未整理。
 * @param {object|null} row 任务；null 表示重置全部失败
 */
async function resetFailure(row) {
  const payload = row ? { ids: [row.id] } : { all: true }
  const label = row ? `《${row.display_title || row.title || ''}》` : '全部失败记录'
  if (!(await askConfirm(`确认把${label}恢复为未整理？`, { title: '恢复为未整理', confirmText: '恢复' }))) return
  resetting.value = true
  try {
    const data = await resetFailed(payload)
    if (data && data.success === false) {
      emit('notify-error', '恢复失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', (data && data.message) || '已恢复')
    emit('refresh')
  } catch (err) {
    emit('notify-error', '恢复失败：' + (err && err.message ? err.message : err))
  } finally {
    resetting.value = false
  }
}

/**
 * 重新检测待整理原盘的动态范围与最佳音轨。
 */
async function recheckRanges() {
  rechecking.value = true
  try {
    const data = await recheckVideo()
    if (data && data.success === false) {
      emit('notify-error', '重检失败：' + ((data && data.message) || '未知原因'))
      return
    }
    emit('notify', `动态范围重检完成：${(data && data.checked) || 0} 部`)
    emit('refresh')
  } catch (err) {
    emit('notify-error', '重检失败：' + (err && err.message ? err.message : err))
  } finally {
    rechecking.value = false
  }
}

/**
 * 打开原盘预览弹窗。
 * @param {object} row 任务
 */
function openPreview(row) {
  previewItem.value = row
  previewOpen.value = true
}

/**
 * 预览里应用选择：记录到 choices。
 * @param {object} choice {id, playlist, audio_tracks, subtitle_tracks}
 */
function applyChoice(choice) {
  if (!choice || !choice.id) return
  emit('choice', { [choice.id]: choice })
  if (choice.discs && Object.keys(choice.discs).length) {
    const selected = Object.values(choice.discs).filter(row => row && (row.playlist || row.audio_tracks || row.subtitle_tracks)).length
    emit('notify', `已记录多盘选择：${selected} 张盘（共 ${Object.keys(choice.discs).length} 张）`)
    return
  }
  const count = (choice.audio_tracks || []).length
  const subs = (choice.subtitle_tracks || []).length
  emit('notify', `已记录选择：${choice.playlist || '自动'} / 音轨 ${count || '全部'} / 字幕 ${subs}`)
}

/**
 * 预览里直接开始整理这一部。
 * @param {object} choice 选择
 */
function startFromPreview(choice) {
  if (!choice || !choice.id) return
  emit('choice', { [choice.id]: choice })
  const title = (previewItem.value && (previewItem.value.display_title || previewItem.value.title)) || ''
  startProcess([choice.id], { [choice.id]: choice }, title)
}

// 列表刷新时同步详情对象（保持打开）
watch(() => props.refreshTick, () => {
  if (detailId.value) {
    const fresh = (props.pending || []).find(row => row.id === detailId.value)
    if (fresh) detail.value = fresh
  }
})

// 待整理列表变化时移除已不存在的勾选项
watch(() => props.pending, (list) => {
  const valid = new Set((list || []).map(row => row && row.id).filter(Boolean))
  selectedIds.value = selectedIds.value.filter(id => valid.has(id))
}, { deep: true })
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>待整理</h2>
        <p>点海报进入详情，可预览选择播放列表/音轨/字幕，再单部或批量开始整理；失败记录可恢复为未整理</p>
      </div>
    </div>

    <div v-if="pending.length" class="bulk-bar">
      <span class="bulk-text">已选 {{ selectedCount }} / {{ rows.length }}</span>
      <v-spacer />
      <div class="bulk-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="emit('refresh')">刷新</v-btn>
        <v-btn color="primary" variant="flat" size="small" prepend-icon="mdi-playlist-check" :loading="submitting" :disabled="!selectedCount" @click="startSelected">整理已选</v-btn>
        <v-btn color="primary" variant="tonal" size="small" prepend-icon="mdi-playlist-play" :loading="submitting" :disabled="!rows.length" @click="startProcess(rows.map(r => r.id), choices, '')">全部整理</v-btn>
      </div>
    </div>

    <div class="filter-bar">
      <v-text-field v-model="keyword" density="compact" variant="outlined" hide-details placeholder="搜索片名 / 目录 / 来源" clearable class="filter-search" />
      <v-select v-model="sortKey" :items="SORT_OPTIONS" item-title="title" item-value="value" density="compact" variant="outlined" hide-details class="filter-sort" />
      <v-switch v-model="onlyFailed" label="只看失败" hide-details inset density="compact" color="primary" class="filter-switch" />
      <v-btn variant="text" size="small" prepend-icon="mdi-text-box-search-outline" :loading="rechecking" @click="recheckRanges">重检动态范围</v-btn>
      <v-btn v-if="failedCount" variant="text" size="small" color="warning" prepend-icon="mdi-backup-restore" :loading="resetting" @click="resetFailure(null)">全部失败恢复为未整理</v-btn>
    </div>

    <v-alert v-if="loading && !pending.length" type="info" variant="tonal" density="compact">加载中…</v-alert>
    <v-alert v-else-if="!pending.length" type="info" variant="tonal" density="compact">
      没有待整理的原盘。点击「立即扫描」重新检查；自动模式下扫描后会直接开始处理。
    </v-alert>
    <v-alert v-else-if="!rows.length" type="info" variant="tonal" density="compact">没有符合条件的原盘。</v-alert>
    <div v-else class="poster-grid">
      <article v-for="row in rows" :key="row.id" class="poster-card" :class="{ selected: isSelected(row) }">
        <div class="poster-frame" role="button" tabindex="0" @click="openDetail(row)" @keyup.enter="openDetail(row)">
          <img v-if="row.poster_url" :src="row.poster_url" :alt="row.display_title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-disc" size="34" />
            <span>{{ row.display_title }}</span>
          </div>
          <div class="poster-tags">
            <span class="poster-badge" :class="`badge-${row.status || 'pending'}`">{{ row.status_text || '未整理' }}</span>
            <span v-for="part in rangeList(row.video_range)" :key="part" class="poster-range">{{ part }}</span>
            <span v-if="row.from_image" class="poster-kind">ISO</span>
            <span v-if="isMultiDisc(row)" class="poster-multi">多盘 {{ (row.discs || []).length }} 张</span>
          </div>
          <div v-if="row.status === 'running'" class="poster-progress">
            <v-progress-linear :model-value="row.progress || 0" color="info" height="4" />
            <span>{{ row.progress || 0 }}%</span>
          </div>
          <span class="poster-check" :class="{ on: isSelected(row) }" @click.stop="toggleSelect(row)">
            <v-icon size="16">{{ isSelected(row) ? 'mdi-check' : '' }}</v-icon>
          </span>
        </div>
        <div class="poster-meta">
          <div class="poster-title" :title="row.display_title">{{ row.display_title }}</div>
          <div class="poster-sub">{{ row.size_text || '-' }}</div>
        </div>
      </article>
    </div>

    <!-- 详情弹窗 -->
    <v-dialog :model-value="!!detailRow" max-width="760" scrollable @update:model-value="(v) => !v && closeDetail()">
      <v-card v-if="detailRow">
        <v-card-title class="d-flex align-center">
          <v-icon :icon="detailRow.status === 'failed' ? 'mdi-alert-circle-outline' : 'mdi-disc'" class="me-2" :color="statusColor(detailRow.status)" />
          <span class="text-subtitle-1">{{ detailRow.display_title }}</span>
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" size="small" @click="closeDetail" />
        </v-card-title>
        <v-divider />
        <v-card-text>
          <div class="detail-top">
            <div class="detail-poster">
              <img v-if="detailRow.poster_url" :src="detailRow.poster_url" :alt="detailRow.display_title" />
              <div v-else class="poster-placeholder"><v-icon icon="mdi-disc" size="34" /><span>{{ detailRow.display_title }}</span></div>
            </div>
            <div class="detail-head-info">
              <div class="detail-chips">
                <v-chip size="small" :color="statusColor(detailRow.status)" variant="flat">{{ detailRow.status_text || '未整理' }}</v-chip>
                <v-chip size="small" :color="discTypeColor(detailRow)" variant="flat">{{ discType(detailRow) }}</v-chip>
                <v-chip v-if="isMultiDisc(detailRow)" size="small" color="primary" variant="tonal">多盘 {{ (detailRow.discs || []).length }} 张</v-chip>
                <v-chip v-if="detailRow.video_range" size="small" :color="rangeColor(detailRow.video_range)" variant="tonal">{{ detailRow.video_range }}</v-chip>
                <v-chip v-if="detailRow.best_audio" size="small" variant="tonal">{{ detailRow.best_audio }}</v-chip>
              </div>
              <div v-if="detailRow.status === 'running'" class="mt-2">
                <v-progress-linear :model-value="detailRow.progress || 0" color="info" height="6" rounded />
                <div class="text-caption text-medium-emphasis mt-1">{{ detailRow.stage || '处理中' }} · {{ detailRow.progress || 0 }}%</div>
              </div>
              <div v-if="failReason(detailRow)" class="text-caption text-error mt-2">失败原因：{{ failReason(detailRow) }}</div>
              <div v-if="choices[detailRow.id]" class="text-caption text-success mt-2">
                <template v-if="choices[detailRow.id].discs && Object.keys(choices[detailRow.id].discs).length">
                  已记录预览选择：{{ Object.keys(choices[detailRow.id].discs).length }} 张盘（{{ Object.entries(choices[detailRow.id].discs).filter(([, v]) => v && (v.playlist || v.audio_tracks || v.subtitle_tracks)).length }} 张有手动选择）
                </template>
                <template v-else>
                  已记录预览选择：{{ choices[detailRow.id].playlist || '自动' }} · 音轨 {{ (choices[detailRow.id].audio_tracks || []).length || '全部' }} · 字幕 {{ (choices[detailRow.id].subtitle_tracks || []).length }}
                </template>
              </div>
            </div>
          </div>

          <div class="detail-grid">
            <div class="detail-row"><span>文件名</span>{{ detailRow.output_name || '-' }}</div>
            <div class="detail-row"><span>来源</span>{{ sourceText(detailRow) }}</div>
            <div class="detail-row"><span>原盘体积</span>{{ detailRow.size_text || '-' }}</div>
            <div class="detail-row"><span>片长</span>{{ detailRow.duration_text || '-' }}</div>
            <div class="detail-row detail-row--stack">
              <span>动态范围</span>
              <div>{{ detailRow.video_range || '-' }}<div v-if="detailRow.video_range_text" class="detail-sub">{{ detailRow.video_range_text }}</div></div>
            </div>
            <div class="detail-row"><span>最佳音轨</span>{{ detailRow.best_audio || '-' }}</div>
            <div class="detail-row"><span>候选播放列表</span>{{ detailRow.playlist_count || (detailRow.playlists || []).length }} 条<span v-if="detailRow.playlist_name">，已选 {{ detailRow.playlist_name }}</span></div>
            <div class="detail-row"><span>原盘目录</span>{{ detailRow.disc_dir || '-' }}</div>
            <div class="detail-row"><span>输出目录</span>{{ detailRow.output_dir || '-' }}</div>
            <div v-if="detailRow.image_path" class="detail-row detail-row--stack">
              <span>镜像文件</span>
              <div v-if="isMultiDisc(detailRow)">
                <div v-for="(disc, discIndex) in detailRow.discs" :key="'img-' + discIndex">
                  {{ disc.image_path || disc.disc_dir || '-' }}
                </div>
              </div>
              <div v-else>{{ detailRow.image_path }}</div>
            </div>
            <div v-if="detailRow.mount_text" class="detail-row"><span>挂载状态</span>{{ detailRow.mount_text }}</div>
            <div class="detail-row"><span>检查时间</span>{{ detailRow.checked_at || '-' }}</div>
            <div v-if="detailRow.finished_at" class="detail-row"><span>结束时间</span>{{ detailRow.finished_at }}</div>
            <div v-if="detailRow.message" class="detail-row"><span>说明</span>{{ detailRow.message }}</div>
          </div>

          <!-- 多盘：同一部电影的多个盘，封装时按顺序拼成一个 MKV -->
          <template v-if="isMultiDisc(detailRow)">
            <div class="detail-section-title">多盘（{{ (detailRow.discs || []).length }} 张盘，合并封装为一个 MKV）</div>
            <div class="disc-list">
              <div v-for="(disc, discIndex) in detailRow.discs" :key="discIndex" class="disc-card">
                <div class="disc-head">
                  <v-icon icon="mdi-disc" size="16" class="me-1" />
                  <span class="disc-name">{{ discTitle(disc, discIndex) }}</span>
                  <span v-if="discPartCount(disc)" class="disc-meta">{{ discPartCount(disc) }} 段正片</span>
                  <span v-if="discDuration(disc)" class="disc-meta">{{ discDuration(disc) }}</span>
                  <v-spacer />
                  <v-chip size="x-small" variant="tonal">{{ disc.from_image ? 'ISO' : 'BDMV' }}</v-chip>
                </div>
                <div class="disc-path">{{ disc.image_path || disc.disc_dir }}</div>
                <div v-if="discChoiceSummary(disc)" class="disc-meta">已选：{{ discChoiceSummary(disc) }}</div>
                <div v-if="disc.parts && disc.parts.length" class="disc-parts">
                  <div v-for="(part, partIndex) in disc.parts" :key="partIndex" class="disc-part">
                    <v-icon icon="mdi-filmstrip" size="14" class="me-1" />
                    <span>{{ part.playlist_name }}</span>
                    <span class="disc-meta">{{ part.duration_text }}</span>
                    <span v-if="part.chapter_count" class="disc-meta">{{ part.chapter_count }} 个章节</span>
                  </div>
                </div>
              </div>
            </div>
          </template>
        </v-card-text>
        <v-divider />
        <v-card-actions class="flex-wrap" style="gap: 8px">
          <v-btn variant="tonal" prepend-icon="mdi-eye-outline" :disabled="detailRow.status === 'running'" @click="openPreview(detailRow)">原盘预览</v-btn>
          <v-btn v-if="detailRow.status === 'failed'" variant="tonal" color="warning" prepend-icon="mdi-backup-restore" :loading="resetting" @click="resetFailure(detailRow)">恢复为未整理</v-btn>
          <v-spacer />
          <v-btn variant="text" @click="closeDetail">关闭</v-btn>
          <v-btn color="primary" variant="flat" prepend-icon="mdi-play-circle-outline" :loading="submitting" :disabled="detailRow.status === 'running'" @click="startOne(detailRow)">开始整理</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <PreviewDialog v-model="previewOpen" :item="previewItem" @apply="applyChoice" @start="startFromPreview" />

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
.bulk-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.bulk-text { font-size: 0.82rem; opacity: 0.8; }
.bulk-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.filter-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.filter-search { flex: 1 1 220px; min-inline-size: 160px; }
.filter-sort { flex: 0 1 180px; min-inline-size: 140px; }
.filter-switch { flex: 0 0 auto; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame { position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer; }
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75; }
.poster-tags { position: absolute; inset-block-start: 8px; inset-inline-start: 8px; inset-inline-end: 8px; display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
.poster-badge { display: inline-block; padding: 1px 8px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(var(--v-theme-warning), 0.9); color: rgb(var(--v-theme-on-warning)); }
.poster-badge.badge-failed { background: rgba(var(--v-theme-error), 0.9); color: rgb(var(--v-theme-on-error)); }
.poster-badge.badge-running { background: rgb(var(--v-theme-info)); color: rgb(var(--v-theme-on-info)); }
.poster-range { display: inline-block; max-inline-size: 100%; padding: 0 6px; border-radius: 8px; font-size: 10px; line-height: 18px; background: rgba(0, 0, 0, 0.55); color: #fff; word-break: break-word; }
.poster-kind { display: inline-block; padding: 0 6px; border-radius: 8px; font-size: 10px; line-height: 18px; background: rgba(0, 0, 0, 0.55); color: #fff; }
.poster-multi { display: inline-block; padding: 0 6px; border-radius: 8px; font-size: 10px; line-height: 18px; background: rgb(var(--v-theme-primary)); color: rgb(var(--v-theme-on-primary)); }
.poster-card.selected .poster-frame { outline: 3px solid rgb(var(--v-theme-primary)); outline-offset: -3px; }
.poster-check { position: absolute; inset-block-end: 8px; inset-inline-end: 8px; inline-size: 26px; block-size: 26px; display: grid; place-items: center; border-radius: 50%; background: rgba(0, 0, 0, 0.45); color: #fff; cursor: pointer; }
.poster-check.on { background: rgb(var(--v-theme-primary)); }
.poster-progress { position: absolute; inset-inline: 8px; inset-block-end: 8px; display: flex; flex-direction: column; gap: 2px; font-size: 10px; color: #fff; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.6); }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-title { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.68; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.detail-top { display: flex; gap: 14px; margin-block-end: 12px; }
.detail-poster { flex: 0 0 110px; aspect-ratio: 2 / 3; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); }
.detail-poster img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.detail-head-info { flex: 1 1 auto; min-inline-size: 0; }
.detail-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.detail-grid { display: flex; flex-direction: column; }
.detail-row { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px; padding: 5px 0; font-size: 0.86rem; word-break: break-all; border-block-end: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.detail-row > span { opacity: 0.65; }
.detail-section-title { margin-block-start: 10px; font-size: 0.8rem; opacity: 0.7; }
.disc-list { display: flex; flex-direction: column; gap: 8px; margin-block-start: 6px; }
.disc-card { padding: 8px 10px; border-radius: 8px; background: rgba(var(--v-theme-on-surface), 0.05); }
.disc-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 0.82rem; }
.disc-name { font-weight: 600; }
.disc-meta { font-size: 0.72rem; opacity: 0.65; }
.disc-path { margin-block-start: 3px; font-size: 0.72rem; opacity: 0.55; word-break: break-all; }
.disc-parts { margin-block-start: 5px; display: flex; flex-direction: column; gap: 3px; }
.disc-part { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 0.76rem; }
.detail-row--stack { align-items: start; }
.detail-row .detail-sub { font-size: 0.78rem; opacity: 0.7; margin-top: 2px; line-height: 1.35; }
@media (max-width: 699px) {
  .poster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  .detail-poster { flex-basis: 84px; }
}
</style>
