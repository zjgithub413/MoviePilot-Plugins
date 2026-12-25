<script setup>
/**
 * 待人工对比：海报墙展示需人工对比的电影；点海报选择要保留的版本。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { loadPageData, reviewChoose, reviewSkip } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  data: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['refresh', 'goto'])

const loading = ref(false)
const busy = ref('')
const error = ref('')
const message = ref('')
const items = ref([])
const extras = ref([])
const selection = ref({})
const selectedTitles = ref([])
const detail = ref(null)
// 页面内确认框状态（不使用 window.confirm：iOS WebView 宿主未实现 JS 确认面板，会直接返回 false）
const confirmState = ref(null)

const selectedCount = computed(() => selectedTitles.value.length)

function applyData(data) {
  items.value = (data && data.review) || []
  extras.value = (data && data.review_extra) || []
  const valid = new Set(items.value.map(i => i && i.title).filter(Boolean))
  selectedTitles.value = selectedTitles.value.filter(t => valid.has(t))
}

/**
 * 勾选/取消海报右下角的选择圆点。
 *
 * @param {object} item 待对比条目
 */
function toggleSelect(item) {
  const title = item && item.title
  if (!title) return
  const idx = selectedTitles.value.indexOf(title)
  if (idx >= 0) selectedTitles.value.splice(idx, 1)
  else selectedTitles.value.push(title)
}

/**
 * 判断条目的海报是否已勾选。
 *
 * @param {object} item 待对比条目
 * @returns {boolean} 是否已选
 */
function isSelected(item) {
  return !!(item && item.title && selectedTitles.value.includes(item.title))
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await loadPageData()
    applyData(data)
    emit('refresh')
  } catch (err) {
    error.value = '读取待人工对比失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
  }
}

function choice(item) {
  return (item && selection.value[item.title || '']) || ''
}

function setChoice(item, path) {
  if (!item) return
  const title = item.title || ''
  const next = { ...selection.value }
  if (path && next[title] === path) delete next[title]
  else if (path) next[title] = path
  selection.value = next
}

function factsText(values) {
  if (!values || !values.length) return '-'
  return values.join(' / ')
}

function audioText(texts) {
  const ignore = ['sub ', 'cmsub', '中字', 'chs', 'cht', 'hevc', 'h264', 'mpeg 2', 'vc 1',
    '2160p 4k uhd', '1080p', '720p', '480p', '10bit', 'hdr', 'sdr', 'no-hdr']
  const rows = (texts || []).filter(t => !ignore.includes(t) && !/^\d{5}$/.test(t))
  return rows.length ? rows.join(' / ') : '-'
}

