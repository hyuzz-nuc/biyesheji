import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL || ''

export const http = axios.create({
  baseURL,
  timeout: 20000,
})

let refreshPromise: Promise<string> | null = null

async function refreshAccessToken() {
  const refreshToken = localStorage.getItem('refreshToken')
  if (!refreshToken) throw new Error('no refresh token')
  const resp = await axios.post<{ access: string }>(
    `${baseURL}/api/auth/token/refresh/`,
    { refresh: refreshToken },
    { timeout: 20000 },
  )
  const access = resp.data.access
  localStorage.setItem('accessToken', access)
  return access
}

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('accessToken')
  if (token) {
    config.headers = config.headers ?? {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (res) => res,
  async (err) => {
    const status = err?.response?.status
    const original = err?.config
    const url: string = original?.url || ''

    if (status !== 401 || !original) return Promise.reject(err)
    if (url.includes('/api/auth/token/')) return Promise.reject(err)
    if (original._retry) return Promise.reject(err)

    original._retry = true

    try {
      refreshPromise = refreshPromise ?? refreshAccessToken()
      const access = await refreshPromise
      original.headers = original.headers ?? {}
      original.headers.Authorization = `Bearer ${access}`
      return await http(original)
    } catch (e) {
      localStorage.removeItem('accessToken')
      localStorage.removeItem('refreshToken')
      if (location.pathname !== '/login') location.href = '/login'
      return Promise.reject(e)
    } finally {
      refreshPromise = null
    }
  },
)
