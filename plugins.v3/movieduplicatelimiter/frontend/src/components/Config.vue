<script setup>
/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口。
 *
 * 渲染与侧边栏页面共用的 SettingsPane（分「基本 / 媒体目录 / 媒体扫描」等页签），
 * 不再维护一套独立的旧表单。SettingsPane 自带读取与保存逻辑（含成功/失败提示）。
 */
import { ref } from 'vue'
import SettingsPane from './panes/SettingsPane.vue'

defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MovieDuplicateLimiter' },
})
const emit = defineEmits(['save', 'close', 'switch'])

const paneRef = ref(null)

function onSave() {
  if (paneRef.value && typeof paneRef.value.save === 'function') paneRef.value.save()
}
</script>

<template>
  <div class="mdl-config">
    <header class="mdl-config__header">
      <div class="mdl-config__identity">
        <h1>重复清理</h1>
        <p>按优先级规则组比对同目录的原盘与单文件，清理低优先级版本</p>
      </div>
      <div class="mdl-config__actions">
        <VBtn color="success" variant="flat" prepend-icon="mdi-content-save"
              :loading="paneRef?.saving" @click="onSave">保存设置</VBtn>
        <VBtn variant="outlined" prepend-icon="mdi-close" @click="emit('close')">关闭</VBtn>
      </div>
    </header>

    <div class="mdl-config__body">
      <SettingsPane ref="paneRef" hide-actions :initial-config="initialConfig" :api="api" />
    </div>
  </div>
</template>

<style scoped>
.mdl-config {
  display: flex;
  flex-direction: column;
  min-inline-size: 0;
}
.mdl-config__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-block-size: 72px;
  padding: 10px 16px;
  border-block-end: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mdl-config__identity h1 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}
.mdl-config__identity p {
  margin: 2px 0 0;
  font-size: 0.75rem;
  opacity: 0.7;
}
.mdl-config__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.mdl-config__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
}
</style>
