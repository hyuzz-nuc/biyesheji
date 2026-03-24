<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const active = computed(() => route.path)

const settingsOpen = ref(false)
const darkMode = ref(localStorage.getItem('appDarkMode') === '1')
const theme = ref(localStorage.getItem('appTheme') || 'ocean')
const bgMode = ref(localStorage.getItem('appBgMode') || 'default')

const themeOptions = [
  { value: 'ocean', label: '海洋蓝' },
  { value: 'emerald', label: '翡翠绿' },
  { value: 'violet', label: '紫罗兰' },
  { value: 'rose', label: '玫瑰红' },
]

const bgOptions = [
  { value: 'default', label: '默认' },
  { value: 'peach', label: '肉色' },
  { value: 'eye', label: '护眼模式' },
]

function applyTheme() {
  document.documentElement.dataset.theme = theme.value
  document.documentElement.dataset.bg = bgMode.value
  document.documentElement.classList.toggle('dark', darkMode.value)
  localStorage.setItem('appTheme', theme.value)
  localStorage.setItem('appDarkMode', darkMode.value ? '1' : '0')
  localStorage.setItem('appBgMode', bgMode.value)
}

function onLogout() {
  auth.logout()
  router.replace('/login')
}

watch([darkMode, theme, bgMode], () => applyTheme(), { immediate: true })
onMounted(() => applyTheme())
</script>

<template>
  <el-container style="height: 100vh">
    <el-aside width="220px" style="background: var(--layout-sidebar-bg); display: flex; flex-direction: column; height: 100%">
      <div style="height: 56px; display: flex; align-items: center; padding: 0 16px; color: #fff">
        设备维保系统
      </div>
      <div style="flex: 1; overflow: auto">
        <el-menu
          :default-active="active"
          router
          :background-color="'var(--layout-sidebar-bg)'"
          :text-color="'var(--layout-sidebar-text)'"
          :active-text-color="'var(--layout-sidebar-text-active)'"
          style="border-right: none"
        >
          <el-menu-item index="/">仪表盘</el-menu-item>
          <el-menu-item index="/devices">设备台账</el-menu-item>
          <el-menu-item index="/device-categories">设备分类</el-menu-item>
          <el-menu-item index="/process-templates">工艺模板</el-menu-item>
          <el-menu-item index="/work-orders">工单</el-menu-item>
          <el-menu-item index="/operation-executions">执行记录</el-menu-item>
          <el-menu-item index="/materials">物料</el-menu-item>
          <el-menu-item index="/material-ledgers">物料台账</el-menu-item>
          <el-menu-item index="/material-requests">物料申领</el-menu-item>
          <el-menu-item index="/nonconforming-items">不合格品</el-menu-item>
          <el-menu-item index="/fault-records">故障记录</el-menu-item>
          <el-menu-item index="/alerts">告警中心</el-menu-item>
        </el-menu>
      </div>
    </el-aside>
    <el-container>
      <el-header
        height="56px"
        style="
          background: var(--layout-header-bg);
          display: flex;
          align-items: center;
          justify-content: flex-end;
          border-bottom: 1px solid var(--layout-header-border);
        "
      >
        <div style="display: flex; align-items: center; gap: 10px; padding-right: 8px">
          <div v-if="auth.me" style="color: #64748b; font-size: 13px">
            {{ auth.me.username }}
          </div>
          <el-button type="primary" plain @click="settingsOpen = true">外观设置</el-button>
          <el-button type="primary" plain @click="onLogout">退出登录</el-button>
        </div>
      </el-header>
      <el-main style="padding: 0">
        <router-view />
      </el-main>
    </el-container>
  </el-container>

  <el-drawer v-model="settingsOpen" title="外观设置" size="360px">
    <el-form label-position="top">
      <el-form-item label="夜间模式">
        <el-switch v-model="darkMode" />
      </el-form-item>
      <el-form-item label="主题色">
        <el-select v-model="theme" style="width: 100%">
          <el-option v-for="t in themeOptions" :key="t.value" :label="t.label" :value="t.value" />
        </el-select>
      </el-form-item>
      <el-form-item label="背景模式">
        <el-select v-model="bgMode" style="width: 100%">
          <el-option v-for="b in bgOptions" :key="b.value" :label="b.label" :value="b.value" />
        </el-select>
      </el-form-item>
    </el-form>
  </el-drawer>
</template>

