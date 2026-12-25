<script setup>
import AppPage from './AppPage.vue'

defineProps({
  api: {
    type: Object,
    default: () => ({}),
  },
  pluginId: {
    type: String,
    default: 'MovieDuplicateLimiter',
  },
  navKey: {
    type: String,
    default: 'main',
  },
})
</script>

<template>
  <AppPage :api="api" :plugin-id="pluginId" :nav-key="navKey" />
</template>
