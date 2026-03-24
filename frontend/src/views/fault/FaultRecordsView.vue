<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import type { Device, FaultRecord } from '@/api/maintenance'
import { getAll } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch } = usePagedResource<FaultRecord>(
  '/api/fault-records/',
)

const devices = ref<Device[]>([])
const deviceNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const d of devices.value) m.set(d.id, `${d.code} ${d.name}`)
  return m
})

const dialogOpen = ref(false)
const saving = ref(false)
const form = reactive({
  device: null as number | null,
  phenomenon: '',
})

function onCreate() {
  form.device = null
  form.phenomenon = ''
  dialogOpen.value = true
}

async function onSave() {
  if (!form.device) return ElMessage.error('请选择设备')
  if (!form.phenomenon.trim()) return ElMessage.error('请输入故障现象')
  saving.value = true
  try {
    await http.post('/api/fault-records/', {
      device: form.device,
      phenomenon: form.phenomenon.trim(),
      recorded_at: new Date().toISOString(),
    })
    ElMessage.success('已上报')
    dialogOpen.value = false
    onSearch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '上报失败')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    devices.value = await getAll<Device>('/api/devices/', {})
  } catch {
    devices.value = []
  }
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">故障记录</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索现象 / 设备" clearable style="width: 260px" />
          <el-button :loading="loading" @click="onCreate">上报故障</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column label="设备" min-width="240">
        <template #default="{ row }">{{ deviceNameMap.get(row.device) || row.device }}</template>
      </el-table-column>
      <el-table-column prop="phenomenon" label="现象" min-width="220" />
      <el-table-column prop="status" label="状态" width="120" />
      <el-table-column prop="recorded_at" label="记录时间" width="190" />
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

  <el-dialog v-model="dialogOpen" title="故障上报" width="720px" :close-on-click-modal="false">
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="24">
          <el-form-item label="设备">
            <el-select v-model="form.device" filterable style="width: 100%">
              <el-option v-for="d in devices" :key="d.id" :label="`${d.code} ${d.name}`" :value="d.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="故障现象">
            <el-input v-model="form.phenomenon" type="textarea" :rows="5" />
          </el-form-item>
        </el-col>
      </el-row>
    </el-form>
    <template #footer>
      <el-button @click="dialogOpen = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">提交</el-button>
    </template>
  </el-dialog>
</template>
