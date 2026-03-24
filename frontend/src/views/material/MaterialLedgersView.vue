<script setup lang="ts">
import type { MaterialLedger } from '@/api/maintenance'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch } = usePagedResource<MaterialLedger>(
  '/api/material-ledgers/',
)
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">物料台账</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索业务号 / 物料" clearable style="width: 260px" />
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="material" label="物料ID" width="120" />
      <el-table-column prop="biz_type" label="类型" width="120" />
      <el-table-column prop="quantity_change" label="变动数量" width="100" />
      <el-table-column prop="biz_no" label="业务号" min-width="160" />
      <el-table-column prop="operated_at" label="操作时间" width="190" />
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

