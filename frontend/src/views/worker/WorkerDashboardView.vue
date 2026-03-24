<script setup lang="ts">
import { onMounted, ref } from 'vue'

import type { WorkOrder } from '@/api/maintenance'
import { listPaged } from '@/api/maintenance'

const loading = ref(false)
const myOpenCount = ref(0)
const myRecent = ref<WorkOrder[]>([])

const statusLabelMap = new Map<string, string>([
  ['new', '新建'],
  ['in_progress', '进行中'],
  ['to_accept', '待验收'],
  ['completed', '已完成'],
  ['closed', '已关闭'],
])

async function refresh() {
  loading.value = true
  try {
    const page = await listPaged<WorkOrder>('/api/work-orders/', { page: 1, page_size: 10, ordering: '-updated_at' })
    myRecent.value = page.results
    myOpenCount.value = page.results.filter((x) => x.status !== 'completed' && x.status !== 'closed').length
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  refresh()
})
</script>

<template>
  <div style="width: 100%; padding: 12px; box-sizing: border-box; display: flex; flex-direction: column; gap: 16px">
    <el-card>
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between">
          <div style="font-weight: 600">工作台</div>
          <el-button type="primary" :loading="loading" @click="refresh">刷新</el-button>
        </div>
      </template>
      <el-row :gutter="16">
        <el-col :span="6">
          <el-statistic title="我的未完成工单（近10条）" :value="myOpenCount" />
        </el-col>
      </el-row>
    </el-card>

    <el-card>
      <template #header>最近更新工单</template>
      <el-table :data="myRecent" size="small" style="width: 100%" v-loading="loading">
        <el-table-column prop="code" label="工单号" width="160" />
        <el-table-column label="状态" width="120">
          <template #default="{ row }">{{ statusLabelMap.get(row.status) || row.status }}</template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180" />
      </el-table>
    </el-card>
  </div>
</template>
