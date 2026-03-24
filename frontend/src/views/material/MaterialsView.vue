<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import type { Device, Material } from '@/api/maintenance'
import { getAll } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const isAdmin = computed(() => auth.isAdmin)

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<Material>('/api/materials/')

const devices = ref<Device[]>([])

async function loadDevices() {
  try {
    devices.value = await getAll<Device>('/api/devices/', {})
  } catch {
    devices.value = []
  }
}

const createOpen = ref(false)
const createSaving = ref(false)
const createForm = reactive({
  code: '',
  name: '',
  device: null as number | null,
  spec_model: '',
  unit: '件',
  safety_stock: 0 as number | null,
  status: 'enabled',
})

function resetCreateForm() {
  createForm.code = ''
  createForm.name = ''
  createForm.device = null
  createForm.spec_model = ''
  createForm.unit = '件'
  createForm.safety_stock = 0
  createForm.status = 'enabled'
}

function onCreate() {
  resetCreateForm()
  createOpen.value = true
}

async function onCreateSave() {
  if (!createForm.code.trim()) return ElMessage.error('请输入物料编码')
  if (!createForm.name.trim()) return ElMessage.error('请输入物料名称')

  createSaving.value = true
  try {
    await http.post('/api/materials/', {
      code: createForm.code.trim(),
      name: createForm.name.trim(),
      device: createForm.device,
      spec_model: createForm.spec_model || '',
      unit: createForm.unit || '件',
      safety_stock: Number(createForm.safety_stock || 0),
      status: createForm.status,
    })
    ElMessage.success('已新增')
    createOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '新增失败')
  } finally {
    createSaving.value = false
  }
}

const inboundOpen = ref(false)
const inboundSaving = ref(false)
const inboundForm = reactive({
  materialId: null as number | null,
  materialLabel: '',
  biz_no: '',
  quantity_add: 1 as number | null,
})

function resetInboundForm() {
  inboundForm.materialId = null
  inboundForm.materialLabel = ''
  inboundForm.biz_no = ''
  inboundForm.quantity_add = 1
}

function onInbound(row: Material) {
  resetInboundForm()
  inboundForm.materialId = row.id
  inboundForm.materialLabel = `${row.code} ${row.name}`
  inboundOpen.value = true
}

async function onInboundSave() {
  if (!inboundForm.materialId) return
  const qty = Number(inboundForm.quantity_add || 0)
  if (qty <= 0) return ElMessage.error('入库数量必须大于 0')

  inboundSaving.value = true
  try {
    await http.post('/api/material-ledgers/', {
      material: inboundForm.materialId,
      biz_no: inboundForm.biz_no || '',
      biz_type: 'inbound',
      quantity_change: qty,
      operated_at: new Date().toISOString(),
    })
    ElMessage.success('已入库')
    inboundOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '入库失败')
  } finally {
    inboundSaving.value = false
  }
}

onMounted(() => {
  if (auth.isAdmin) loadDevices()
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">物料</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索 code / name / 型号" clearable style="width: 260px" />
          <el-button v-if="isAdmin" :loading="loading" @click="onCreate">新增</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="编码" width="120" />
      <el-table-column prop="name" label="名称" min-width="180" />
      <el-table-column prop="spec_model" label="型号" width="140" />
      <el-table-column prop="unit" label="单位" width="80" />
      <el-table-column prop="current_stock" label="当前库存" width="100" />
      <el-table-column prop="safety_stock" label="安全库存" width="100" />
      <el-table-column prop="status" label="状态" width="100" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column v-if="isAdmin" label="操作" width="120">
        <template #default="{ row }">
          <el-button size="small" @click="onInbound(row)">入库</el-button>
        </template>
      </el-table-column>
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

  <el-dialog v-model="createOpen" title="新增物料" width="640px" :close-on-click-modal="false">
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="编码">
            <el-input v-model="createForm.code" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="名称">
            <el-input v-model="createForm.name" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="型号">
            <el-input v-model="createForm.spec_model" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="单位">
            <el-input v-model="createForm.unit" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="安全库存">
            <el-input-number v-model="createForm.safety_stock" :min="0" :step="1" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="状态">
            <el-select v-model="createForm.status" style="width: 100%">
              <el-option label="启用" value="enabled" />
              <el-option label="停用" value="disabled" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="绑定设备（可选）">
            <el-select v-model="createForm.device" filterable clearable style="width: 100%">
              <el-option v-for="d in devices" :key="d.id" :label="`${d.code} ${d.name}`" :value="d.id" />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
    </el-form>
    <template #footer>
      <el-button @click="createOpen = false">取消</el-button>
      <el-button type="primary" :loading="createSaving" @click="onCreateSave">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="inboundOpen" title="入库" width="560px" :close-on-click-modal="false">
    <el-form label-position="top">
      <el-form-item label="物料">
        <el-input v-model="inboundForm.materialLabel" disabled />
      </el-form-item>
      <el-form-item label="业务号（可选）">
        <el-input v-model="inboundForm.biz_no" autocomplete="off" />
      </el-form-item>
      <el-form-item label="入库数量">
        <el-input-number v-model="inboundForm.quantity_add" :min="1" :step="1" style="width: 100%" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="inboundOpen = false">取消</el-button>
      <el-button type="primary" :loading="inboundSaving" @click="onInboundSave">入库</el-button>
    </template>
  </el-dialog>
</template>
