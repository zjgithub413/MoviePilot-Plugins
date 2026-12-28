<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口，渲染完整设置面板。
 */
import { ref } from 'vue'
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
})
const emit = defineEmits(['save', 'close', 'switch'])

const paneRef = ref(null)

function onSave() {
  if (paneRef.value && typeof paneRef.value.save === 'function') paneRef.value.save()
}
</script>

<template>
  <div class="sgf-config">
    <header class="sgf-config__header">
      <div class="sgf-config__identity">
        <h1>字幕补齐</h1>
        <p>扫描媒体库字幕缺口并自动补齐</p>
      </div>
      <div class="sgf-config__actions">
        <VBtn color="success" variant="flat" prepend-icon="mdi-content-save"
              :loading="paneRef?.saving" @click="onSave">保存设置</VBtn>
        <VBtn variant="outlined" prepend-icon="mdi-close" @click="emit('close')">关闭</VBtn>
      </div>
    </header>

    <div class="sgf-config__body">
      <SettingsPane ref="paneRef" hide-actions :api="api" :plugin-id="pluginId" />
    </div>
  </div>
</template>

<style scoped>
.sgf-config {
  display: flex;
  flex-direction: column;
  min-inline-size: 0;
}
.sgf-config__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-block-size: 72px;
  padding: 10px 16px;
  border-block-end: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.sgf-config__identity h1 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}
.sgf-config__identity p {
  margin: 2px 0 0;
  font-size: 0.75rem;
  opacity: 0.7;
}
.sgf-config__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.sgf-config__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
}
</style>
