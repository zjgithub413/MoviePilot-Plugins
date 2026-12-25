<script setup>
/**
 * 插件侧栏入口：左侧为分区导航（桌面），移动端折叠为顶部下拉。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import PluginBoundary from './PluginBoundary.vue'
import OverviewPane from './panes/OverviewPane.vue'
import MediaPane from './panes/MediaPane.vue'
import QueuePane from './panes/QueuePane.vue'
import SettingsPane from './panes/SettingsPane.vue'
import { getOverview, setApi } from '../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
  navKey: { type: String, default: 'main' },
})

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'media', title: '媒体库', icon: 'mdi-movie-open-outline' },
  { key: 'queue', title: '下载队列', icon: 'mdi-download-network-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
]

const active = ref('overview')
const overview = ref({})
const loaded = ref(false)

const gaps = computed(() => overview.value.gaps || 0)
const total = computed(() => overview.value.total || 0)
const runningText = computed(() => {
  const progress = overview.value.progress || {}
  return progress.running ? (progress.kind === 'scan' ? '扫描中' : '补齐中') : '空闲'
})
// 最近检查时间：与「原盘封装」一致，取最近一次扫描完成时间
const lastCheck = computed(() => {
  const value = (overview.value.meta || {}).last_scan_at
  if (!value) return '尚未扫描'
  return String(value).replace('T', ' ')
})

// 轮询定时器：运行中每 3 秒刷新一次总览，空闲时停掉
let timer = null

async function loadOverview() {
  try {
    overview.value = (await getOverview()) || {}
  } catch (err) {
    // 读取失败时保留旧数据，避免侧栏状态闪烁
  } finally {
    loaded.value = true
  }
  if (overview.value.progress && overview.value.progress.running) startPolling()
  else stopPolling()
}

// 启动轮询：任务在跑时持续刷新「运行状态」
function startPolling() {
  if (timer) return
  timer = window.setInterval(loadOverview, 3000)
}

// 停止轮询
function stopPolling() {
  if (timer) {
    window.clearInterval(timer)
    timer = null
  }
}

onMounted(() => {
  // 在挂载后才接触宿主注入的客户端，避免 setup 阶段访问异常属性
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api)
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  loadOverview()
})

onUnmounted(stopPolling)
</script>

<template>
  <PluginBoundary>
  <div class="sgf-page">
    <header class="sgf-header">
      <div class="sgf-identity">
        <v-icon icon="mdi-subtitles-outline" color="primary" size="28" />
        <div>
          <h1>字幕补齐</h1>
          <p>按目录扫描媒体库，判定缺中文字幕的视频，从MP站点与第三方字幕源补齐</p>
        </div>
      </div>
      <div class="sgf-header-actions">
        <v-chip v-if="loaded" size="small" variant="tonal">{{ runningText }}</v-chip>
        <v-chip v-if="loaded" size="small" variant="tonal">缺口 {{ gaps }} / {{ total }}</v-chip>
      </div>
    </header>

    <v-select
      class="sgf-mobile-select"
      :model-value="active"
      :items="SECTIONS"
      item-title="title"
      item-value="key"
      placeholder="选择分区"
      hide-details
      @update:model-value="(value) => (active = value)"
    >
      <template #item="{ props: itemProps, item }">
        <v-list-item v-bind="itemProps" :prepend-icon="item.raw.icon" />
      </template>
      <template #selection="{ item }">
        <span class="sgf-mobile-selected">{{ item.raw.title }}</span>
      </template>
    </v-select>

    <div class="sgf-layout">
      <aside class="sgf-rail">
        <div class="sgf-rail-head">
          <span class="text-subtitle-2">分区</span>
        </div>
        <div class="sgf-rail-list">
          <button
            v-for="section in SECTIONS"
            :key="section.key"
            type="button"
            class="sgf-rail-item"
            :class="{ 'sgf-rail-item--active': section.key === active }"
            :aria-pressed="section.key === active"
            @click="active = section.key"
          >
            <v-icon :icon="section.icon" size="20" />
            <span>{{ section.title }}</span>
            <span v-if="section.key === 'media' && gaps" class="sgf-badge">{{ gaps }}</span>
          </button>
        </div>
        <div class="sgf-rail-foot">
          <div class="sgf-foot-label">最近检查</div>
          <div class="sgf-foot-value">{{ lastCheck }}</div>
          <div class="sgf-foot-label mt-1">运行状态</div>
          <div class="sgf-foot-value">{{ runningText }}</div>
        </div>
      </aside>

      <main class="sgf-workspace">
          <OverviewPane v-if="active === 'overview'" :api="api" :plugin-id="pluginId" @refresh="loadOverview" />
          <MediaPane v-else-if="active === 'media'" :api="api" :plugin-id="pluginId" />
          <QueuePane v-else-if="active === 'queue'" :api="api" :plugin-id="pluginId" />
          <SettingsPane v-else :api="api" :plugin-id="pluginId" />
      </main>
    </div>
  </div>
  </PluginBoundary>
</template>

<style scoped>
.sgf-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
  min-inline-size: 0;
}
.sgf-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.sgf-identity {
  display: flex;
  align-items: center;
  gap: 10px;
}
.sgf-identity h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 600;
  line-height: 1.25;
}
.sgf-identity p {
  margin: 2px 0 0;
  font-size: 0.75rem;
  opacity: 0.7;
}
.sgf-header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.sgf-mobile-select {
  display: none;
}
.sgf-layout {
  display: grid;
  grid-template-columns: minmax(12.5rem, 0.28fr) minmax(0, 1.72fr);
  align-items: start;
  gap: 18px;
  min-inline-size: 0;
}
.sgf-rail {
  position: sticky;
  top: 76px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-block-size: calc(100dvh - 104px);
  padding: 12px;
  overflow-y: auto;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px;
}
.sgf-rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-inline: 4px;
}
.sgf-rail-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.sgf-rail-item {
  appearance: none;
  display: flex;
  align-items: center;
  gap: 10px;
  inline-size: 100%;
  padding: 10px 12px;
  border: 1px solid transparent;
  border-radius: 10px;
  color: rgb(var(--v-theme-on-surface));
  background: transparent;
  font: inherit;
  text-align: start;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}
.sgf-rail-item:hover {
  background: rgba(var(--v-theme-on-surface), 0.06);
}
.sgf-rail-item--active {
  border-color: rgba(var(--v-theme-primary), 0.35);
  background: rgba(var(--v-theme-primary), 0.12);
  font-weight: 600;
}
.sgf-badge {
  margin-inline-start: auto;
  padding: 0 7px;
  border-radius: 9px;
  font-size: 11px;
  line-height: 18px;
  background: rgba(var(--v-theme-warning), 0.18);
  color: rgb(var(--v-theme-warning));
}
.sgf-rail-foot {
  margin-block-start: auto;
  padding: 8px 4px 0;
  border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.sgf-foot-label {
  font-size: 11px;
  opacity: 0.6;
}
.sgf-foot-value {
  font-size: 12px;
  opacity: 0.85;
}
.sgf-workspace {
  min-inline-size: 0;
}

@media (max-width: 959px) {
  .sgf-page {
    padding: 12px;
  }
  .sgf-rail {
    display: none;
  }
  .sgf-mobile-select {
    display: block;
  }
  .sgf-layout {
    grid-template-columns: 1fr;
  }
}
</style>
