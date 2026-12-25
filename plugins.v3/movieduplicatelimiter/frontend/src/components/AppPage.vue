<script setup>
/**
 * 插件侧栏入口：左侧为分区导航（桌面），移动端折叠为顶部下拉。
 * 分区：总览、待清理、待人工对比、检查明细、设置。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import PluginBoundary from './PluginBoundary.vue'
import OverviewPane from './panes/OverviewPane.vue'
import PendingPane from './panes/PendingPane.vue'
import ReviewPane from './panes/ReviewPane.vue'
import DetailPane from './panes/DetailPane.vue'
import SettingsPane from './panes/SettingsPane.vue'
import { loadPageData, setApi } from '../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
  navKey: { type: String, default: 'main' },
})

const SECTIONS = [
  { key: 'overview', title: '总览', icon: 'mdi-view-dashboard-outline' },
  { key: 'pending', title: '待清理', icon: 'mdi-delete-sweep-outline' },
  { key: 'review', title: '待人工对比', icon: 'mdi-compare-horizontal' },
  { key: 'detail', title: '检查明细', icon: 'mdi-movie-open-outline' },
  { key: 'settings', title: '设置', icon: 'mdi-tune-variant' },
]

const active = ref('overview')
const report = ref({})
const pendingCount = ref(0)
const reviewCount = ref(0)
const progress = ref({ running: false })
let timer = null

setApi(props.api)

const sectionTitle = computed(() => (SECTIONS.find(s => s.key === active.value) || {}).title || '')

/**
 * 侧栏底部「最近检查」显示的最近一次扫描时间。
 */
const lastCheck = computed(() => (report.value && report.value.time) || '尚未扫描')

/**
 * 侧栏底部「运行状态」：扫描中 / 空闲。
 */
const runningText = computed(() => (progress.value && progress.value.running ? '扫描中' : '空闲'))

function goto(key) {
  if (SECTIONS.some(s => s.key === key)) active.value = key
}

/**
 * 读取页面数据，更新侧栏的数量角标与状态信息。
 */
async function loadStatus() {
  try {
    const data = await loadPageData()
    report.value = (data && data.report) || {}
    pendingCount.value = ((data && data.pending) || []).length
    reviewCount.value = (((data && data.review) || []).length) + (((data && data.review_extra) || []).length)
    progress.value = (data && data.progress) || { running: false }
    if (progress.value && progress.value.running) startPolling()
    else stopPolling()
  } catch (err) {
    // 侧栏状态读取失败不影响页面使用
  }
}

/**
 * 扫描运行中每 3 秒刷新一次侧栏状态。
 */
function startPolling() {
  if (timer) return
  timer = window.setInterval(async () => {
    try {
      const data = await loadPageData()
      report.value = (data && data.report) || {}
      pendingCount.value = ((data && data.pending) || []).length
      reviewCount.value = (((data && data.review) || []).length) + (((data && data.review_extra) || []).length)
      progress.value = (data && data.progress) || { running: false }
      if (!(progress.value && progress.value.running)) stopPolling()
    } catch (err) {
      // 单次失败不中断轮询
    }
  }, 3000)
}

/**
 * 停止轮询。
 */
function stopPolling() {
  if (timer) {
    window.clearInterval(timer)
    timer = null
  }
}

onMounted(loadStatus)
onUnmounted(stopPolling)
</script>

