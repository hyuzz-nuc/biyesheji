<script setup lang="ts">
import { ElMessage, ElMessageBox, ElNotification } from 'element-plus'
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

import type { Device, OperationExecution, UserLite, WorkOrder } from '@/api/maintenance'
import { getAll, listPaged } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<WorkOrder>('/api/work-orders/')

const devices = ref<Device[]>([])
const deviceNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const d of devices.value) m.set(d.id, `${d.code} ${d.name}`)
  return m
})

const workers = ref<UserLite[]>([])
const workerNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const u of workers.value) m.set(u.id, u.username)
  return m
})

async function loadDevices() {
  try {
    devices.value = await getAll<Device>('/api/devices/', {})
  } catch (e: any) {
    devices.value = []
    ElMessage.error(e?.response?.data?.detail || '设备列表加载失败')
  }
}

async function loadWorkers() {
  try {
    const us = await getAll<UserLite>('/api/users/', {})
    workers.value = us.filter((u) => !u.is_staff)
  } catch (e: any) {
    workers.value = []
    ElMessage.error(e?.response?.data?.detail || '工人列表加载失败')
  }
}

const statusLabelMap = new Map<string, string>([
  ['new', '新建'],
  ['in_progress', '进行中'],
  ['to_accept', '待验收'],
  ['completed', '已完成'],
  ['closed', '已关闭'],
])

const typeLabelMap = new Map<string, string>([
  ['maintenance', '维保'],
  ['inspection', '点检'],
  ['repair', '维修'],
])

const dialogOpen = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const saving = ref(false)

const detailOpen = ref(false)
const detailLoading = ref(false)
const detailWorkOrder = ref<WorkOrder | null>(null)
const failedExecutions = ref<OperationExecution[]>([])
const rejecting = ref(false)
const accepting = ref(false)
const rejectReason = ref('')

let pollTimer: ReturnType<typeof setInterval> | null = null
const lastSeenId = ref<number | null>(null)

const form = reactive({
  id: null as number | null,
  code: '',
  device: null as number | null,
  work_order_type: 'maintenance',
  status: 'new',
  planned_end_time: null as string | null,
})

function resetForm() {
  form.id = null
  form.code = ''
  form.device = null
  form.work_order_type = 'maintenance'
  form.status = 'new'
  form.planned_end_time = null
}

function clearPoll() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function pollLatest() {
  try {
    const pageResp = await listPaged<WorkOrder>('/api/work-orders/', { page: 1, page_size: 1, ordering: '-id' })
    const latest = pageResp.results[0]
    if (!latest) return

    if (lastSeenId.value == null) {
      lastSeenId.value = latest.id
      return
    }

    if (latest.id > lastSeenId.value) {
      lastSeenId.value = latest.id
      ElNotification({
        title: '新工单',
        message: `工单「${latest.code}」已创建`,
        type: 'success',
        duration: 3000,
      })
    }
  } catch {
  }
}

function onCreate() {
  dialogMode.value = 'create'
  resetForm()
  dialogOpen.value = true
}

function onEdit(row: WorkOrder) {
  dialogMode.value = 'edit'
  form.id = row.id
  form.code = row.code
  form.device = row.device
  form.work_order_type = row.work_order_type
  form.status = row.status
  form.planned_end_time = row.planned_end_time
  dialogOpen.value = true
}

