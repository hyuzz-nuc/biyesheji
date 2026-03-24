<script setup lang="ts">
import type { OperationExecution } from '@/api/maintenance'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch } = usePagedResource<OperationExecution>(
  '/api/operation-executions/',
)
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">执行记录</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索工序内容 / 工单号" clearable style="width: 260px" />
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="work_order" label="工单ID" width="120" />
      <el-table-column prop="operation_content" label="工序内容" min-width="240" />
      <el-table-column prop="qc_result" label="质检" width="110" />
      <el-table-column prop="actual_time" label="执行时间" width="190" />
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

