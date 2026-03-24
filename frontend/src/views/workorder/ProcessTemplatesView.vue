<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'

import type { DeviceCategory, ProcessTemplate } from '@/api/maintenance'
import { getAll } from '@/api/maintenance'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch } = usePagedResource<ProcessTemplate>(
  '/api/process-templates/',
)

const categories = ref<DeviceCategory[]>([])
const categoryNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const c of categories.value) m.set(c.id, c.name)
  return m
})

async function loadCategories() {
  try {
    categories.value = await getAll<DeviceCategory>('/api/device-categories/', {})
  } catch (e: any) {
    categories.value = []
    ElMessage.error(e?.response?.data?.detail || '设备分类加载失败')
  }
}

onMounted(() => {
  loadCategories()
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">工艺模板</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索 code / name / version" clearable style="width: 260px" />
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="编码" width="120" />
      <el-table-column prop="name" label="名称" min-width="180" />
      <el-table-column label="设备分类" width="160">
        <template #default="{ row }">{{ categoryNameMap.get(row.device_category) || row.device_category }}</template>
      </el-table-column>
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column prop="status" label="状态" width="110" />
      <el-table-column prop="audit_status" label="审核" width="110" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
    </el-table>

    <div style="display: flex; justify-content: flex-end; margin-top: 12px">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="count"
        layout="total, sizes, prev, pager, next"
        :page-sizes="[10, 20, 50, 100]"
      />
    </div>
  </el-card>
</template>
