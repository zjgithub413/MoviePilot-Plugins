<script setup>
/**
 * 媒体库：电影 / 剧集两类，按作品聚合为海报墙展示。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { callPlugin } from '../../api.js'
import {
  fixTimeline as callFixTimeline, getBootstrap, getMedia, getMediaDetail, getOverview,
} from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})

const kind = ref('movie')
const category = ref('')
const keyword = ref('')
const onlyGaps = ref(false)
const page = ref(1)
const size = ref(48)
const loading = ref(true)
const error = ref('')
const message = ref('')
const items = ref([])
const total = ref(0)
const counts = ref({ movie: 0, tv: 0 })
const categories = ref([])
const selected = ref([])
const detailKey = ref('')
const detail = ref({ items: [] })
const detailLoading = ref(false)
const fixing = ref('')
// 剧集详情按季切换：'all' 表示全部，数字表示指定季
const detailSeason = ref('all')
// AI 翻译开关：未开启时 AI 按钮不可用
const aiEnabled = ref(false)
const aiQueueing = ref('')
const dlBusy = ref('')
// 手动检索：弹窗状态、结果与下载进度
const searchBusy = ref('')
const searchDialog = ref(false)
const searchLoading = ref(false)
const searchError = ref('')
const searchTitle = ref('')
const searchItems = ref([])
const searchProviders = ref([])
const searchSession = ref('')
const searchPath = ref('')
const searchDownloading = ref(-1)
// 剧集：手动检索可指定季/集，默认填当前文件自身的季集
const searchSeason = ref(0)
const searchEpisode = ref(0)
const searchIsTv = ref(false)
// 打开弹窗时不自动检索：先让用户选季集，点「开始搜索」才真正去搜
const searchStarted = ref(false)
// 检索已等待秒数（轮询期间显示，避免用户以为卡死）
const searchElapsed = ref(0)
// 本剧在库里实际存在的季集，用于下拉框
const seasonOptions = ref([])
const episodeOptions = ref([])
const searchItem = ref(null)
// 需要用户确认「季集不一致仍要下载」的候选
const conflictDialog = ref(false)
const conflictRow = ref(null)
const conflictMessage = ref('')
// 检索是否只拿到部分来源的结果（后端兜底超时）
const searchPartial = ref(false)
// 已被过滤掉的无关候选数（站点模糊搜索常带回别的片子）
const searchDropped = ref(0)

/**
 * 打开手动检索弹窗：只准备季集选项，不自动检索。
 *
 * 用户先选好季/集，再点「开始搜索」，避免一点就跑去搜错的那一集。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function openManualSearch(item) {
  if (!item || searchBusy.value) return
  searchDialog.value = true
  searchTitle.value = item.title || ''
  searchItem.value = item
  searchItems.value = []
  searchProviders.value = []
  searchError.value = ''
  searchSession.value = ''
  searchPartial.value = false
  searchDropped.value = 0
  searchStarted.value = false
  searchLoading.value = false
  seasonOptions.value = []
  episodeOptions.value = []
  searchPath.value = (item.paths || [])[0] || ''
  // 剧集从文件名里取季集作为默认值（如 S02E03）
  const stem = String(searchPath.value).split('/').pop() || ''
  const matched = stem.match(/[Ss](\d{1,2})[Ee](\d{1,3})/)
  searchIsTv.value = Boolean(matched)
  searchSeason.value = matched ? Number(matched[1]) : 0
  searchEpisode.value = matched ? Number(matched[2]) : 0
  await loadSeasonOptions(item.key)
}

/**
 * 读取本剧在库里实际拥有的季与集，生成下拉选项。
 *
 * @param {string} key 作品目录
 */
async function loadSeasonOptions(key) {
  try {
    const data = await callPlugin('media_seasons?key=' + encodeURIComponent(key))
    seasonOptions.value = (data && data.seasons) || []
    searchIsTv.value = Boolean(data && data.is_tv)
    // 默认值必须落在真实存在的季里，否则下拉框会显示空白
    if (searchIsTv.value && seasonOptions.value.length) {
      const exists = seasonOptions.value.some((s) => Number(s.season) === Number(searchSeason.value))
      if (!exists) searchSeason.value = Number(seasonOptions.value[0].season)
    }
    syncEpisodeOptions()
  } catch (err) {
    seasonOptions.value = []
  }
}

/**
 * 用户切换季：更新集选项并同步检索路径。
 *
 * @param {number} value 季号，-1 表示全部季
 */
function onSeasonChange(value) {
  searchSeason.value = Number(value)
  if (searchSeason.value === -1) {
    // 全部季：集下拉只保留「全部集」，路径取第一季第一个文件作为检索样本
    episodeOptions.value = [{ title: '全部集', value: 0 }]
    searchEpisode.value = 0
    const first = seasonOptions.value[0]
    const firstEp = first && (first.episodes || [])[0]
    if (firstEp && firstEp.path) searchPath.value = firstEp.path
    return
  }
  syncEpisodeOptions()
}

/**
 * 用户切换集：同步检索路径。
 *
 * @param {number} value 集号，0 表示全部集
 */
function onEpisodeChange(value) {
  searchEpisode.value = Number(value)
  applySeasonPath()
}

/**
 * 季变化时刷新集下拉选项，并把路径同步成该集对应的文件。
 */
function syncEpisodeOptions() {
  const all = [{ title: '全部集', value: 0 }]
  const season = seasonOptions.value.find((x) => Number(x.season) === Number(searchSeason.value))
  const episodes = season ? season.episodes || [] : []
  for (const ep of episodes) {
    all.push({ title: `第 ${ep.episode} 集`, value: Number(ep.episode) })
  }
  episodeOptions.value = all
  if (!episodes.some((ep) => Number(ep.episode) === Number(searchEpisode.value))) {
    searchEpisode.value = 0
  }
  applySeasonPath()
}

/**
 * 按当前季/集把检索目标路径指向对应文件。
 */
function applySeasonPath() {
  const season = seasonOptions.value.find((x) => Number(x.season) === Number(searchSeason.value))
  if (!season) return
  const episodes = season.episodes || []
  if (searchEpisode.value) {
    const hit = episodes.find((ep) => Number(ep.episode) === Number(searchEpisode.value))
    if (hit && hit.path) searchPath.value = hit.path
  } else if (episodes.length && episodes[0].path) {
    // 选「全部集」时用该季第一个文件作为检索样本（搜索词仍带季号）
    searchPath.value = episodes[0].path
  }
}

