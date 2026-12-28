<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口。
 *
 * 渲染与侧边栏页面共用的 SettingsPane（分「基本 / 媒体目录 / 媒体扫描」三页），
 * 不再维护一套独立的旧表单。SettingsPane 自带读取与保存逻辑，
 * 这里只负责顶部栏（含关闭按钮）与接住它发出的提示。
 */
import { ref } from 'vue'
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
})
const emit = defineEmits(['save', 'close', 'switch'])

const paneRef = ref(null)
const notifyText = ref('')
const notifyError = ref('')

function onSave() {
  if (paneRef.value && typeof paneRef.value.save === 'function') paneRef.value.save()
}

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
    <header class="bdmv-config__header">
      <div class="bdmv-config__identity">
        <h1>原盘封装</h1>
        <p>蓝光原盘无损转封装为 MKV</p>
      </div>
      <div class="bdmv-config__actions">
        <VBtn color="success" variant="flat" prepend-icon="mdi-content-save"
              :loading="paneRef?.saving" @click="onSave">保存设置</VBtn>
        <VBtn variant="outlined" prepend-icon="mdi-close" @click="emit('close')">关闭</VBtn>
      </div>
    </header>

    <div class="bdmv-config__body">
      <VAlert v-if="notifyError" type="error" variant="tonal" density="compact" class="mb-2">
        {{ notifyError }}
      </VAlert>
      <VAlert v-if="notifyText" type="success" variant="tonal" density="compact" class="mb-2">
        {{ notifyText }}
      </VAlert>
      <SettingsPane ref="paneRef" hide-actions :api="api" :plugin-id="pluginId"
                    @notify="onNotify" @notify-error="onNotifyError" />
    </div>
  </div>
</template>

<style scoped>
.bdmv-config {
  display: flex;
  flex-direction: column;
  min-inline-size: 0;
}
.bdmv-config__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-block-size: 72px;
  padding: 10px 16px;
  border-block-end: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.bdmv-config__identity h1 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}
.bdmv-config__identity p {
  margin: 2px 0 0;
  font-size: 0.75rem;
  opacity: 0.7;
}
.bdmv-config__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.bdmv-config__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
}
</style>
