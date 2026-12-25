<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口，渲染完整设置面板。
 */
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})
const emit = defineEmits(['save', 'close', 'switch'])
</script>

<template>
  <div class="sgf-config">
    <SettingsPane :api="api" :plugin-id="pluginId" />
    <div class="sgf-config__footer">
      <v-btn variant="text" @click="emit('close')">关闭</v-btn>
    </div>
  </div>
</template>

<style scoped>
.sgf-config {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px;
}
.sgf-config__footer {
  display: flex;
  justify-content: flex-end;
  padding-block-start: 4px;
  border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