function subtitleText(texts) {
  const rows = (texts || []).filter(t => t.startsWith('sub '))
  return rows.length ? rows.map(t => t.slice(4)).join(' / ') : '无'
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

function openDetail(item) { detail.value = item }

async function skipReview(item) {
  if (!item || !item.title) return
  if (choice(item)) {
    error.value = '已勾选版本时不能跳过此影片，请先再次点击勾选框取消勾选'
    return
  }
  if (!(await askConfirm(`跳过《${item.title}》后，该影片不再出现在待人工对比与待清理中，后续扫描也会跳过。确认跳过？`, { title: '跳过此影片', confirmText: '跳过', destructive: true }))) return
  busy.value = item.title
  error.value = ''
  message.value = ''
  try {
    const data = await reviewSkip(item.title)
    message.value = (data && data.message) || '已跳过该影片'
    const next = { ...selection.value }
    delete next[item.title]
    selection.value = next
    detail.value = null
    await load()
  } catch (err) {
    error.value = '跳过失败：' + (err && err.message ? err.message : err)
  } finally {
    busy.value = ''
  }
}

async function chooseReview(item) {
  if (!item || !item.title) return
  const keepPath = choice(item)
  if (!keepPath) {
    error.value = '请先选择一个要保留的版本'
    return
  }
  const keepVersion = (item.versions || []).find(v => v.path === keepPath) || {}
  if (!(await askConfirm(`确认保留「${keepVersion.kind_text || '该版本'}」并清理其他 ${(item.versions || []).length - 1} 个版本？其他版本会进入待清理，需在待清理页再次确认后才会删除。`, { title: '保留此文件', confirmText: '保留并转入待清理', destructive: true }))) return
  busy.value = item.title
  error.value = ''
  message.value = ''
  try {
    const data = await reviewChoose(item.title, keepPath)
    message.value = (data && data.message) || '已转入待清理'
    const next = { ...selection.value }
    delete next[item.title]
    selection.value = next
    detail.value = null
    emit('goto', 'pending')
    await load()
  } catch (err) {
    error.value = '转入待清理失败：' + (err && err.message ? err.message : err)
  } finally {
    busy.value = ''
  }
}

const detailChoice = computed(() => (detail.value ? choice(detail.value) : ''))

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
        <h2>待人工对比</h2>
        <p>规则组无法给出结论的重复影片，以及由待清理转入的影片：点海报查看各版本探测信息，自行选择要保留的文件</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="loading" @click="load">刷新</v-btn>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>
    <v-alert v-if="message" type="success" variant="tonal" density="compact">{{ message }}</v-alert>
    <v-alert v-if="items.length" type="info" variant="tonal" density="compact">
      以下 {{ items.length }} 部电影中，{{ extras.length }} 部由待清理页「对比」转入（自动判定已撤回），其余为规则组无法给出结论的影片。本模块不做任何删除。
    </v-alert>

    <div v-if="loading && !items.length" class="empty-state">加载中…</div>
    <div v-else-if="!items.length" class="empty-state">
      <v-icon icon="mdi-compare-horizontal" size="44" />
      <div>没有需要人工对比的电影。无法识别或规则组无法区分的重复版本会出现在这里。</div>
    </div>
    <div v-else class="poster-grid">
      <article v-for="(item, index) in items" :key="index" class="poster-card" :class="{ selected: !!choice(item), picked: isSelected(item) }">
        <div class="poster-frame" role="button" tabindex="0" @click="openDetail(item)" @keyup.enter="openDetail(item)">
          <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-movie-open" size="34" />
            <span>{{ item.title }}</span>
          </div>
          <span class="poster-badge" :class="{ extra: item.converted }">{{ item.converted ? '对比转入' : '待对比' }}</span>
          <span class="poster-check" :class="{ on: isSelected(item) }" @click.stop="toggleSelect(item)">
            <v-icon size="16">{{ isSelected(item) ? 'mdi-check' : '' }}</v-icon>
          </span>
        </div>
        <div class="poster-meta">
          <div class="poster-title" :title="item.title">{{ item.title }}</div>
          <div class="poster-sub">{{ (item.versions || []).length }} 个版本</div>
        </div>
      </article>
    </div>

    <v-dialog :model-value="!!detail" max-width="1100" scrollable @update:model-value="(v) => !v && (detail = null)">
      <v-card v-if="detail">
        <v-card-title class="d-flex align-center">
          <span class="text-truncate">{{ detail.title }}</span>
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" size="small" @click="detail = null" />
        </v-card-title>
        <v-divider />
        <v-card-text>
          <div class="detail-meta">
            规则组：{{ detail.rule_group }}｜目录：{{ detail.directory }}｜检查时间：{{ detail.time || '-' }}
          </div>
          <div v-if="detail.status_text" class="detail-meta">{{ detail.status_text }}</div>
          <div class="table-wrap">
            <table class="version-table">
              <thead>
                <tr>
                  <th class="pick-col">选择</th>
                  <th>载体</th>
                  <th>体积</th>
                  <th>优先级层级</th>
                  <th>分辨率</th>
                  <th>片源</th>
                  <th>编码</th>
                  <th>HDR</th>
                  <th>音轨</th>
                  <th>字幕</th>
                  <th>判定记录</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(version, vIndex) in detail.versions || []" :key="vIndex">
                  <td class="pick-col">
                    <v-checkbox-btn :model-value="detailChoice" :value="version.path" density="compact" hide-details
                      @update:model-value="setChoice(detail, version.path)" />
                  </td>
                  <td>
                    {{ version.kind_text }}
                    <div class="path-text">{{ version.path }}</div>
                  </td>
                  <td>{{ version.size }}</td>
                  <td>{{ version.priority ? '第 ' + version.priority + ' 层' : '未命中' }}</td>
                  <td>{{ factsText(version.facts && version.facts.resolutions) }}</td>
                  <td>{{ factsText(version.facts && version.facts.sources) }}</td>
                  <td>{{ factsText(version.facts && version.facts.vcodecs) }}</td>
                  <td>{{ factsText(version.facts && version.facts.hdr) }}</td>
                  <td>{{ audioText(version.tech_texts) }}</td>
                  <td>{{ subtitleText(version.tech_texts) }}</td>
                  <td>{{ (version.record_texts || []).join(' / ') || '无记录' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="detail-meta mt-2">
            探测到的全部流信息：
            <span v-for="(version, vIndex) in detail.versions || []" :key="'all' + vIndex">
              【{{ version.kind_text }}】{{ (version.tech_texts || []).join('、') || '未探测到' }}；
            </span>
          </div>
        </v-card-text>
        <v-divider />
        <v-card-actions>
          <v-btn variant="tonal" color="error" size="small" :disabled="!!detailChoice" :loading="busy === detail.title" @click="skipReview(detail)">
            跳过此影片
          </v-btn>
          <v-spacer />
          <v-btn variant="text" @click="detail = null">关闭</v-btn>
          <v-btn variant="flat" color="primary" size="small" :disabled="!detailChoice" :loading="busy === detail.title" @click="chooseReview(detail)">
            保留此文件
          </v-btn>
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
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 48px 16px; opacity: 0.7; text-align: center; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame { position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0; border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer; }
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-card.selected .poster-frame { outline: 3px solid rgb(var(--v-theme-primary)); outline-offset: -3px; }
.poster-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75; }
.poster-badge { position: absolute; inset-block-start: 8px; inset-inline-start: 8px; padding: 1px 8px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(var(--v-theme-info), 0.9); color: rgb(var(--v-theme-on-info)); }
.poster-badge.extra { background: rgba(var(--v-theme-warning), 0.9); color: rgb(var(--v-theme-on-warning)); }
.poster-check { position: absolute; inset-block-end: 8px; inset-inline-end: 8px; inline-size: 26px; block-size: 26px; display: grid; place-items: center; border-radius: 50%; background: rgba(0, 0, 0, 0.45); color: #fff; cursor: pointer; }
.poster-check.on { background: rgb(var(--v-theme-primary)); }
.poster-card.picked .poster-frame { outline: 3px solid rgb(var(--v-theme-primary)); outline-offset: -3px; }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-title { font-size: 12px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.68; }
.detail-meta { font-size: 12px; opacity: 0.72; margin-bottom: 6px; }
.table-wrap { overflow-x: auto; }
.version-table { min-width: 960px; border-collapse: collapse; font-size: 12px; }
.version-table th, .version-table td { padding: 6px 8px; text-align: left; vertical-align: top; border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); word-break: break-all; }
.pick-col { width: 56px; text-align: center; white-space: nowrap; }
.path-text { opacity: 0.65; }

@media (max-width: 699px) {
  .poster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
}
</style>