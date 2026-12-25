<script setup>
/**
 * 检查明细：海报墙展示最近一次扫描的全部重复条目，点海报看具体判定。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { loadPageData } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
})

const loading = ref(false)
const error = ref('')
const localData = ref(props.data || {})
const detailItem = ref(null)
const keyword = ref('')
const sortKey = ref('time')
const sortDesc = ref({ time: true, state: false, title: false })

const SORT_OPTIONS = [
  { title: '最近扫描', value: 'time' },
  { title: '影片名', value: 'title' },
  { title: '清理状态', value: 'state' },
]

const items = computed(() => {
  const list = (localData.value && localData.value.report && localData.value.report.items) || []
  return list.filter(item => item.status !== 'single')
})

function sortValue(item, field) {
  if (field === 'title') return String(item.title || '')
  if (field === 'state') return String(item.clean_state || '')
  return String(item.clean_time || item.status_text || item.time || '')
}

/**
 * 切换排序字段；再次点击同一字段则反转升降序。
 * @param {string} key 排序字段
 */
function toggleSort(key) {
  if (sortKey.value === key) {
    sortDesc.value[key] = !sortDesc.value[key]
    return
  }
  sortKey.value = key
}

const rows = computed(() => {
  const key = String(keyword.value || '').trim().toLowerCase()
  const filtered = items.value.filter(item => {
    if (!key) return true
    const text = `${item.title || ''} ${item.rule_group || ''} ${item.keep_label || ''} ${item.drop_label || ''} ${item.status_text || ''} ${item.clean_state || ''} ${item.source || ''}`.toLowerCase()
    return text.includes(key)
  })
  const field = sortKey.value
  const desc = Boolean(sortDesc.value[field])
  return filtered.sort((a, b) => {
    const diff = field === 'title' || field === 'state'
      ? sortValue(a, field).localeCompare(sortValue(b, field), 'zh')
      : sortValue(a, field).localeCompare(sortValue(b, field))
    return desc ? -diff : diff
  })
})

function cleanStateColor(state) {
  if (state === '已手动清理') return 'success'
  if (state === '已自动清理') return 'info'
  return 'default'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    localData.value = (await loadPageData()) || {}
  } catch (err) {
    error.value = '读取检查明细失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
  }
}