<template>
  <PluginBoundary>
    <div class="mdl-page">
      <header class="mdl-top">
        <div class="mdl-identity">
          <v-icon icon="mdi-filter-remove-outline" color="primary" size="28" />
          <div>
            <h1>重复清理</h1>
            <p>同一部电影同时存在多个版本（蓝光原盘目录、ISO 镜像、单文件视频，或其中任意组合）时，按选定的优先级规则组保留最高优先级版本</p>
          </div>
        </div>
      </header>

      <v-select
        class="mdl-mobile-select"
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
          <span class="mdl-mobile-selected">{{ item.raw.title }}</span>
        </template>
      </v-select>

      <div class="mdl-layout">
        <aside class="mdl-rail">
          <div class="mdl-rail-head">
            <span class="text-subtitle-2">分区</span>
          </div>
          <div class="mdl-rail-list">
            <button
              v-for="section in SECTIONS"
              :key="section.key"
              type="button"
              class="mdl-rail-item"
              :class="{ 'mdl-rail-item--active': section.key === active }"
              :aria-pressed="section.key === active"
              @click="active = section.key"
            >
              <v-icon :icon="section.icon" size="20" />
              <span>{{ section.title }}</span>
              <span v-if="section.key === 'pending' && pendingCount" class="mdl-badge">{{ pendingCount }}</span>
              <span v-else-if="section.key === 'review' && reviewCount" class="mdl-count">{{ reviewCount }}</span>
            </button>
          </div>
          <div class="mdl-rail-foot">
            <div class="mdl-foot-label">最近检查</div>
            <div class="mdl-foot-value">{{ lastCheck }}</div>
            <div class="mdl-foot-label mt-1">运行状态</div>
            <div class="mdl-foot-value">{{ runningText }}</div>
          </div>
        </aside>

        <main class="mdl-workspace">
          <OverviewPane v-if="active === 'overview'" :api="api" :plugin-id="pluginId" @goto="goto" />
          <PendingPane v-else-if="active === 'pending'" :api="api" :plugin-id="pluginId" @goto="goto" />
          <ReviewPane v-else-if="active === 'review'" :api="api" :plugin-id="pluginId" @goto="goto" />
          <DetailPane v-else-if="active === 'detail'" :api="api" :plugin-id="pluginId" />
          <SettingsPane v-else :api="api" :plugin-id="pluginId" />
        </main>
      </div>
    </div>
  </PluginBoundary>
</template>

<style scoped>
.mdl-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
  min-inline-size: 0;
}
.mdl-top {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.mdl-identity {
  display: flex;
  align-items: center;
  gap: 10px;
}
.mdl-identity h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 600;
  line-height: 1.25;
}
.mdl-identity p {
  margin: 2px 0 0;
  font-size: 0.75rem;
  opacity: 0.7;
}
.mdl-top-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.mdl-mobile-select {
  display: none;
}
.mdl-layout {
  display: grid;
  grid-template-columns: minmax(12.5rem, 0.28fr) minmax(0, 1.72fr);
  align-items: start;
  gap: 18px;
  min-inline-size: 0;
}
.mdl-rail {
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
.mdl-badge { margin-inline-start: auto; padding: 0 7px; border-radius: 9px; font-size: 11px; line-height: 18px; background: rgba(var(--v-theme-warning), 0.18); color: rgb(var(--v-theme-warning)); }
.mdl-count { margin-inline-start: auto; font-size: 11px; opacity: 0.6; }
.mdl-rail-foot { margin-block-start: auto; padding: 8px 4px 0; border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity)); }
.mdl-foot-label { font-size: 11px; opacity: 0.6; }
.mdl-foot-value { font-size: 12px; opacity: 0.85; }
.mdl-rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-inline: 4px;
}
.mdl-rail-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mdl-rail-item {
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
.mdl-rail-item:hover {
  background: rgba(var(--v-theme-on-surface), 0.06);
}
.mdl-rail-item--active {
  border-color: rgba(var(--v-theme-primary), 0.35);
  background: rgba(var(--v-theme-primary), 0.12);
  font-weight: 600;
}
.mdl-workspace {
  min-inline-size: 0;
}

@media (max-width: 959px) {
  .mdl-page {
    padding: 12px;
  }
  .mdl-rail {
    display: none;
  }
  .mdl-mobile-select {
    display: block;
  }
  .mdl-layout {
    grid-template-columns: 1fr;
  }
}
</style>
