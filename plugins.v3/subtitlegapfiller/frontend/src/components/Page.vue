<script setup>
/**
 * 插件详情页组件：复用侧栏工作台的总览分区。
 */
import AppPage from './AppPage.vue'

defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})
const emit = defineEmits(['action', 'switch', 'close'])
</script>

<template>
  <div class="sgf-detail">
    <AppPage :api="api" :plugin-id="pluginId" nav-key="overview" @refresh="emit('action', { type: 'refresh' })" />
  </div>
</template>

<style scoped>
.sgf-detail {
  min-block-size: 60vh;
}
</style>
