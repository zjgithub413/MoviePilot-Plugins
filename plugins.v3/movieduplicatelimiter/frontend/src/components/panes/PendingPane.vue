<script setup>
/**
 * 待清理：海报墙展示待清理的低优先级版本；点海报看详情并操作。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { clean, loadPageData, reviewConvert } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['refresh', 'goto'])

const loading = ref(false)
const saving = ref(false)
const error = ref('')
const message = ref('')
const items = ref([])
const selectedIds = ref([])
const detail = ref(null)
const keyword = ref('')
const sortKey = ref('time')
const onlyFailed = ref(false)
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null)

const SORT_OPTIONS = [
  { title: '最近扫描在前', value: 'time' },
  { title: '影片名', value: 'title' },
]

// 按关键字与“只看失败”过滤，再按所选排序方式排列
const rows = computed(() => {
  const key = String(keyword.value || '').trim().toLowerCase()
  const filtered = (items.value || []).filter(item => {
    if (onlyFailed.value && item.status !== 'failed') return false
    if (!key) return true
    const text = `${item.title || ''} ${item.rule_group || ''} ${item.directory || ''} ${item.keep_label || ''} ${item.drop_label || ''} ${item.drop_path || ''}`.toLowerCase()
    return text.includes(key)
  })
  return filtered.sort((a, b) => {
    if (sortKey.value === 'title') return String(a.title || '').localeCompare(String(b.title || ''), 'zh')
    return String(b.time || '').localeCompare(String(a.time || ''))
  })
})

const failedCount = computed(() => (items.value || []).filter(i => i.status === 'failed').length)

const selectedCount = computed(() => selectedIds.value.filter(id => rows.value.some(r => r.id === id)).length)

function applyData(data) {
  items.value = (data && data.pending) || []
  const valid = new Set(items.value.map(i => i.id))
  selectedIds.value = selectedIds.value.filter(id => valid.has(id))
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await loadPageData()
    applyData(data)
    emit('refresh')
  } catch (err) {
    error.value = '读取待清理失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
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

function toggleSelect(item) {
  const id = item && item.id
  if (!id) return
  const idx = selectedIds.value.indexOf(id)
  if (idx >= 0) selectedIds.value.splice(idx, 1)
  else selectedIds.value.push(id)
}

/**
 * 提交一批清理：选中的项全部提交，失败项保留在待清理列表里。
 *
 * @param {string[]} ids 待清理项标识
 * @param {string} confirmText 确认提示
 */
async function cleanItems(ids, confirmText) {
  const targets = (ids || []).filter(Boolean)
  if (!targets.length) return
  if (!(await askConfirm(confirmText, { title: '确认清理', confirmText: '清理', destructive: true }))) return
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    const data = await clean(targets)
    message.value = (data && data.message) || '清理已提交'
    const failed = (data && data.failed) || []
    detail.value = null
    // 清理成功的移出勾选，失败的保持勾选便于重试
    selectedIds.value = selectedIds.value.filter(id => failed.includes(id))
    await load()
  } catch (err) {
    error.value = '清理失败：' + (err && err.message ? err.message : err)
  } finally {
    saving.value = false
  }
}

function cleanOne(item) {
  if (!item || !item.id) return
  return cleanItems([item.id], `确认删除《${item.title || '该电影'}》的低优先级版本？`)
}

function cleanSelected() {
  const ids = rows.value.filter(i => selectedIds.value.includes(i.id)).map(i => i.id)
  if (!ids.length) {
    error.value = '请先勾选要清理的电影'
    return
  }
  return cleanItems(ids, `确认清理已勾选的 ${ids.length} 部电影的低优先级版本？该操作不可撤销。`)
}

function cleanAll() {
  const ids = rows.value.map(i => i.id).filter(Boolean)
  if (!ids.length) {
    error.value = '没有可清理的电影'
    return
  }
  return cleanItems(ids, `确认清理全部 ${ids.length} 部电影的低优先级版本？该操作不可撤销。`)
}