/**
 * 按用户选定的季/集开始检索。
 */
async function researchWithSeason() {
  if (searchLoading.value) return
  if (!searchPath.value) {
    searchError.value = searchIsTv.value ? '请先选择要检索的季/集' : '没有找到可检索的文件'
    return
  }
  // 只有剧集需要按季集校正路径；电影固定用自己那一个文件
  if (searchIsTv.value) {
    applySeasonPath()
  }
  if (!searchPath.value) {
    searchError.value = '该季下没有找到可用文件，请换个季再试'
    return
  }
  searchLoading.value = true
  searchError.value = ''
  searchStarted.value = true
  searchElapsed.value = 0
  try {
    // 检索要走几十秒，同步等待会被反代判成 504：先提交任务，再轮询结果
    const submitted = await callPlugin(
      'manual_search?path=' + encodeURIComponent(searchPath.value) +
      (searchIsTv.value
        ? '&season=' + encodeURIComponent(searchSeason.value > 0 ? searchSeason.value : 0) +
          '&episode=' + encodeURIComponent(searchEpisode.value || 0)
        : '')
    )
    if (!submitted || submitted.ok === false || !submitted.task) {
      searchError.value = (submitted && submitted.reason) || '检索任务提交失败'
      searchItems.value = []
      searchLoading.value = false
      return
    }
    const data = await pollManualSearch(submitted.task)
    if (data && data.ok === false) {
      searchError.value = data.reason || '检索失败'
      searchItems.value = []
    } else if (data) {
      searchItems.value = data.items || []
      searchProviders.value = data.providers || []
      searchSession.value = data.session || ''
      searchPartial.value = Boolean(data.partial)
      searchDropped.value = Number(data.unrelated_dropped || 0)
    }
  } catch (err) {
    searchError.value = '检索失败：' + (err && err.message ? err.message : err)
  } finally {
    searchLoading.value = false
  }
}

/**
 * 轮询手动检索任务，直到完成或超过上限（约 3 分钟）。
 *
 * @param {string} task 任务号
 * @returns {Promise<object>} 检索结果
 */
async function pollManualSearch(task) {
  const deadline = Date.now() + 180000
  let waited = 0
  while (Date.now() < deadline) {
    await new Promise((resolve) => window.setTimeout(resolve, 2000))
    waited += 2
    const data = await callPlugin('manual_search_status?task=' + encodeURIComponent(task))
    if (!data) continue
    if (data.state === 'running') {
      // 把已等待秒数显示出来，避免用户以为卡住
      searchElapsed.value = waited
      continue
    }
    return data
  }
  return { ok: false, reason: '检索超时（超过 3 分钟），请稍后重试' }
}

/**
 * 下载用户选中的那条候选字幕。
 *
 * @param {object} row 检索结果行
 */
async function downloadManual(row) {
  if (searchDownloading.value >= 0) return
  searchDownloading.value = row.index
  searchError.value = ''
  try {
    const data = await callPlugin('manual_download', 'POST', {
      session: searchSession.value,
      index: row.index,
      path: searchPath.value,
      season: searchIsTv.value ? searchSeason.value : 0,
      episode: searchIsTv.value ? searchEpisode.value : 0,
    })
    if (data && data.success === false) {
      // 季集不一致：后端会拒绝，转为二次确认
      if (row.episode_conflict || /别的季|不一致/.test(String(data.message || ''))) {
        conflictRow.value = row
        conflictMessage.value = data.message || '该候选与目标的季/集不一致'
        conflictDialog.value = true
      } else {
        searchError.value = data.message || '下载失败'
      }
    } else {
      message.value = (data && data.message) || '已写入字幕'
      searchDialog.value = false
      await load()
    }
  } catch (err) {
    searchError.value = '下载失败：' + (err && err.message ? err.message : err)
  } finally {
    searchDownloading.value = -1
  }
}

/**
 * 用户确认「季集不一致仍要下载」后强制下载。
 */
async function forceDownloadManual() {
  const row = conflictRow.value
  conflictDialog.value = false
  if (!row) return
  searchDownloading.value = row.index
  try {
    const data = await callPlugin('manual_download', 'POST', {
      session: searchSession.value,
      index: row.index,
      path: searchPath.value,
      season: searchIsTv.value ? searchSeason.value : 0,
      episode: searchIsTv.value ? searchEpisode.value : 0,
      force: true,
    })
    if (data && data.success === false) {
      searchError.value = data.message || '下载失败'
    } else {
      message.value = (data && data.message) || '已写入字幕'
      searchDialog.value = false
      await load()
    }
  } catch (err) {
    searchError.value = '下载失败：' + (err && err.message ? err.message : err)
  } finally {
    searchDownloading.value = -1
  }
}

/**
 * 读取 AI 翻译开关，决定 AI 按钮是否可用。
 */
async function loadAiFlag() {
  try {
    const data = await callPlugin('ai_status')
    aiEnabled.value = Boolean(data && data.enabled)
  } catch (err) {
    aiEnabled.value = false
  }
}

/**
 * 把某部影片加入下载队列并置顶（点左下 DL 触发）。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function prioritizeDownload(item) {
  if (!item || dlBusy.value) return
  dlBusy.value = item.key
  message.value = ''
  error.value = ''
  try {
    const data = await callPlugin('download_priority', 'POST', { key: item.key })
    message.value = (data && data.message) || '已加入下载队列并置顶'
    await load()
  } catch (err) {
    error.value = '加入下载队列失败：' + (err && err.message ? err.message : err)
  } finally {
    dlBusy.value = ''
  }
}

/**
 * 把某部影片加入 AI 翻译优先队列（点右下 AI 触发）。
 *
 * @param {object} item 海报卡片对应的作品
 */
async function prioritizeAi(item) {
  if (!item || aiQueueing.value) return
  aiQueueing.value = item.key
  message.value = ''
  error.value = ''
  try {
    const data = await callPlugin('ai_priority', 'POST', { key: item.key })
    message.value = (data && data.message) || '已加入 AI 翻译优先队列'
    await load()
  } catch (err) {
    error.value = '加入优先队列失败：' + (err && err.message ? err.message : err)
  } finally {
    aiQueueing.value = ''
  }
}

