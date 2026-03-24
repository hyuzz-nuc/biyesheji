<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore, type LoginRole } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const form = reactive({
  username: 'admin',
  password: 'admin123456',
})
const role = ref<LoginRole>(auth.loginRole)

const darkMode = ref(localStorage.getItem('appDarkMode') === '1')
const workshopImageUrl = 'https://img.remit.ee/api/file/BQACAgUAAyEGAASHRsPbAAEP3fFpbNd9sRFfM7jXkI63ejrGR7ng1gAClisAAqA-aVf-r1qaTOHgrDgE.jpg'

function applyAppearance() {
  const theme = localStorage.getItem('appTheme') || 'ocean'
  const bgMode = localStorage.getItem('appBgMode') || 'default'

  document.documentElement.dataset.theme = theme
  document.documentElement.dataset.bg = bgMode
  document.documentElement.classList.toggle('dark', darkMode.value)

  localStorage.setItem('appDarkMode', darkMode.value ? '1' : '0')
}

async function onSubmit() {
  loading.value = true
  try {
    await auth.login(form.username, form.password, role.value)
    await router.replace(auth.homePath)
  } catch (e: any) {
    if (e?.message === 'not_admin') {
      ElMessage.error('该账号不是管理员，无法以管理员身份登录')
    } else {
      ElMessage.error(e?.response?.data?.detail || '登录失败')
    }
  } finally {
    loading.value = false
  }
}

watch(darkMode, () => applyAppearance(), { immediate: true })
</script>

<template>
  <div class="login-page">
    <div class="login-actions">
      <el-switch v-model="darkMode" inline-prompt active-text="夜间" inactive-text="白天" />
    </div>

    <div class="login-shell">
      <div class="login-left" :style="{ '--login-left-bg': `url(${workshopImageUrl})` }">
        <div class="login-left__title">基于 Django 的设备数字化维保管理系统</div>
        <div class="login-left__desc">
          面向设备全生命周期管理，覆盖设备台账、工单协同、维保流程与执行记录，实现数据可视、过程可控、责任可追溯。
        </div>
      </div>

      <div class="login-right">
        <el-card class="login-card">
          <div class="login-card__title">登录</div>
          <el-form label-position="top" @submit.prevent="onSubmit">
            <el-form-item label="登录身份">
              <el-radio-group v-model="role">
                <el-radio-button label="admin">管理员</el-radio-button>
                <el-radio-button label="worker">工人</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="用户名">
              <el-input v-model="form.username" autocomplete="username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" autocomplete="current-password" show-password />
            </el-form-item>
            <el-button type="primary" class="login-card__submit" :loading="loading" @click="onSubmit">登录</el-button>
          </el-form>
          <div class="login-card__footer">
            <div class="login-card__hint">默认演示账号：admin / admin123456</div>
            <el-button link type="primary" @click="router.push('/register')">工人注册</el-button>
          </div>
        </el-card>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  padding: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.login-page::before {
  content: '';
  position: absolute;
  inset: -120px;
  background:
    radial-gradient(520px 520px at 18% 18%, rgba(37, 99, 235, 0.20), transparent 60%),
    radial-gradient(560px 560px at 78% 35%, rgba(16, 185, 129, 0.16), transparent 65%),
    radial-gradient(520px 520px at 65% 86%, rgba(124, 58, 237, 0.14), transparent 62%);
  filter: blur(18px);
  pointer-events: none;
}

.login-page::after {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.08) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(closest-side at 55% 45%, rgba(0, 0, 0, 0.9), transparent 80%);
  pointer-events: none;
}

.login-actions {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 2;
}

.login-shell {
  width: min(980px, 100%);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 32px;
  align-items: stretch;
  position: relative;
  z-index: 1;
}

.login-left {
  width: min(440px, 100%);
  justify-self: end;
  min-height: 420px;
  padding: 22px 20px;
  border-radius: 16px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  background:
    linear-gradient(135deg, rgba(255, 255, 255, 0.92), rgba(255, 255, 255, 0.72)),
    var(--login-left-bg) center / cover no-repeat;
  box-shadow: 0 14px 34px rgba(15, 23, 42, 0.10);
  display: flex;
  flex-direction: column;
  justify-content: center;
}

html.dark .login-left {
  border-color: rgba(31, 41, 55, 0.9);
  background:
    linear-gradient(135deg, rgba(17, 24, 39, 0.86), rgba(17, 24, 39, 0.58)),
    var(--login-left-bg) center / cover no-repeat;
  box-shadow: 0 16px 38px rgba(0, 0, 0, 0.35);
}

.login-left__title {
  font-size: 32px;
  line-height: 1.2;
  letter-spacing: 0.2px;
  font-weight: 700;
  color: #0f172a;
}

html.dark .login-left__title {
  color: rgba(248, 250, 252, 0.92);
}

.login-left__desc {
  margin-top: 14px;
  max-width: 520px;
  font-size: 14px;
  line-height: 1.9;
  color: rgba(51, 65, 85, 0.86);
}

html.dark .login-left__desc {
  color: rgba(226, 232, 240, 0.82);
}

.login-right {
  display: flex;
  justify-content: flex-start;
  justify-self: start;
  width: min(440px, 100%);
}

.login-card {
  width: 100%;
  border-radius: 14px;
  min-height: 420px;
}

.login-card__title {
  font-size: 18px;
  font-weight: 700;
  margin-bottom: 16px;
}

.login-card__submit {
  width: 100%;
}

.login-card__footer {
  margin-top: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.login-card__hint {
  color: #6b7280;
  font-size: 12px;
}

@media (max-width: 920px) {
  .login-shell {
    grid-template-columns: 1fr;
    gap: 18px;
  }

  .login-left {
    justify-self: stretch;
    min-height: auto;
  }

  .login-right {
    justify-content: center;
    justify-self: stretch;
    width: 100%;
  }

  .login-card {
    min-height: auto;
  }

  .login-left__title {
    font-size: 26px;
  }
}
</style>