watch(() => props.data, (data) => { if (data && Object.keys(data).length) localData.value = data }, { deep: true })
onMounted(async () => {
  if (props.data && Object.keys(props.data || {}).length) localData.value = props.data
  else await load()
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>检查明细</h2>
        <p>最近一次扫描发现的全部重复条目，共 {{ items.length }} 条；点海报看具体情况</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="load">刷新</v-btn>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>

    <div v-if="items.length" class="filter-bar">
      <v-text-field v-model="keyword" density="compact" variant="outlined" hide-details placeholder="搜索片名 / 判定 / 版本 / 清理情况" clearable class="filter-search" />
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

    <div v-if="loading && !items.length" class="empty-state">加载中…</div>
    <div v-else-if="!items.length" class="empty-state">
      <v-icon icon="mdi-movie-off-outline" size="44" />
      <div>本次检查没有发现同名重复版本。</div>
    </div>
    <div v-else-if="!rows.length" class="empty-state">
      <v-icon icon="mdi-filter-outline" size="44" />
      <div>没有符合条件的条目。</div>
    </div>
    <div v-else class="poster-grid">
      <article v-for="(item, index) in rows" :key="index" class="poster-card">
        <div class="poster-frame" role="button" tabindex="0" @click="detailItem = item" @keyup.enter="detailItem = item">
          <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-movie-open" size="34" />
            <span>{{ item.title }}</span>
          </div>
          <span class="poster-badge" :class="'state-' + (item.status || 'other')">
            {{ item.clean_state || '未清理' }}
          </span>
        </div>
        <div class="poster-meta">
          <div class="poster-title" :title="item.title">{{ item.title }}</div>
          <div class="poster-sub">{{ item.status_text || '-' }}</div>
        </div>
      </article>
    </div>

    <v-dialog :model-value="!!detailItem" max-width="760" scrollable @update:model-value="(v) => !v && (detailItem = null)">
      <v-card v-if="detailItem">
        <v-card-title class="d-flex align-center">
          <span class="text-truncate">{{ detailItem.title }}</span>
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" size="small" @click="detailItem = null" />
        </v-card-title>
        <v-divider />
        <v-card-text>
          <div class="detail-row"><span>规则组</span>{{ detailItem.rule_group || '-' }}</div>
          <div class="detail-row"><span>处理结果</span>{{ detailItem.status_text || '-' }}</div>
          <div class="detail-row">
            <span>清理情况</span>
            <v-chip size="small" :color="cleanStateColor(detailItem.clean_state)" variant="tonal">
              {{ detailItem.clean_state || '未清理' }}
            </v-chip>
          </div>
          <div v-if="detailItem.clean_time" class="detail-row"><span>清理时间</span>{{ detailItem.clean_time }}</div>

          <div v-if="(detailItem.clean_records || []).length" class="record-section">
            <div class="record-title">清理记录（共 {{ (detailItem.clean_records || []).length }} 次，最新在前）</div>
            <div v-for="(rec, rIndex) in detailItem.clean_records" :key="rIndex" class="clean-record" :class="{ latest: rIndex === 0 }">
              <div class="record-head">
                <span class="record-index">{{ rIndex === 0 ? '最新' : '第 ' + ((detailItem.clean_records || []).length - rIndex) + ' 次' }}</span>
                <span class="record-time">{{ rec.time || '-' }}</span>
                <v-chip v-if="rec.mode" size="x-small" variant="tonal">{{ rec.mode === 'auto' ? '自动清理' : '手动清理' }}</v-chip>
              </div>
              <div class="record-line"><span>保留</span>{{ rec.keep_label || rec.keep_path || '-' }}</div>
              <div class="record-line"><span>淘汰</span>{{ rec.drop_label || rec.drop_path || '-' }}</div>
              <div v-if="rec.reason" class="record-line"><span>依据</span>{{ rec.reason }}</div>
            </div>
          </div>
        </v-card-text>
        <v-divider />
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="detailItem = null">关闭</v-btn>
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
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 48px 16px; opacity: 0.7; text-align: center; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame { position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer; }
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75; }
.poster-badge { position: absolute; inset-block-start: 8px; inset-inline-start: 8px; padding: 1px 8px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(0, 0, 0, 0.6); color: #fff; }
.poster-badge.state-pending { background: rgba(var(--v-theme-warning), 0.95); color: rgb(var(--v-theme-on-warning)); }
.poster-badge.state-done { background: rgba(var(--v-theme-success), 0.95); color: #fff; }
.poster-badge.state-failed { background: rgba(var(--v-theme-error), 0.95); color: #fff; }
.poster-badge.state-skip { background: rgba(var(--v-theme-info), 0.95); color: #fff; }
.poster-badge.state-cleaned { background: rgba(var(--v-theme-success), 0.95); color: #fff; }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-title { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.68; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.detail-row { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px; padding: 5px 0; font-size: 0.86rem; word-break: break-all; }
.detail-row > span { opacity: 0.65; }

.record-section { margin-top: 12px; border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); padding-top: 10px; }
.record-title { font-size: 0.86rem; font-weight: 600; margin-bottom: 8px; }
.clean-record { border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 8px; padding: 8px 10px; margin-bottom: 8px; font-size: 0.8rem; }
.clean-record.latest { border-color: rgba(var(--v-theme-primary), 0.5); }
.record-head { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.record-index { font-weight: 600; }
.record-time { opacity: 0.7; font-family: monospace; }
.record-line { display: grid; grid-template-columns: 40px minmax(0, 1fr); gap: 6px; padding: 2px 0; word-break: break-all; }
.record-line > span { opacity: 0.6; }

@media (max-width: 699px) {
  .poster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
}
</style>