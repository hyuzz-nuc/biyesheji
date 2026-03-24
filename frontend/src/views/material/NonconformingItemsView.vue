<script setup lang="ts">
import type { NonconformingItem } from '@/api/maintenance'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch } = usePagedResource<NonconformingItem>(
  '/api/nonconforming-items/',
)
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">不合格品</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索现象 / 方式 / 物料" clearable style="width: 260px" />
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="material" label="物料ID" width="120" />
      <el-table-column prop="quantity" label="数量" width="100" />
      <el-table-column prop="phenomenon" label="现象" min-width="200" />
      <el-table-column prop="handling_method" label="处理方式" width="120" />
      <el-table-column prop="handled_at" label="处理时间" width="190" />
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
