<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口。
 *
 * 渲染与侧边栏页面共用的 SettingsPane（分「基本 / 媒体目录 / 媒体扫描」三页），
 * 不再维护一套独立的旧表单。SettingsPane 自带读取与保存逻辑，
 * 这里只负责接住它发出的提示并显示。
 */
import { ref } from 'vue'
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
})
const emit = defineEmits(['save', 'close', 'switch'])

const notifyText = ref('')
const notifyError = ref('')

function onNotify(text) {
  notifyText.value = text || ''
  notifyError.value = ''
}

function onNotifyError(text) {
  notifyError.value = text || ''
  notifyText.value = ''
}
</script>

<template>
  <div class="bdmv-config">
    <VAlert v-if="notifyError" type="error" variant="tonal" density="compact" class="mb-2">
      {{ notifyError }}
    </VAlert>
    <VAlert v-if="notifyText" type="success" variant="tonal" density="compact" class="mb-2">
      {{ notifyText }}
    </VAlert>
    <SettingsPane :api="api" :plugin-id="pluginId" @notify="onNotify" @notify-error="onNotifyError" />
    <div class="bdmv-config__footer">
      <VBtn variant="text" @click="emit('close')">关闭</VBtn>
    </div>
  </div>
</template>

<style scoped>
.bdmv-config {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px;
}
.bdmv-config__footer {
  display: flex;
  justify-content: flex-end;
  padding-block-start: 4px;
  border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
