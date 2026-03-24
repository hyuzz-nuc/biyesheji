<script setup lang="ts">
import { onMounted } from 'vue'

function applyStoredTheme() {
  const darkMode = localStorage.getItem('appDarkMode') === '1'
  const theme = localStorage.getItem('appTheme') || 'ocean'
  const bgMode = localStorage.getItem('appBgMode') || 'default'

  document.documentElement.dataset.theme = theme
  document.documentElement.dataset.bg = bgMode
  document.documentElement.classList.toggle('dark', darkMode)
}

onMounted(() => {
  applyStoredTheme()
})
</script>

<template>
  <router-view />
</template>