async function onDelete(row: WorkOrder) {
  try {
    await ElMessageBox.confirm(`确认删除工单「${row.code}」？`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  try {
    await http.delete(`/api/work-orders/${row.id}/`)
    ElMessage.success('已删除')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

async function onSave() {
  if (!form.code.trim()) return ElMessage.error('请输入工单号')
  if (!form.device) return ElMessage.error('请选择设备')

  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await http.post('/api/work-orders/', {
        code: form.code.trim(),
        device: form.device,
        work_order_type: form.work_order_type,
        status: form.status,
        planned_end_time: form.planned_end_time,
      })
      ElMessage.success('已新增')
    } else {
      if (!form.id) return
      await http.patch(`/api/work-orders/${form.id}/`, {
        code: form.code.trim(),
        device: form.device,
        work_order_type: form.work_order_type,
        status: form.status,
        planned_end_time: form.planned_end_time,
      })
      ElMessage.success('已保存')
    }
    dialogOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function loadFailedExecutions(workOrderId: number) {
  const pageResp = await listPaged<OperationExecution>('/api/operation-executions/', {
    page: 1,
    page_size: 200,
    work_order: workOrderId,
    qc_result: 'fail',
    ordering: 'id',
  })
  failedExecutions.value = pageResp.results
}

async function onOpenDetail(row: WorkOrder) {
  detailOpen.value = true
  detailWorkOrder.value = row
  failedExecutions.value = []
  rejectReason.value = ''

  detailLoading.value = true
  try {
    const woResp = await http.get<WorkOrder>(`/api/work-orders/${row.id}/`)
    detailWorkOrder.value = woResp.data
    await loadFailedExecutions(row.id)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载详情失败')
  } finally {
    detailLoading.value = false
  }
}

const canReview = computed(() => detailWorkOrder.value?.status === 'to_accept')

async function onAccept() {
  const wo = detailWorkOrder.value
  if (!wo) return
  accepting.value = true
  try {
    await http.post(`/api/work-orders/${wo.id}/accept/`, {})
    ElMessage.success('已验收通过')
    detailOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '验收失败')
  } finally {
    accepting.value = false
  }
}

async function onReject() {
  const wo = detailWorkOrder.value
  if (!wo) return
  rejecting.value = true
  try {
    await http.post(`/api/work-orders/${wo.id}/reject/`, { reason: rejectReason.value })
    ElMessage.success('已驳回重开')
    detailOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '驳回失败')
  } finally {
    rejecting.value = false
  }
}

onMounted(() => {
  loadDevices()
  loadWorkers()
  pollLatest()
  clearPoll()
  pollTimer = setInterval(async () => {
    await pollLatest()
    await fetch()
  }, 5000)
})

onUnmounted(() => {
  clearPoll()
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">工单</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索工单号 / 设备" clearable style="width: 260px" />
          <el-button :loading="loading" @click="onCreate">新增</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="工单号" width="140" />
      <el-table-column label="设备" min-width="200">
        <template #default="{ row }">{{ deviceNameMap.get(row.device) || row.device }}</template>
      </el-table-column>
      <el-table-column prop="owner" label="负责人" width="140">
        <template #default="{ row }">{{ (row.owner && workerNameMap.get(row.owner)) || row.owner || '-' }}</template>
      </el-table-column>
      <el-table-column prop="work_order_type" label="类型" width="120">
        <template #default="{ row }">{{ typeLabelMap.get(row.work_order_type) || row.work_order_type }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="120">
        <template #default="{ row }">{{ statusLabelMap.get(row.status) || row.status }}</template>
      </el-table-column>
      <el-table-column label="进度" width="220">
        <template #default="{ row }">
          <div style="display: flex; align-items: center; gap: 10px">
            <el-progress :percentage="row.progress || 0" style="width: 140px" />
            <div style="width: 60px; text-align: right; font-size: 12px; color: #64748b">
              {{ (row.execution_done || 0) + '/' + (row.execution_total || 0) }}
            </div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="planned_end_time" label="计划结束" width="190" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" @click="onOpenDetail(row)">详情</el-button>
          <el-button size="small" @click="onEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" plain @click="onDelete(row)">删除</el-button>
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

  <el-dialog
    v-model="dialogOpen"
    :title="dialogMode === 'create' ? '新增工单' : '编辑工单'"
    width="640px"
    :close-on-click-modal="false"
  >
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="工单号">
            <el-input v-model="form.code" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="设备">
            <el-select v-model="form.device" filterable style="width: 100%">
              <el-option v-for="d in devices" :key="d.id" :label="`${d.code} ${d.name}`" :value="d.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="类型">
            <el-select v-model="form.work_order_type" style="width: 100%">
              <el-option label="维保" value="maintenance" />
              <el-option label="点检" value="inspection" />
              <el-option label="维修" value="repair" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="状态">
            <el-select v-model="form.status" style="width: 100%">
              <el-option label="新建" value="new" />
              <el-option label="进行中" value="in_progress" />
              <el-option label="待验收" value="to_accept" />
              <el-option label="已完成" value="completed" />
              <el-option label="已关闭" value="closed" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="计划结束时间">
            <el-date-picker
              v-model="form.planned_end_time"
              type="datetime"
              value-format="YYYY-MM-DDTHH:mm:ssZ"
              style="width: 100%"
            />
          </el-form-item>
        </el-col>
      </el-row>
    </el-form>
    <template #footer>
      <el-button @click="dialogOpen = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="detailOpen" title="工单详情" size="760px">
    <div v-loading="detailLoading">
      <el-descriptions v-if="detailWorkOrder" :column="2" border>
        <el-descriptions-item label="工单号">{{ detailWorkOrder.code }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ statusLabelMap.get(detailWorkOrder.status) || detailWorkOrder.status }}</el-descriptions-item>
        <el-descriptions-item label="设备">
          {{ deviceNameMap.get(detailWorkOrder.device) || detailWorkOrder.device }}
        </el-descriptions-item>
        <el-descriptions-item label="负责人">
          {{ (detailWorkOrder.owner && workerNameMap.get(detailWorkOrder.owner)) || detailWorkOrder.owner || '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="上次驳回原因" :span="2">
          {{ detailWorkOrder.rejected_reason || '-' }}
        </el-descriptions-item>
      </el-descriptions>

      <el-divider content-position="left">不合格步骤</el-divider>
      <el-table :data="failedExecutions" style="width: 100%">
        <el-table-column prop="operation_content" label="工序" min-width="240" />
        <el-table-column prop="executor" label="执行人" width="140">
          <template #default="{ row }">{{ (row.executor && workerNameMap.get(row.executor)) || row.executor || '-' }}</template>
        </el-table-column>
        <el-table-column prop="actual_time" label="时间" width="190" />
      </el-table>

      <el-divider content-position="left">验收操作</el-divider>
      <el-form label-position="top">
        <el-form-item label="驳回原因（可选）">
          <el-input v-model="rejectReason" type="textarea" :rows="3" :disabled="!canReview" />
        </el-form-item>
        <div style="display: flex; justify-content: flex-end; gap: 8px">
          <el-button type="danger" plain :disabled="!canReview" :loading="rejecting" @click="onReject">驳回重开</el-button>
          <el-button type="primary" :disabled="!canReview" :loading="accepting" @click="onAccept">验收通过</el-button>
        </div>
      </el-form>
    </div>
  </el-drawer>
</template>