// 详情里的季次列表（升序；电影无季次时为空）
const detailSeasons = computed(() => {
  const set = new Set()
  const rows = (detail.value && detail.value.items) || []
  // 电影与剧集的 season 都是 0（电影固定 0、Specials 也是 0），
  // 所以先按记录里的 kind 判断：只有剧集才生成季标签，电影保持平铺
  const isTv = rows.some(row => row.kind === 'tv')
  if (!isTv) return []
  for (const row of rows) {
    const season = Number(row.season || 0)
    if (Number.isFinite(season) && season >= 0) set.add(season)
  }
  return Array.from(set).sort((a, b) => a - b)
})

// 按当前选定季过滤后的明细行
const detailRows = computed(() => {
  const rows = (detail.value && detail.value.items) || []
  if (detailSeason.value === 'all') return rows
  return rows.filter(row => Number(row.season || 0) === Number(detailSeason.value))
})

// 每季的集数，用于标签后缀展示
function seasonCount(season) {
  const rows = (detail.value && detail.value.items) || []
  return rows.filter(row => Number(row.season || 0) === Number(season)).length
}

// 是否显示分季标签：剧集（有季次）即使只有一季也显示「第 1 季 / 全部」；
// 电影没有季次，直接平铺文件列表
const showSeasonTabs = computed(() => detailSeasons.value.length > 0)

/**
 * 详情里「字幕来源」标签的文案。
 *
 * 「文件名」「内容检测」只是判定方式（外挂字幕靠文件名或读内容认出来的），
 * 不是用户关心的来源，直接隐藏；外挂数量另有「外挂 N」标签负责说明。
 *
 * @param {object} row 文件记录
 * @returns {string} 标签文案，空串表示不显示
 */
function sourceLabel(row) {
  const source = String((row && row.chinese_source) || '')
  if (!source) return ''
  if (source === '文件名' || source === '内容检测') return ''
  return source
}

// 「更新所选 / 更新本库」的进行状态
const rechecking = ref(false)

/**
 * 重查字幕：选中了影片就查所选，否则查当前媒体库范围内的作品。
 *
 * 会重新判定外挂、内封与硬字幕（硬字幕按设置里的「只扫描新入库」策略：
 * 已有结论且文件未变时复用，不会每次重抽帧）。
 *
 * @returns {Promise<void>}
 */
async function recheck() {
  if (rechecking.value) return
  const targets = selectedCount.value ? selectedItems.value : (items.value || [])
  if (!targets.length) {
    message.value = '当前范围内没有可重查的影片'
    return
  }
  const folders = targets.map((item) => item.key).filter(Boolean)
  if (!folders.length) {
    message.value = '这些影片没有可用的目录路径，无法重查'
    return
  }
  rechecking.value = true
  error.value = ''
  message.value = ''
  try {
    const data = await callPlugin('recheck', 'POST', { folders })
    const checked = (data && data.checked) || 0
    const missing = (data && data.missing) || 0
    message.value = data && data.message
      ? data.message
      : `已重查 ${checked} 个文件${missing ? `，仍有 ${missing} 个缺中字` : '，全部有中文字幕'}`
    await load()
  } catch (err) {
    error.value = '重查字幕失败：' + (err && err.message ? err.message : err)
  } finally {
    rechecking.value = false
  }
}

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / size.value)))
// 连续切换分类/翻页时只认最后一次请求的返回
let loadToken = 0
const selectedCount = computed(() => selected.value.length)
// 已勾选的作品（用于批量操作用判断各自按钮是否可用）
const selectedItems = computed(() => (items.value || []).filter((item) => selected.value.includes(item.key)))

async function load() {
  const token = ++loadToken
  loading.value = true
  error.value = ''
  try {
    const data = await getMedia({
      kind: kind.value,
      category: category.value || '',
      keyword: keyword.value || '',
      only_gaps: String(onlyGaps.value),
      page: String(page.value),
      size: String(size.value),
    })
    if (token !== loadToken) return
    items.value = (data && data.items) || []
    total.value = (data && data.total) || 0
    counts.value = (data && data.counts) || { movie: 0, tv: 0 }
    categories.value = (data && data.categories) || []
    const valid = new Set(items.value.map((item) => item.key))
    selected.value = selected.value.filter((key) => valid.has(key))
  } catch (err) {
    if (token !== loadToken) return
    error.value = '读取媒体库失败：' + (err && err.message ? err.message : err)
  } finally {
    if (token === loadToken) loading.value = false
  }
}

function switchKind(value) {
  if (kind.value === value) return
  kind.value = value
  category.value = ''
  page.value = 1
  detailKey.value = ''
  load()
}

function search() {
  page.value = 1
  load()
}

