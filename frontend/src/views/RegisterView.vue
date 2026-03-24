<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { http } from '@/api/http'

const router = useRouter()

const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
  password2: '',
})

async function onSubmit() {
  if (!form.username.trim()) return ElMessage.error('请输入用户名')
  if (!form.password || form.password.length < 6) return ElMessage.error('密码至少 6 位')
  if (form.password !== form.password2) return ElMessage.error('两次密码不一致')

  loading.value = true
  try {
    await http.post('/api/auth/register/', {
      username: form.username.trim(),
      password: form.password,
    })
    ElMessage.success('注册成功，请登录')
    await router.replace('/login')
  } catch (e: any) {
    const msg = e?.response?.data?.username?.[0] || e?.response?.data?.password?.[0] || e?.response?.data?.detail || '注册失败'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div style="min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 16px">
    <el-card style="width: 420px">
      <div style="font-size: 18px; font-weight: 600; margin-bottom: 6px">工人注册</div>
      <div style="margin-bottom: 14px; font-size: 12px; color: #6b7280">仅允许注册工人账号，管理员账号由系统创建</div>
      <el-form label-position="top" @submit.prevent="onSubmit">
        <el-form-item label="用户名">
          <el-input v-model="form.username" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" autocomplete="new-password" show-password />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="form.password2" type="password" autocomplete="new-password" show-password />
        </el-form-item>
        <el-button type="primary" style="width: 100%" :loading="loading" @click="onSubmit">注册</el-button>
        <el-button style="width: 100%; margin-top: 8px" @click="router.replace('/login')">返回登录</el-button>
      </el-form>
    </el-card>
  </div>
</template>

