import { onMounted, ref, watch } from 'vue'

import type { PageResp } from '@/types/api'

import { http } from '@/api/http'
import { ElMessage } from 'element-plus'

export function usePagedResource<T>(url: string) {
  const loading = ref(true)
  const items = ref<T[]>([])
  const count = ref(0)
  const page = ref(1)
  const pageSize = ref(20)
  const search = ref('')
  const lastErrorAt = ref(0)

  async function fetch() {
    loading.value = true
    try {
      const resp = await http.get<PageResp<T>>(url, {
        params: {
          page: page.value,
          page_size: pageSize.value,
          search: search.value || undefined,
        },
      })
      items.value = resp.data.results
      count.value = resp.data.count
    } catch (e: any) {
      items.value = []
      count.value = 0
      const now = Date.now()
      if (now - lastErrorAt.value > 1500) {
        ElMessage.error(e?.response?.data?.detail || '加载失败')
        lastErrorAt.value = now
      }
    } finally {
      loading.value = false
    }
  }

  function onSearch() {
    page.value = 1
    fetch()
  }

  watch([page, pageSize], () => {
    fetch()
  })

  onMounted(() => {
    fetch()
  })

  return { loading, items, count, page, pageSize, search, fetch, onSearch }
}