function changePage(next) {
  page.value = next
  load()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function toggle(item) {
  const index = selected.value.indexOf(item.key)
  if (index >= 0) selected.value.splice(index, 1)
  else selected.value.push(item.key)
}

function isSelected(item) {
  return selected.value.includes(item.key)
}

async function openDetail(item) {
  detailKey.value = item.key
  detailLoading.value = true
  detail.value = { items: [] }
  // 打开新作品时重置季次筛选，避免沿用上一部剧的季号
  detailSeason.value = 'all'
  try {
    const data = await getMediaDetail(item.key)
    detail.value = data || { items: [] }
  } catch (err) {
    message.value = '读取明细失败：' + (err && err.message ? err.message : err)
  } finally {
    detailLoading.value = false
  }
}

/**
 * 判断该文件是否存在可调轴的外挂字幕。
 *
 * 调轴只处理同目录的外挂字幕文件；只有内封字幕（或完全没有外挂字幕）时
 * 没有可改写的目标，按钮置灰并给出说明。
 *
 * @param {object} row 明细行
 * @returns {boolean} 存在外挂字幕时返回 true
 */
function hasExternalSubs(row) {
  return Boolean(row && Number(row.ext_subs) > 0)
}

/**
 * 对单个视频的外挂字幕做时间轴校正。
 *
 * @param {string} path 视频路径
 */
async function fixTimeline(path) {
  fixing.value = path
  try {
    const data = await callFixTimeline({ paths: [path] })
    const items = (data && data.items) || []
    if (!items.length) {
      message.value = '没有可调整的字幕'
    } else {
      const first = items[0]
      const detail = first.alignment || {}
      message.value = `${first.status}：${first.reason || ''}` +
        (detail.offset_seconds !== undefined ? `（偏移 ${detail.offset_seconds}s，置信度 ${detail.confidence}）` : '')
    }
  } catch (err) {
    message.value = '调轴失败：' + (err && err.message ? err.message : err)
  } finally {
    fixing.value = ''
  }
}

function closeDetail() {
  detailKey.value = ''
  detail.value = { items: [] }
}

async function fillSelected() {
  // 与海报上 DL 按钮语义一致：只处理「DL 可用」的作品（完整中字的自动跳过）
  const targets = selectedItems.value.filter((item) => item.dl_clickable)
  const skipped = selectedItems.value.length - targets.length
  if (!targets.length) {
    message.value = selectedItems.value.length
      ? '所选作品都已有中文字幕，无需下载（灰色 DL 已忽略）'
      : '请先勾选要补字幕的作品'
    return
  }
  dlBusy.value = '__batch__'
  message.value = ''
  error.value = ''
  try {
    // 逐部调用与 DL 按钮相同的接口，保证优先级、重试计数与单部点按完全一致
    let queued = 0
    let failed = 0
    for (const item of targets) {
      try {
        const data = await callPlugin('download_priority', 'POST', { key: item.key })
        if (data && data.success !== false) queued += 1
        else failed += 1
      } catch (err) {
        failed += 1
      }
    }
    message.value = `已加入下载队列并置顶 ${queued} 部`
      + (skipped ? `，忽略 ${skipped} 部已有字幕的` : '')
      + (failed ? `，${failed} 部提交失败` : '')
    await load()
  } catch (err) {
    error.value = '批量加入下载队列失败：' + (err && err.message ? err.message : err)
  } finally {
    dlBusy.value = ''
  }
}

async function aiSelected() {
  // 与海报上 AI 按钮语义一致：只处理「AI 可用」的作品（非中缺才可按）
  const targets = selectedItems.value.filter((item) => item.ai_clickable)
  const skipped = selectedItems.value.length - targets.length
  if (!targets.length) {
    message.value = selectedItems.value.length
      ? '所选作品都没有可翻译的非中文字幕（灰色 AI 已忽略）'
      : '请先勾选要处理的影片'
    return
  }
  aiQueueing.value = '__batch__'
  message.value = ''
  error.value = ''
  try {
    let queued = 0
    let failed = 0
    for (const item of targets) {
      try {
        const data = await callPlugin('ai_priority', 'POST', { key: item.key })
        if (data && data.success !== false) queued += 1
        else failed += 1
      } catch (err) {
        failed += 1
      }
    }
    message.value = `已加入 AI 翻译优先队列 ${queued} 部`
      + (skipped ? `，忽略 ${skipped} 部无可翻译字幕的` : '')
      + (failed ? `，${failed} 部提交失败` : '')
    await load()
  } catch (err) {
    error.value = '批量加入 AI 队列失败：' + (err && err.message ? err.message : err)
  } finally {
    aiQueueing.value = ''
  }
}

function fmtSize(bytes) {
  const value = Number(bytes || 0)
  return value ? (value / 1024 ** 3).toFixed(1) + ' GB' : ''
}

/**
 * 首次打开时让后端确认是否已有扫描数据，没有就后台补扫，并轮询到扫完为止。
 */
async function bootstrap() {
  try {
    await getBootstrap()
    for (let i = 0; i < 180; i += 1) {
      const overview = await getOverview()
      const running = Boolean((overview && overview.progress || {}).running)
      if (!running) break
      await new Promise((resolve) => window.setTimeout(resolve, 3000))
    }
    await load()
  } catch (err) {
    // 引导失败不影响页面主流程，错误在 load() 中呈现
  }
}

onMounted(async () => {
  await loadAiFlag()
  await load()
  // 只有整库确实没有数据时才触发引导扫描；此前用筛选后的 total 判断，
  // 翻到空页或筛选无结果时会误触发一次，白白多等十几秒
  const empty = !(counts.value.movie + counts.value.tv)
  if (empty && !error.value) await bootstrap()
})

watch(onlyGaps, () => {
  page.value = 1
  load()
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>媒体库</h2>
        <p>电影 {{ counts.movie }} 部 · 剧集 {{ counts.tv }} 部 · 当前 {{ total }} 项</p>
      </div>
      <div class="pane-actions">
        <div class="pane-actions__row">
        <v-btn variant="text" prepend-icon="mdi-refresh" @click="load">刷新</v-btn>
        <v-btn variant="tonal" color="primary" prepend-icon="mdi-sync"
               :loading="rechecking"
               :title="selectedCount
                 ? '重查所选影片的字幕：外挂、内封、硬字幕全部重新判定，结果直接写回媒体库'
                 : '重查当前媒体库范围（按当前电影/剧集、分类、搜索与「只看缺中字」筛选）的字幕：外挂、内封、硬字幕全部重新判定'"
               @click="recheck">
          {{ selectedCount ? `更新所选` : '更新本库' }}
        </v-btn>
        </div>
        <div class="pane-actions__row">
        <v-btn color="success" variant="tonal" prepend-icon="mdi-download"
               :disabled="!selectedCount"
               :loading="dlBusy === '__batch__'"
               :title="'批量加入下载队列并置顶（与海报左下角 DL 按钮一致）；已勾选中灰色 DL 的作品会自动忽略'"
               @click="fillSelected">
          补齐{{ selectedCount ? `(${selectedCount})` : '' }}
        </v-btn>
        <v-btn color="primary" variant="tonal" prepend-icon="mdi-robot-outline"
               :disabled="!selectedCount || !aiEnabled"
               :loading="aiQueueing === '__batch__'"
               :title="!aiEnabled
                 ? '未启用 AI 翻译'
                 : '批量加入 AI 翻译优先队列（与海报右下角 AI 按钮一致）；已勾选中灰色 AI 的作品会自动忽略'"
               @click="aiSelected">
          AI 翻译{{ selectedCount ? `(${selectedCount})` : '' }}
        </v-btn>
        </div>
      </div>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" density="compact">{{ error }}</v-alert>
    <v-alert v-if="message" type="info" variant="tonal" density="compact" closable @click:close="message = ''">{{ message }}</v-alert>

    <div class="media-toolbar">
      <div class="segmented">
        <button type="button" :class="{ active: kind === 'movie' }" @click="switchKind('movie')">
          <v-icon icon="mdi-movie-open-outline" size="18" /> 电影
          <span class="seg-count">{{ counts.movie }}</span>
        </button>
        <button type="button" :class="{ active: kind === 'tv' }" @click="switchKind('tv')">
          <v-icon icon="mdi-television-classic" size="18" /> 剧集
          <span class="seg-count">{{ counts.tv }}</span>
        </button>
      </div>
      <v-select v-model="category" :items="[{ name: '全部分类', count: '' }, ...categories]" item-title="name"
                item-value="name" density="compact" variant="outlined" hide-details class="cat-select"
                @update:model-value="(value) => { category = value === '全部分类' ? '' : value; search() }" />
      <v-text-field v-model="keyword" density="compact" variant="outlined" hide-details placeholder="搜索标题"
                    prepend-inner-icon="mdi-magnify" class="search-field" @keyup.enter="search" />
      <v-checkbox v-model="onlyGaps" label="只看缺中字" density="compact" hide-details />
      <div class="spacer" />
      <div class="pager">
        <v-btn icon="mdi-chevron-left" size="small" variant="text" :disabled="page <= 1" @click="changePage(page - 1)" />
        <span class="page-text">{{ page }} / {{ pageCount }}</span>
        <v-btn icon="mdi-chevron-right" size="small" variant="text" :disabled="page >= pageCount" @click="changePage(page + 1)" />
      </div>
    </div>

    <div v-if="loading" class="skeleton-grid">
      <div v-for="n in 12" :key="n" class="poster-skeleton" />
    </div>
    <div v-else-if="!items.length" class="empty-state">
      <v-icon icon="mdi-movie-off-outline" size="48" />
      <div>没有数据{{ onlyGaps ? '（当前筛选下没有缺中文字幕的条目）' : '（先在「总览」执行一次扫描）' }}</div>
    </div>

    <div v-else class="poster-grid">
      <article
        v-for="item in items"
        :key="item.key"
        class="poster-card"
        :class="{ selected: isSelected(item), gap: item.gaps > 0 }"
      >
        <button type="button" class="poster-frame" @click="openDetail(item)">
          <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" loading="lazy" />
          <div v-else class="poster-placeholder">
            <v-icon icon="mdi-movie-open" size="34" />
            <span>{{ item.title }}</span>
          </div>
          <!-- 状态徽标：完整中字(绿) / 完整AI(黄) / 非中缺X(橙) / 无字缺X(红) -->
          <span class="poster-badge state" :class="'state-' + (item.sub_state || 'mixed')">
            {{ item.sub_label || ('缺 ' + (item.gaps || 0)) }}
          </span>
          <!-- 左下 DL：完整中字时置灰，其余可点，一键加入下载队列并置顶 -->
          <span class="poster-corner dl" :class="{ on: item.dl_clickable, busy: dlBusy === item.key }"
                :title="item.dl_clickable ? '立即加入下载队列并置顶（达到单条重试上限后停止）' : '已有中文字幕，无需下载'"
                @click.stop="item.dl_clickable ? prioritizeDownload(item) : null">
            DL
          </span>
          <!-- 中间放大镜：检索所有启用来源的字幕，让用户挑一条下载（不扣每日额度） -->
          <span class="poster-corner search on" :class="{ busy: searchBusy === item.key }"
                title="手动检索字幕：在全部启用的来源里搜索，列出结果由你选择下载（不消耗每日下载额度）"
                @click.stop="openManualSearch(item)">
            <v-icon size="14">mdi-magnify</v-icon>
          </span>
          <!-- 右下 AI：只有「非中缺」且已开启 AI 翻译时可按，加入 AI 翻译优先队列 -->
          <span class="poster-corner ai" :class="{ on: item.ai_clickable && aiEnabled, busy: aiQueueing === item.key }"
                :title="!aiEnabled
                  ? '未启用 AI 翻译'
                  : (item.ai_clickable ? '把该影片的非中文字幕交给 AI 翻译，并置顶处理' : '没有可翻译的非中文字幕')"
                @click.stop="item.ai_clickable && aiEnabled ? prioritizeAi(item) : null">
            AI
          </span>
          <span class="poster-check" :class="{ on: isSelected(item) }" @click.stop="toggle(item)">
            <v-icon size="16">{{ isSelected(item) ? 'mdi-check' : '' }}</v-icon>
          </span>
        </button>
        <div class="poster-meta">
          <div class="poster-title" :title="item.title">{{ item.title }}</div>
          <div class="poster-sub">
            <span>{{ item.year || '—' }}</span>
            <span v-if="kind === 'tv'">· {{ item.episode_count }} 集</span>
            <span v-if="kind === 'tv' && item.specials_count">· 特典 {{ item.specials_count }}</span>
            <span v-else-if="kind !== 'tv'">· {{ item.count }} 个文件</span>
          </div>
          <div class="poster-actions">
            <span class="cat-tag">{{ item.category }}</span>
          </div>
        </div>
      </article>
    </div>

    <!-- 手动检索：列出全部来源的候选，由用户挑一条下载 -->
    <v-dialog v-model="searchDialog" max-width="900" scrollable>
      <v-card>
        <v-card-title class="detail-title">
          检索字幕 · {{ searchTitle }}
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" @click="searchDialog = false" />
        </v-card-title>
        <v-card-text>
          <div class="cell-hint mb-2">
            在全部已启用来源中检索，不消耗每日下载额度；选定后下载会正常计入该来源手动下载额度。
          </div>
          <!-- 剧集可按季/集检索：搜索词会带上季号，结果里也会标出哪条对得上本集 -->
          <!-- 剧集：季/集下拉只列本剧在库里实际存在的项，选「全部」则按整季/整剧检索 -->
          <div v-if="searchIsTv" class="season-picker mb-2">
            <span class="season-picker__label">检索目标</span>
            <v-select
              :model-value="searchSeason"
              :items="[{ title: '全部季', value: -1 }].concat(seasonOptions.map(s => ({ title: s.label, value: Number(s.season) })))"
              item-title="title" item-value="value" density="compact" variant="outlined" hide-details
              class="season-input" @update:model-value="onSeasonChange" />
            <v-select
              :model-value="searchEpisode"
              :items="episodeOptions"
              item-title="title" item-value="value" density="compact" variant="outlined" hide-details
              class="season-input" @update:model-value="onEpisodeChange" />
            <v-btn size="small" color="primary" variant="flat" prepend-icon="mdi-magnify"
                   :loading="searchLoading" @click="researchWithSeason">开始搜索</v-btn>
          </div>
          <!-- 电影没有季集可选，但同样需要一个明确的「开始搜索」按钮，
               否则弹窗里只剩一句剧集提示，看起来像搞串了 -->
          <div v-else class="search-start-row mb-2">
            <v-btn color="primary" variant="flat" prepend-icon="mdi-magnify"
                   :loading="searchLoading" @click="researchWithSeason">开始搜索</v-btn>
            <span class="cell-hint">按片名在全部已启用来源中检索</span>
          </div>
          <div v-if="searchLoading" class="empty">
            正在检索全部来源…已等待 {{ searchElapsed }} 秒（通常 20–60 秒）
          </div>
          <div v-else-if="!searchStarted" class="empty">
            {{ searchIsTv
              ? '选择季/集后点「开始搜索」；选「全部季 / 全部集」则按整部剧检索。'
              : '点「开始搜索」按片名检索该电影的字幕。' }}
          </div>
          <template v-else>
            <v-alert v-if="searchPartial" type="warning" variant="tonal" density="compact" class="mb-2">
              检索未在时限内全部返回，下面是已完成来源的结果；可以再点一次放大镜重试。
            </v-alert>
            <v-alert v-if="searchError" type="error" variant="tonal" density="compact" class="mb-2">
              {{ searchError }}
            </v-alert>
            <div v-if="searchProviders.length" class="search-providers mb-2">
              <span v-for="p in searchProviders" :key="p.provider" class="provider-chip"
                    :class="{ bad: !p.ok }">
                {{ p.provider }}：{{ p.ok ? (p.count + ' 条') : (p.reason || '失败') }}
              </span>
            </div>
            <div v-if="searchDropped" class="cell-hint mb-1">
              已自动过滤 {{ searchDropped }} 条与《{{ searchTitle }}》无关的候选
            </div>
            <div v-if="!searchItems.length" class="empty">没有检索到任何字幕</div>
            <div v-else class="search-table-wrap">
              <table class="search-table">
                <thead>
                  <tr>
                    <th class="st-idx">＃</th>
                    <th class="st-title">字幕名</th>
                    <th class="st-provider">来源</th>
                    <th class="st-lang">语言</th>
                    <th class="st-format">格式</th>
                    <th class="st-ep">季集</th>
                    <th class="st-action">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in searchItems" :key="row.index">
                    <td class="st-idx text-caption">{{ row.index + 1 }}</td>
                    <td class="st-title">
                      <div class="st-title__name" :title="row.title">{{ row.title }}</div>
                      <div class="text-caption text-medium-emphasis" :title="row.file_name">
                        {{ row.file_name || row.site_name || '—' }}
                      </div>
                    </td>
                    <td class="st-provider text-caption" data-label="来源">{{ row.provider }}</td>
                    <td class="st-lang text-caption" data-label="语言">{{ row.language || row.bucket || '—' }}</td>
                    <td class="st-format text-caption" data-label="格式">{{ row.format }}</td>
                    <td class="st-ep">
                      <v-chip v-if="row.episode_match" size="x-small" color="success" variant="flat">本集</v-chip>
                      <v-chip v-else-if="row.episode_conflict" size="x-small" color="warning" variant="flat">别的季集</v-chip>
                      <span v-else class="text-caption text-medium-emphasis">—</span>
                    </td>
                    <td class="st-action">
                      <v-btn size="x-small" variant="tonal" color="primary"
                             :loading="searchDownloading === row.index"
                             @click="downloadManual(row)">下载</v-btn>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="searchDialog = false">关闭</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- 季集不一致的二次确认 -->
    <v-dialog v-model="conflictDialog" max-width="480">
      <v-card>
        <v-card-title class="detail-title">
          该字幕可能属于别的季/集
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" @click="conflictDialog = false" />
        </v-card-title>
        <v-card-text>
          <v-alert type="warning" variant="tonal" density="compact" class="mb-2">
            {{ conflictMessage }}
          </v-alert>
          <div class="cell-hint">
            目标：S{{ String(searchSeason).padStart(2, '0') }}E{{ String(searchEpisode).padStart(2, '0') }}<br />
            候选：{{ conflictRow && conflictRow.title }}
          </div>
          <div class="cell-hint mt-2">
            继续下载会用这份字幕命名成当前集，可能导致内容与画面不对应。确认无误后再继续。
          </div>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="conflictDialog = false">取消</v-btn>
          <v-btn color="warning" variant="flat" @click="forceDownloadManual">仍然下载</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- 详情：单个影视的文件/剧集明细 -->
    <v-dialog :model-value="Boolean(detailKey)" max-width="720" scrollable @update:model-value="(v) => !v && closeDetail()">
      <v-card>
        <v-card-title class="detail-title">
          文件明细
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" @click="closeDetail" />
        </v-card-title>
        <v-card-text class="detail-body">
          <div v-if="detailLoading" class="loading">加载中…</div>
          <VTabs
            v-if="!detailLoading && showSeasonTabs"
            v-model="detailSeason"
            density="compact"
            class="detail-season-tabs"
          >
            <VTab v-for="season in detailSeasons" :key="season" :value="season">
              {{ season === 0 ? '第 0 季（特别篇）' : `第 ${season} 季` }}
              <span class="tab-count">{{ seasonCount(season) }}</span>
            </VTab>
            <VTab value="all">全部（{{ (detail.items || []).length }}）</VTab>
          </VTabs>
          <table v-if="!detailLoading" class="detail-table">
            <thead>
              <tr><th>文件</th><th>季集</th><th>字幕</th><th>尝试</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="row in detailRows" :key="row.path">
                <td>
                  <div class="cell-title">{{ row.name }}</div>
                  <div class="cell-sub">{{ fmtSize(row.size) }}</div>
                </td>
                <td>{{ row.kind === 'tv'
                  ? 'S' + String(row.season || 0).padStart(2, '0') + (row.episode ? 'E' + String(row.episode).padStart(2, '0') : '')
                  : '—' }}</td>
                <td>
                  <span class="tag" :class="row.has_chinese ? 'ok' : 'warn'">{{ row.has_chinese ? '有中字' : '缺中字' }}</span>
                  <!-- 来源只显示一次。字幕文件名的判定依据不显示：那是内部实现细节，
                       对用户没意义，只保留「内封字幕 / 内封图形字幕 / 硬字幕 / 中文原生」等真正的来源 -->
                  <span v-if="row.embedded_chinese && !row.chinese_source" class="tag"> 内封字幕</span>
                  <span v-else-if="sourceLabel(row)" class="tag"> {{ sourceLabel(row) }}</span>
                  <!-- 硬字幕是画面自带属性，与外挂字幕可以并存，所以单独显示 -->
                  <span v-if="row.has_hardsub && row.chinese_source !== '硬字幕'" class="tag"> 硬字幕</span>
                  <span v-if="Number(row.ext_subs) > 0" class="tag"> 外挂 {{ row.ext_subs }}</span>
                </td>
                <td>{{ row.attempts || 0 }}</td>
                <td>
                  <v-btn size="x-small" variant="tonal" :loading="fixing === row.path"
                         :disabled="!hasExternalSubs(row)"
                         @click="fixTimeline(row.path)">
                    调轴
                  </v-btn>
                  <div v-if="!hasExternalSubs(row)" class="cell-sub">
                    {{ row.has_hardsub ? '仅硬封字幕，调轴不适用' : '仅内封字幕，调轴不适用' }}
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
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
.pane-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; min-inline-size: 0; }
.pane-actions__row { display: flex; gap: 8px; min-inline-size: 0; }
.pane-actions .v-btn { flex: 0 0 auto; }
/* 手机等窄屏：分成两行，每行两个按钮等宽铺满，四个按钮一眼可见 */
@media (max-width: 600px) {
  .pane-actions { inline-size: 100%; flex-direction: column; gap: 6px; }
  .pane-actions__row { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .pane-actions__row .v-btn { inline-size: 100%; white-space: nowrap; }
}
.media-toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.segmented { display: inline-flex; padding: 3px; border-radius: 10px; background: rgba(var(--v-theme-on-surface), 0.06); }
.segmented button {
  display: inline-flex; align-items: center; gap: 6px; padding: 6px 14px; border: 0; border-radius: 8px;
  background: transparent; color: inherit; font: inherit; cursor: pointer;
}
.segmented button.active { background: rgb(var(--v-theme-surface)); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.18); font-weight: 600; }
.seg-count { font-size: 11px; opacity: 0.7; }
.cat-select { max-inline-size: 170px; }
.search-field { max-inline-size: 220px; }
.spacer { flex: 1; }
.pager { display: flex; align-items: center; gap: 4px; }
.page-text { font-size: 12px; opacity: 0.7; min-inline-size: 56px; text-align: center; }
.poster-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-card { display: flex; flex-direction: column; gap: 6px; }
.poster-frame {
  position: relative; display: block; inline-size: 100%; aspect-ratio: 2 / 3; padding: 0; border: 0;
  border-radius: 10px; overflow: hidden; background: rgba(var(--v-theme-on-surface), 0.08); cursor: pointer;
}
.poster-frame img { inline-size: 100%; block-size: 100%; object-fit: cover; display: block; }
.poster-card.gap .poster-frame { outline: 2px solid rgba(var(--v-theme-warning), 0.55); outline-offset: -2px; }
.poster-card.selected .poster-frame { outline: 3px solid rgb(var(--v-theme-primary)); outline-offset: -3px; }
.poster-placeholder {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
  block-size: 100%; padding: 10px; text-align: center; font-size: 11px; opacity: 0.75;
}
.poster-badge {
  position: absolute; inset-block-start: 8px; inset-inline-start: 8px; padding: 1px 8px; border-radius: 9px;
  font-size: 11px; line-height: 18px; backdrop-filter: blur(4px);
}
.poster-badge.gap { background: rgba(var(--v-theme-warning), 0.9); color: rgb(var(--v-theme-on-warning)); }
.poster-badge.ok { background: rgba(var(--v-theme-success), 0.85); color: rgb(var(--v-theme-on-success)); }
/* 状态徽标：完整中字(绿) / 完整AI(黄) / 非中缺(橙) / 无字缺(红) */
.poster-badge.state { font-weight: 600; }
.poster-badge.state-complete { background: rgba(46, 160, 67, 0.92); color: #fff; }
.poster-badge.state-full_ai { background: rgba(230, 180, 30, 0.95); color: #3a2c00; }
.poster-badge.state-non_ch { background: rgba(240, 140, 20, 0.95); color: #fff; }
.poster-badge.state-no_sub { background: rgba(215, 55, 55, 0.95); color: #fff; }
.poster-badge.state-mixed { background: rgba(96, 116, 132, 0.92); color: #fff; }
/* 已齐全时按中字来源区分颜色，一眼能看出外挂 / 内封 / 硬字幕 / 原生 / AI */
.poster-badge.state-sub { background: rgba(52, 108, 176, 0.92); color: #fff; }
.poster-badge.state-embedded { background: rgba(32, 148, 160, 0.95); color: #fff; }
.poster-badge.state-hardsub { background: rgba(72, 128, 96, 0.92); color: #fff; }
.poster-badge.state-native { background: rgba(122, 104, 88, 0.92); color: #fff; }
.poster-badge.state-ai { background: rgba(230, 180, 30, 0.95); color: #3a2c00; }
.poster-badge.state-partial { background: rgba(235, 120, 40, 0.95); color: #fff; }

/* 左右下方对称的操作按钮：DL（左）与 AI（右） */
.poster-corner {
  position: absolute; inset-block-end: 8px; z-index: 2;
  inline-size: 34px; block-size: 24px; display: grid; place-items: center;
  border-radius: 6px; font-size: 11px; font-weight: 700; letter-spacing: 0.5px;
  user-select: none; cursor: pointer; transition: all 0.15s ease;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
}
.poster-corner.dl { inset-inline-start: 8px; }
.poster-corner.ai { inset-inline-end: 8px; }
/* 放大镜放在 DL 与 AI 正中间，三者等距 */
.poster-corner.search {
  inset-inline: 0; margin-inline: auto;
  inline-size: 26px; block-size: 26px; border-radius: 50%;
}
/* 可按动：绿色 */
.poster-corner.on { background: rgba(46, 160, 67, 0.95); color: #fff; }
.poster-corner.on:hover { background: rgba(36, 140, 56, 1); }
/* 不可按动：灰色 */
.poster-corner:not(.on) { background: rgba(130, 130, 130, 0.55); color: rgba(255, 255, 255, 0.85); cursor: not-allowed; }
.poster-corner.busy { opacity: 0.6; }
/* 手动检索弹窗里的来源状态标签 */
.search-providers { display: flex; flex-wrap: wrap; gap: 6px; }
.provider-chip {
  font-size: 11px; padding: 2px 8px; border-radius: 10px;
  background: rgba(var(--v-theme-success), 0.14); color: rgb(var(--v-theme-success));
}
.provider-chip.bad { background: rgba(var(--v-theme-on-surface), 0.08); color: rgba(var(--v-theme-on-surface), 0.6); }
/* 检索结果表格：固定布局 + 固定列宽，避免长片名把「操作」列挤出弹窗 */
.search-table-wrap { overflow-x: auto; }
.search-table {
  inline-size: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 12px;
}
.search-table th {
  text-align: start;
  font-weight: 600;
  padding: 6px 8px;
  border-block-end: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  white-space: nowrap;
}
.search-table td {
  padding: 6px 8px;
  border-block-end: 1px solid rgba(var(--v-theme-on-surface), 0.06);
  vertical-align: top;
}
.search-table .st-idx { inline-size: 38px; text-align: center; }
.search-table .st-title { inline-size: auto; min-inline-size: 0; }
.search-table .st-provider { inline-size: 84px; }
.search-table .st-lang { inline-size: 52px; }
.search-table .st-format { inline-size: 58px; }
.search-table .st-ep { inline-size: 68px; white-space: nowrap; }
.season-picker { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
/* 电影的检索行：一个按钮 + 一句说明 */
.search-start-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.season-picker__label { font-size: 12px; opacity: 0.75; }
.season-input { inline-size: 84px; }
.search-table .st-action { inline-size: 72px; text-align: end; white-space: nowrap; }
/* 长标题最多两行，超出省略，并用 title 提示全文 */
.st-title__name {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.poster-check {
  position: absolute; inset-block-start: 8px; inset-inline-end: 8px; inline-size: 22px; block-size: 22px;
  display: grid; place-items: center; border-radius: 50%; border: 1px solid rgba(255, 255, 255, 0.7);
  background: rgba(0, 0, 0, 0.35); color: #fff;
}
.poster-check.on { background: rgb(var(--v-theme-primary)); border-color: rgb(var(--v-theme-primary)); }
.poster-title { font-size: 13px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.poster-sub { font-size: 11px; opacity: 0.65; }
.poster-actions { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.cat-tag { font-size: 10px; padding: 1px 7px; border-radius: 9px; background: rgba(var(--v-theme-on-surface), 0.1); opacity: 0.85; }
.skeleton-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 14px; }
.poster-skeleton { aspect-ratio: 2 / 3; border-radius: 10px; background: rgba(var(--v-theme-on-surface), 0.08); animation: pulse 1.4s ease-in-out infinite; }
@keyframes pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 0.9; } }
.empty-state { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 48px; opacity: 0.65; font-size: 13px; }
.detail-title { display: flex; align-items: center; font-size: 15px; }
.detail-body { padding-block-start: 0; }
.detail-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.detail-table th { text-align: start; font-size: 12px; padding: 8px; border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.detail-table td { padding: 8px; border-bottom: 1px solid rgba(var(--v-border-color), calc(var(--v-border-opacity) * 0.5)); }

/* 剧集详情的分季标签 */
.detail-season-tabs { margin-block-end: 8px; }
.detail-season-tabs .tab-count {
  margin-inline-start: 4px;
  font-size: 11px;
  opacity: 0.6;
}
.cell-title { font-weight: 500; }
.cell-sub { font-size: 11px; opacity: 0.6; }
.tag { font-size: 11px; padding: 1px 8px; border-radius: 10px; background: rgba(var(--v-theme-on-surface), 0.1); }
.tag.ok { background: rgba(var(--v-theme-success), 0.16); color: rgb(var(--v-theme-success)); }
.tag.warn { background: rgba(var(--v-theme-warning), 0.16); color: rgb(var(--v-theme-warning)); }
.loading { padding: 24px; opacity: 0.6; }
@media (max-width: 699px) {
  .poster-grid, .skeleton-grid { grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; }
  .search-field, .cat-select { max-inline-size: none; flex: 1 1 140px; }
  /* 手机端：检索结果改成卡片式，避免固定列宽把字幕名压成一列字 */
  .search-table-wrap { overflow-x: visible; }
  .search-table thead { display: none; }
  .search-table,
  .search-table tbody,
  .search-table tr,
  .search-table td { display: block; inline-size: auto; }
  .search-table tr {
    border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
    border-radius: 8px;
    padding: 8px 10px;
    margin-block-end: 8px;
  }
  .search-table td {
    border: none;
    padding: 2px 0;
    text-align: start;
  }
  .search-table .st-idx {
    font-weight: 600;
    inline-size: auto;
    text-align: start;
  }
  .search-table .st-title { min-inline-size: 0; }
  .st-title__name { -webkit-line-clamp: unset; overflow: visible; }
  /* 来源/语言/格式排成一行，用标签说明 */
  .search-table .st-provider,
  .search-table .st-lang,
  .search-table .st-format {
    display: inline-block;
    inline-size: auto;
    margin-inline-end: 10px;
  }
  .search-table .st-provider::before,
  .search-table .st-lang::before,
  .search-table .st-format::before {
    content: attr(data-label) '：';
    opacity: 0.6;
  }
  .search-table .st-ep { inline-size: auto; }
  .search-table .st-action {
    inline-size: auto;
    text-align: start;
    margin-block-start: 4px;
  }
  .season-picker { flex-wrap: wrap; }
  .season-picker .season-input { flex: 1 1 44%; inline-size: auto; }
  .season-picker .v-btn { flex: 1 1 100%; }
}
</style>
