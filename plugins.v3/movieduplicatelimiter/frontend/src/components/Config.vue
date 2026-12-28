<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口。
 *
 * 渲染与侧边栏页面共用的 SettingsPane（分「基本 / 媒体目录 / 媒体扫描」等页签），
 * 不再维护一套独立的旧表单。SettingsPane 自带读取与保存逻辑（含成功/失败提示）。
 */
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
})
const emit = defineEmits(['save', 'close', 'switch'])
</script>

<template>
  <div class="mdl-config">
    <SettingsPane :initial-config="initialConfig" :api="api" />
    <div class="mdl-config__footer">
      <VBtn variant="text" @click="emit('close')">关闭</VBtn>
    </div>
  </div>
</template>

<style scoped>
.mdl-config {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px;
}
.mdl-config__footer {
  display: flex;
  justify-content: flex-end;
  padding-block-start: 4px;
  border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
