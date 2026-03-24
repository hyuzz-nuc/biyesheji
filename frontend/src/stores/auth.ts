import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { http } from '@/api/http'
import type { UserLite } from '@/api/maintenance'

type TokenResp = { access: string; refresh: string }
export type LoginRole = 'admin' | 'worker'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(localStorage.getItem('accessToken'))
  const refreshToken = ref<string | null>(localStorage.getItem('refreshToken'))
  const loginRole = ref<LoginRole>((localStorage.getItem('loginRole') as LoginRole) || 'admin')
  const me = ref<UserLite | null>(null)

  const isAuthed = computed(() => Boolean(accessToken.value))
  const isAdmin = computed(() => Boolean(me.value?.is_staff))
  const homePath = computed(() => (loginRole.value === 'worker' ? '/worker' : '/'))

  async function fetchMe() {
    const resp = await http.get<UserLite>('/api/users/me/')
    me.value = resp.data
    return resp.data
  }

  async function login(username: string, password: string, role: LoginRole) {
    loginRole.value = role
    localStorage.setItem('loginRole', loginRole.value)
    const resp = await http.post<TokenResp>('/api/auth/token/', { username, password })
    accessToken.value = resp.data.access
    refreshToken.value = resp.data.refresh
    localStorage.setItem('accessToken', accessToken.value)
    localStorage.setItem('refreshToken', refreshToken.value)
    const user = await fetchMe()
    if (role === 'admin' && !user.is_staff) {
      logout()
      throw new Error('not_admin')
    }
  }

  async function refresh() {
    if (!refreshToken.value) return
    const resp = await http.post<{ access: string }>('/api/auth/token/refresh/', {
      refresh: refreshToken.value,
    })
    accessToken.value = resp.data.access
    localStorage.setItem('accessToken', accessToken.value)
  }

  function logout() {
    accessToken.value = null
    refreshToken.value = null
    me.value = null
    localStorage.removeItem('accessToken')
    localStorage.removeItem('refreshToken')
  }

  return { accessToken, refreshToken, loginRole, me, isAuthed, isAdmin, homePath, fetchMe, login, refresh, logout }
})