async function convertItems(rows) {
  const list = (rows || []).filter(i => i && i.id)
  if (!list.length) return
  const titles = list.map(i => i.title || '').filter(Boolean)
  if (!(await askConfirm(
    `确认把 ${titles.length} 部电影的自动判定转为人工对比？\n`
    + `${titles.slice(0, 5).join('、')}${titles.length > 5 ? ' 等' : ''}\n`
    + '这些电影会移出待清理，改到「待人工对比」由你手动选择要保留的文件，本操作不会删除任何文件。',
    { title: '转为人工对比', confirmText: '转入对比' },
  ))) return
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    const data = await reviewConvert(list.map(i => ({ title: i.title || '', id: i.id })))
    message.value = (data && data.message) || '已转入待人工对比'
    detail.value = null
    selectedIds.value = []
    const converted = (data && data.converted) || []
    if (converted.length) emit('goto', 'review')
    await load()
  } catch (err) {
    error.value = '转入待人工对比失败：' + (err && err.message ? err.message : err)
  } finally {
    saving.value = false
  }
}

function convertOne(item) {
  return convertItems(item ? [item] : [])
}

function convertSelected() {
  const rows = items.value.filter(i => selectedIds.value.includes(i.id))
  if (!rows.length) {
    error.value = '请先勾选要转入人工对比的电影'
    return
  }
  return convertItems(rows)
}

function openDetail(item) { detail.value = item }

watch(() => props.data, (data) => { if (data && Object.keys(data).length) applyData(data) }, { deep: true })

