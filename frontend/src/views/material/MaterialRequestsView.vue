<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import type { Material, MaterialRequest, UserLite } from '@/api/maintenance'
import { getAll } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const isAdmin = computed(() => auth.isAdmin)

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<MaterialRequest>(
  '/api/material-requests/',
)

const materials = ref<Material[]>([])
const users = ref<UserLite[]>([])

const materialNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const x of materials.value) m.set(x.id, `${x.code} ${x.name}`)
  return m
})

const materialStockMap = computed(() => {
  const m = new Map<number, number>()
  for (const x of materials.value) m.set(x.id, x.current_stock)
  return m
})

const userNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const u of users.value) m.set(u.id, u.username)
  return m
})

const statusLabelMap = new Map<string, string>([
  ['pending', '待审批'],
  ['approved', '已批准'],
  ['rejected', '已驳回'],
])

const dialogOpen = ref(false)
const saving = ref(false)
const form = reactive({
  material: null as number | null,
  quantity: 1,
  reason: '',
})

const selectedMaterial = computed(() => {
  if (!form.material) return null
  return materials.value.find((m) => m.id === form.material) || null
})

function onCreate() {
  form.material = null
  form.quantity = 1
  form.reason = ''
  dialogOpen.value = true
}

async function onSave() {
  if (!form.material) return ElMessage.error('请选择物料')
  if (!form.quantity || form.quantity <= 0) return ElMessage.error('请输入数量')
  const mat = selectedMaterial.value
  if (mat && form.quantity > mat.current_stock) return ElMessage.error(`申领数量超出库存（当前库存：${mat.current_stock}）`)
  saving.value = true
  try {
    await http.post('/api/material-requests/', {
      material: form.material,
      quantity: form.quantity,
      reason: form.reason.trim(),
    })
    ElMessage.success('已提交')
    dialogOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '提交失败')
  } finally {
    saving.value = false
  }
}

async function onRevoke(row: MaterialRequest) {
  try {
    await ElMessageBox.confirm('确认撤销该申领单？', '撤销确认', {
      confirmButtonText: '撤销',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await http.delete(`/api/material-requests/${row.id}/`)
    ElMessage.success('已撤销')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '撤销失败')
  }
}

async function onApprove(row: MaterialRequest) {
  try {
    await http.post(`/api/material-requests/${row.id}/approve/`)
    ElMessage.success('已批准并出库')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '审批失败')
  }
}

async function onReject(row: MaterialRequest) {
  try {
    const resp = await ElMessageBox.prompt('请输入驳回原因（可选）', '驳回申领', {
      confirmButtonText: '驳回',
      cancelButtonText: '取消',
      inputType: 'textarea',
    })
    await http.post(`/api/material-requests/${row.id}/reject/`, { reason: resp.value })
    ElMessage.success('已驳回')
    await fetch()
  } catch (e: any) {
    if (e?.action === 'cancel' || e?.action === 'close') return
    ElMessage.error(e?.response?.data?.detail || '驳回失败')
  }
}

async function loadRefs() {
  try {
    materials.value = await getAll<Material>('/api/materials/', {})
  } catch {
    materials.value = []
  }
  if (isAdmin.value) {
    try {
      users.value = await getAll<UserLite>('/api/users/', {})
    } catch {
      users.value = []
    }
  } else {
    users.value = []
  }
}

onMounted(() => {
  loadRefs()
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">物料申领</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索物料/原因" clearable style="width: 260px" />
          <el-button v-if="!isAdmin" :loading="loading" @click="onCreate">提交申领</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column label="物料" min-width="220">
        <template #default="{ row }">{{ materialNameMap.get(row.material) || row.material }}</template>
      </el-table-column>
      <el-table-column label="当前库存" width="110">
        <template #default="{ row }">{{ materialStockMap.get(row.material) ?? '-' }}</template>
      </el-table-column>
      <el-table-column prop="quantity" label="数量" width="100" />
      <el-table-column prop="status" label="状态" width="110">
        <template #default="{ row }">
          <el-tag v-if="row.status === 'approved'" type="success">{{ statusLabelMap.get(row.status) }}</el-tag>
          <el-tag v-else-if="row.status === 'rejected'" type="danger">{{ statusLabelMap.get(row.status) }}</el-tag>
          <el-tag v-else type="warning">{{ statusLabelMap.get(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column v-if="isAdmin" label="申领人" width="120">
        <template #default="{ row }">{{ (row.requested_by && userNameMap.get(row.requested_by)) || row.requested_by }}</template>
      </el-table-column>
      <el-table-column prop="reason" label="原因" min-width="220" />
      <el-table-column prop="rejected_reason" label="驳回原因" min-width="200" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <div v-if="isAdmin" style="display: flex; gap: 8px">
            <el-button size="small" type="success" :disabled="row.status !== 'pending'" @click="onApprove(row)">批准</el-button>
            <el-button size="small" type="danger" plain :disabled="row.status !== 'pending'" @click="onReject(row)">驳回</el-button>
          </div>
          <div v-else style="display: flex; gap: 8px">
            <el-button size="small" type="danger" plain :disabled="row.status !== 'pending'" @click="onRevoke(row)">
              撤销
            </el-button>
          </div>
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

  <el-dialog v-model="dialogOpen" title="提交物料申领" width="720px" :close-on-click-modal="false">
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="物料">
            <el-select v-model="form.material" filterable style="width: 100%">
              <el-option
                v-for="m in materials"
                :key="m.id"
                :label="`${m.code} ${m.name}（库存：${m.current_stock}${m.unit ? m.unit : ''}）`"
                :value="m.id"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="数量">
            <el-input-number v-model="form.quantity" :min="1" :max="selectedMaterial?.current_stock ?? undefined" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="原因（可选）">
            <el-input v-model="form.reason" type="textarea" :rows="4" />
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
