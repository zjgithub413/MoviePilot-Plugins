<script setup>
/**
 * 总览：扫描与补齐统计、当前任务、来源用量、最近记录。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { getBootstrap, getOverview, startScan, stopTask } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})
const emit = defineEmits(['refresh'])

const loading = ref(true)
const error = ref('')
const message = ref('')
const overview = ref({})
const refreshing = ref(false)
let timer = null

/**
 * 统一取错误文案：Safari 抛出的不一定是 Error 实例，err.message 可能是 undefined。
 *
 * @param {any} err 错误
 * @returns {string} 文案
 */
function errorText(err) {
  if (!err) return '未知错误'
  if (typeof err === 'string') return err
  return String(err.message || err.reason || err.name || err)
}

const progress = computed(() => overview.value.progress || {})
const running = computed(() => Boolean(progress.value.running))
// 正在遍历目录、还没拿到文件总数时为「收集文件」阶段，此时进度条走不确定态动画
const collecting = computed(() => running.value && !Number((progress.value || {}).total))
const percent = computed(() => {
  const p = progress.value || {}
  if (!p.total) return 0
  return Math.min(100, Math.round(((p.done || p.scanned || 0) / p.total) * 100))
})
// 进度条文案：收集阶段与扫描阶段分开表述，避免出现 0/0
const progressLabel = computed(() => {
  const p = progress.value || {}
  const action = p.kind === 'fill'
    ? '补齐中'
    : '全盘扫描中'
  if (!p.total) return `${action} · 正在收集文件…`
  const done = p.done || p.scanned || 0
  return `${action} · 已处理 ${done} / ${p.total}`
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    overview.value = (await getOverview()) || {}
    emit('refresh')
  } catch (err) {
    error.value = '读取总览失败：' + errorText(err)
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

async function doScan(mode = 'full') {
  message.value = ''
  try {
    const data = await startScan('', mode)
    message.value = (data && data.message) || '扫描已开始'
    startPolling()
  } catch (err) {
    message.value = '启动扫描失败：' + errorText(err)
  }
}

// 停止当前扫描或补齐：后端只是置停止标志，正在处理的文件会走完当前一步
const stopping = ref(false)
async function doStop() {
  message.value = ''
  stopping.value = true
  try {
    const data = await stopTask()
    message.value = (data && data.message) || '已请求停止'
    // 停止后继续轮询一次，让界面状态跟上（后端把进度标记为已停止）
    window.setTimeout(load, 1200)
  } catch (err) {
    message.value = '停止失败：' + errorText(err)
  } finally {
    stopping.value = false
  }
}


function startPolling() {
  if (timer) return
  timer = window.setInterval(async () => {
    await load()
    if (!running.value) {
      window.clearInterval(timer)
      timer = null
    }
  }, 4000)
}

function fmtTime(value) {
  return value ? String(value).replace('T', ' ') : '—'
}


onMounted(async () => {
  await load()
  if (!overview.value.total) {
    // 首次打开且还没有扫描数据：让后端后台补扫一次，再轮询结果
    try {
      await getBootstrap()
      startPolling()
    } catch (err) {
      // 引导失败不影响已渲染的数据
    }
  } else if (running.value) {
    startPolling()
  }
})
onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>总览</h2>
        <p>扫描结果、补齐进度与来源用量</p>
      </div>
      <div class="pane-actions">
        <v-btn variant="text" prepend-icon="mdi-refresh" :loading="refreshing" @click="refreshing = true; load()">刷新</v-btn>
        <v-btn color="primary" variant="tonal" prepend-icon="mdi-magnify-scan" :disabled="running"
               @click="doScan('full')">全盘扫描</v-btn>
        <v-btn color="error" variant="tonal" prepend-icon="mdi-stop-circle-outline"
               :disabled="!running" :loading="stopping" @click="doStop()">停止扫描</v-btn>

      </div>
    </div>

    <v-card variant="flat" class="block">
      <v-card-title class="block-title">当前任务</v-card-title>
      <v-card-text>
        <div v-if="running" class="progress-row">
          <div class="progress-head">
            <span class="progress-label">{{ progressLabel }}</span>
            <span v-if="!collecting" class="progress-percent">{{ percent }}%</span>
          </div>
          <v-progress-linear :model-value="collecting ? 0 : percent" :indeterminate="collecting"
                             height="10" rounded color="primary" bg-color="surface-variant" />
          <div v-if="!collecting && progress.current" class="progress-text">{{ progress.current }}</div>
        </div>
        <!-- 上次任务异常中断：显式报错，不能再显示「已完成 100%」，否则会误判成正常结束 -->
        <div v-else-if="progress.error" class="progress-row">
          <div class="progress-head">
            <span class="progress-label">
              上次{{ progress.kind === 'fill' ? '补齐' : '扫描' }}失败
            </span>
            <span class="progress-percent" style="color: rgb(var(--v-theme-error))">中断</span>
          </div>
          <v-progress-linear :model-value="0" height="10" rounded color="error" />
          <div class="progress-text">
            {{ progress.error }}
          </div>
          <div class="progress-text">
            共处理 {{ progress.total || progress.scanned || 0 }} 个 · 结束于 {{ fmtTime(progress.finished_at) }}
          </div>
        </div>
        <div v-else-if="progress.finished_at" class="progress-row">
          <div class="progress-head">
            <span class="progress-label">
              上次{{ progress.kind === 'fill' ? '补齐' : '全盘扫描' }}已完成
            </span>
            <span class="progress-percent">100%</span>
          </div>
          <v-progress-linear :model-value="100" height="10" rounded color="success" />
          <div class="progress-text">
            共处理 {{ progress.total || progress.scanned || 0 }} 个 · 结束于 {{ fmtTime(progress.finished_at) }}
          </div>
        </div>
        <div v-else class="idle">空闲中。启用后按设定周期自动扫描；补齐受下载周期与每日自动上限约束。</div>
      </v-card-text>
    </v-card>

    <v-alert v-if="error" type="error" variant="tonal" density="compact" class="mb-3">{{ error }}</v-alert>
    <v-alert v-if="message" type="info" variant="tonal" density="compact" class="mb-3">{{ message }}</v-alert>
    <v-alert v-if="overview.enabled === false" type="warning" variant="tonal" density="compact" class="mb-3">
      插件未启用：请在「设置」里打开“启用插件”后保存。
    </v-alert>

    <div class="stat-card wide">
      <div class="stat-label">最近扫描</div>
      <div class="stat-value small">{{ fmtTime((overview.meta || {}).last_scan_at) }}</div>
      <div class="stat-hint">最近补齐：{{ fmtTime((overview.meta || {}).last_fill_at) }}</div>
    </div>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="stat-split">已扫描电影 <span class="stat-num">{{ overview.total_movies || 0 }}</span> 部</div>
        <div class="stat-split">已扫描剧集 <span class="stat-num">{{ overview.total_episodes || 0 }}</span> 集</div>
      </div>
      <div class="stat-card">
        <div class="stat-split">缺中文字幕电影 <span class="stat-num warn">{{ overview.gap_movies || 0 }}</span> 部</div>
        <div class="stat-split">缺中文字幕剧集 <span class="stat-num warn">{{ overview.gap_episodes || 0 }}</span> 集</div>
      </div>
      <div class="stat-card">
        <div class="stat-split">已满足电影 <span class="stat-num ok">{{ overview.ok_movies || 0 }}</span> 部</div>
        <div class="stat-split">已满足剧集 <span class="stat-num ok">{{ overview.ok_episodes || 0 }}</span> 集</div>
      </div>
    </div>

    <div class="two-col">
      <v-card variant="flat" class="block">
        <v-card-title class="block-title">字幕来源用量（今日）</v-card-title>
        <v-card-text>
          <div v-if="!(overview.providers || []).length" class="idle">尚未配置</div>
          <div v-for="row in overview.providers || []" :key="row.id" class="source-row">
            <span class="source-name">{{ row.id }}</span>
            <span v-if="!row.enabled" class="tag off">未启用</span>
            <template v-else>
              <span class="tag">{{ row.used }}{{ row.daily_limit >= 0 ? ' / ' + row.daily_limit : ' / 不限' }}</span>
              <span v-if="row.over_limit" class="tag danger">已到上限</span>
              <span v-if="row.failures" class="tag warn">失败 {{ row.failures }}</span>
            </template>
          </div>
        </v-card-text>
      </v-card>
    </div>

    <v-card variant="flat" class="block">
      <v-card-title class="block-title">最近记录</v-card-title>
      <v-card-text>
        <div v-if="!(overview.history || []).length" class="idle">暂无记录</div>
        <div v-for="(item, index) in overview.history || []" :key="index" class="history-row">
          <span class="history-time">{{ fmtTime(item.at) }}</span>
          <span class="history-title">{{ item.title || item.video }}</span>
          <span class="tag" :class="{ ok: item.written, warn: !item.written }">{{ item.status }}</span>
          <span class="history-reason">{{ item.provider }} {{ item.reason }}</span>
        </div>
      </v-card-text>
    </v-card>
  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.05rem; font-weight: 600; }
.pane-head p { margin: 2px 0 0; font-size: 0.75rem; opacity: 0.7; }
.pane-actions { display: flex; gap: 8px; flex-wrap: nowrap; align-items: center; }
/* 窄屏把三个按钮压成等分格子，保证「全盘扫描 / 停止扫描」始终同一行 */
@media (max-width: 699px) {
  .pane-head { align-items: stretch; }
  .pane-actions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); inline-size: 100%; }
  .pane-actions .v-btn { min-inline-size: 0; padding-inline: 4px; font-size: 12px; }
  .pane-actions .v-btn .v-icon { margin-inline-end: 4px; }
}
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
.stat-card { border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 10px; padding: 12px 14px; }
.stat-label { font-size: 12px; opacity: 0.7; }
.stat-value { font-size: 26px; font-weight: 600; line-height: 1.3; }
.stat-value.small { font-size: 15px; }
.stat-value.warn { color: rgb(var(--v-theme-warning)); }
.stat-value.ok { color: rgb(var(--v-theme-success)); }
.stat-hint { font-size: 11px; opacity: 0.6; }
.block { border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); border-radius: 10px; }
.block-title { font-size: 13px; font-weight: 600; padding: 10px 14px 0; }
.two-col:has(> :only-child) { grid-template-columns: 1fr; }
.two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; }
.progress-row { display: flex; flex-direction: column; gap: 6px; }
.stat-split {
  font-size: 15px;
  line-height: 1.9;
  color: rgba(var(--v-theme-on-surface), 0.82);
  white-space: nowrap;
}
.stat-card.wide {
  width: 100%;
  margin-block-end: 10px;
}
.stat-num {
  font-size: 20px;
  font-weight: 700;
  color: rgb(var(--v-theme-primary));
  font-variant-numeric: tabular-nums;
  margin-inline: 2px;
}
.stat-num.warn { color: rgb(var(--v-theme-warning)); }
.stat-num.ok { color: rgb(var(--v-theme-success)); }
.progress-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-block-end: 6px;
}
.progress-label { font-size: 13px; font-weight: 500; }
.progress-percent { font-size: 13px; opacity: 0.75; font-variant-numeric: tabular-nums; }
.progress-text { font-size: 12px; opacity: 0.75; }
.idle { font-size: 13px; opacity: 0.65; }
.source-row { display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 13px; }
.source-name { min-width: 120px; opacity: 0.85; }
.tag { font-size: 11px; padding: 1px 8px; border-radius: 10px; background: rgba(var(--v-theme-on-surface), 0.1); }
.tag.ok { background: rgba(var(--v-theme-success), 0.16); color: rgb(var(--v-theme-success)); }
.tag.warn { background: rgba(var(--v-theme-warning), 0.16); color: rgb(var(--v-theme-warning)); }
.tag.danger { background: rgba(var(--v-theme-error), 0.16); color: rgb(var(--v-theme-error)); }
.tag.off { opacity: 0.55; }
.history-row { display: flex; gap: 10px; align-items: center; font-size: 12px; padding: 4px 0; border-bottom: 1px dashed rgba(var(--v-border-color), var(--v-border-opacity)); }
.history-time { opacity: 0.6; min-width: 130px; }
.history-title { min-width: 150px; font-weight: 500; }
.history-reason { opacity: 0.7; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 699px) {
  .history-time { min-width: 0; }
  .history-reason { display: none; }
}
</style>