onMounted(async () => {
  if (props.data && Object.keys(props.data || {}).length) applyData(props.data)
  else await load()
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>待清理</h2>
        <p>以下电影存在可清理的低优先级版本，点海报看详情后确认清理，或转入人工对比</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="load">刷新</v-btn>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>
    <v-alert v-if="message" type="success" variant="tonal" density="compact">{{ message }}</v-alert>

    <div v-if="items.length" class="bulk-bar">
      <span class="bulk-text">已选 {{ selectedCount }} / {{ rows.length }}</span>
      <v-spacer />
      <div class="bulk-actions">
        <v-btn color="error" variant="flat" size="small" prepend-icon="mdi-delete-sweep" :loading="saving" :disabled="!selectedCount" @click="cleanSelected">
          清理已选
        </v-btn>
        <v-btn color="error" variant="tonal" size="small" prepend-icon="mdi-delete-forever" :loading="saving" :disabled="!rows.length" @click="cleanAll">
          全部清理
        </v-btn>
        <v-btn color="primary" variant="tonal" size="small" prepend-icon="mdi-compare-horizontal" :loading="saving" :disabled="!selectedCount" @click="convertSelected">
          对比已选
        </v-btn>
      </div>
    </div>
    <div v-if="items.length" class="filter-bar">
      <v-text-field v-model="keyword" density="compact" variant="outlined" hide-details placeholder="搜索片名 / 目录 / 保留或删除版本" clearable class="filter-search" />
      <v-select v-model="sortKey" :items="SORT_OPTIONS" item-title="title" item-value="value" density="compact" variant="outlined" hide-details class="filter-sort" />
      <v-switch v-model="onlyFailed" :label="`只看失败（${failedCount}）`" hide-details inset density="compact" color="primary" class="filter-switch" />
    </div>
    <div v-if="items.length" class="bulk-note">
      点海报右下角圆点勾选后批量执行，未勾选的电影保持不变；若系统自动判定的保留版本不对，点「对比」把影片转入待人工对比，由你手动选择要保留的文件（不会删除任何文件）。
    </div>

    <div v-if="loading && !items.length" class="empty-state">加载中…</div>
    <div v-else-if="!items.length" class="empty-state">
      <v-icon icon="mdi-inbox-outline" size="44" />
      <div>没有待清理项目。自动清理模式下低优先级版本会在扫描时直接删除；手动清理模式下需扫描后在此确认。</div>
    </div>
    <div v-else-if="!rows.length" class="empty-state">
      <v-icon icon="mdi-filter-outline" size="44" />
      <div>没有符合条件的电影。</div>
    </div>
    <div v-else class="poster-grid">
      <article v-for="item in rows" :key="item.id" class="poster-card" :class="{ selected: selectedIds.includes(item.id) }">
        <div class="poster-frame" role="button" tabindex="0" @click="openDetail(item)" @keyup.enter="openDetail(item)">
          <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-movie-open" size="34" />
            <span>{{ item.title }}</span>
          </div>
          <span class="poster-badge" :class="{ failed: item.status === 'failed' }">{{ item.status === 'failed' ? '清理失败' : '待清理' }}</span>
          <span class="poster-check" :class="{ on: selectedIds.includes(item.id) }" @click.stop="toggleSelect(item)">
            <v-icon size="16">{{ selectedIds.includes(item.id) ? 'mdi-check' : '' }}</v-icon>
          </span>
        </div>
        <div class="poster-meta">
          <div class="poster-title" :title="item.title">{{ item.title }}</div>
          <div class="poster-sub" :title="item.status === 'failed' ? item.status_text : ''">保留 {{ item.keep_label || '—' }}</div>
        </div>
      </article>
    </div>

    <v-dialog :model-value="!!detail" max-width="720" scrollable @update:model-value="(v) => !v && (detail = null)">
      <v-card v-if="detail">
        <v-card-title class="d-flex align-center">
          {{ detail.title }}
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" size="small" @click="detail = null" />
        </v-card-title>
        <v-divider />
        <v-card-text>
          <div class="detail-row"><span>规则组</span>{{ detail.rule_group || '-' }}</div>
          <div v-if="detail.status === 'failed'" class="detail-row"><span>处理结果</span><span class="text-error">{{ detail.status_text || '清理失败' }}</span></div>
          <div class="detail-row"><span>媒体库目录</span>{{ detail.directory || '-' }}</div>
          <div class="detail-row"><span>保留版本</span>{{ detail.keep_label || '-' }}</div>
          <div class="detail-row"><span>待删除</span>{{ detail.drop_label || '-' }}</div>
          <div class="detail-row"><span>判定依据</span>{{ detail.reason || '-' }}</div>
          <div class="detail-row"><span>来源</span>{{ detail.source || '-' }}</div>
        </v-card-text>
        <v-divider />
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="detail = null">关闭</v-btn>
          <v-btn color="primary" variant="tonal" :loading="saving" @click="convertOne(detail)">对比</v-btn>
          <v-btn color="error" variant="flat" :loading="saving" @click="cleanOne(detail)">清理</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- 页面内确认框：不使用 window.confirm，兼容 iOS WebView -->
    <v-dialog :model-value="!!confirmState" max-width="420" @update:model-value="(v) => !v && resolveConfirm(false)">
      <v-card v-if="confirmState">
        <v-card-title class="text-subtitle-1">{{ confirmState.title }}</v-card-title>
        <v-card-text style="white-space: pre-line">{{ confirmState.message }}</v-card-text>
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
.filter-sort { flex: 0 1 180px; min-inline-size: 140px; }
.filter-switch { flex: 0 0 auto; }
.bulk-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.bulk-text { font-size: 0.82rem; opacity: 0.8; }
.bulk-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.bulk-note { font-size: 12px; opacity: 0.65; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 48px 16px; opacity: 0.7; text-align: center; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame { position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer; }
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-card.selected .poster-frame { outline: 3px solid rgb(var(--v-theme-primary)); outline-offset: -3px; }
.poster-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75; }
.poster-badge { position: absolute; inset-block-start: 8px; inset-inline-start: 8px; padding: 1px 8px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(var(--v-theme-warning), 0.9); color: rgb(var(--v-theme-on-warning)); }
.poster-badge.failed { background: rgba(var(--v-theme-error), 0.95); color: #fff; }
.poster-check { position: absolute; inset-block-end: 8px; inset-inline-end: 8px; inline-size: 26px; block-size: 26px; display: grid; place-items: center; border-radius: 50%; background: rgba(0, 0, 0, 0.45); color: #fff; cursor: pointer; }
.poster-check.on { background: rgb(var(--v-theme-primary)); }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-title { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.68; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.detail-row { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px; padding: 5px 0; font-size: 0.86rem; word-break: break-all; }
.detail-row > span { opacity: 0.65; }

@media (max-width: 699px) {
  .poster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
}
</style>