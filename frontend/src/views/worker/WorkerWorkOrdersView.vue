<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import type { Device, OperationExecution, ProcessTemplate, WorkOrder } from '@/api/maintenance'
import { getAll, listPaged } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<WorkOrder>('/api/work-orders/')

const devices = ref<Device[]>([])
const templates = ref<ProcessTemplate[]>([])

const deviceNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const d of devices.value) m.set(d.id, `${d.code} ${d.name}`)
  return m
})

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

const qcLabelMap = new Map<string, string>([
  ['pending', '未完成'],
  ['pass', '合格'],
  ['fail', '不合格'],
])

const dialogOpen = ref(false)
const saving = ref(false)
const form = reactive({
  code: '',
  device: null as number | null,
  work_order_type: 'maintenance',
  planned_end_time: null as string | null,
  process_template: null as number | null,
})

const filteredTemplates = computed(() => {
  const d = devices.value.find((x) => x.id === form.device)
  if (!d) return templates.value
  return templates.value.filter((t) => t.device_category === d.category)
})

const execOpen = ref(false)
const execLoading = ref(false)
const execItems = ref<OperationExecution[]>([])
const activeWorkOrder = ref<WorkOrder | null>(null)
const bindTemplateId = ref<number | null>(null)
const bindingTemplate = ref(false)
const completing = ref(false)
const progressEditing = ref(false)
const progressTarget = ref<number>(0)

const execTemplates = computed(() => {
  const wo = activeWorkOrder.value
  if (!wo) return []
  const d = devices.value.find((x) => x.id === wo.device)
  if (!d) return templates.value
  return templates.value.filter((t) => t.device_category === d.category)
})

const canComplete = computed(
  () => Boolean(activeWorkOrder.value?.process_template),
)

const currentProgress = computed(() => {
  const total = execItems.value.length
  if (total <= 0) return 0
  const done = execItems.value.filter((x) => x.qc_result === 'pass').length
  return Math.floor((done * 100) / total)
})

function resetForm() {
  form.code = ''
  form.device = null
  form.work_order_type = 'maintenance'
  form.planned_end_time = null
  form.process_template = null
}

function onCreate() {
  resetForm()
  dialogOpen.value = true
}

async function onSave() {
  if (!form.code.trim()) return ElMessage.error('请输入工单号')
  if (!form.device) return ElMessage.error('请选择设备')
  saving.value = true
  try {
    await http.post('/api/work-orders/', {
      code: form.code.trim(),
      device: form.device,
      work_order_type: form.work_order_type,
      planned_end_time: form.planned_end_time,
      process_template: form.process_template,
    })
    ElMessage.success('已创建')
    dialogOpen.value = false
    await fetch()
  } catch (e: any) {
    const msg = e?.response?.data?.device?.[0] || e?.response?.data?.detail || '创建失败'
    ElMessage.error(msg)
  } finally {
    saving.value = false
  }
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

async function onStart(row: WorkOrder) {
  try {
    await http.post(`/api/work-orders/${row.id}/start/`)
    ElMessage.success('已开始')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function loadExecutions(workOrderId: number) {
  const page = await listPaged<OperationExecution>('/api/operation-executions/', {
    page: 1,
    page_size: 200,
    work_order: workOrderId,
    ordering: 'id',
  })
  execItems.value = page.results
}

async function loadRefs() {
  try {
    const [ds, ts] = await Promise.all([
      getAll<Device>('/api/devices/', {}),
      getAll<ProcessTemplate>('/api/process-templates/', { status: 'enabled' }),
    ])
    devices.value = ds
    templates.value = ts
  } catch (e: any) {
    devices.value = []
    templates.value = []
    ElMessage.error(e?.response?.data?.detail || '基础数据加载失败')
  }
}

async function onOpenExecute(row: WorkOrder) {
  activeWorkOrder.value = row
  bindTemplateId.value = row.process_template
  execItems.value = []
  execOpen.value = true
  progressTarget.value = 0

  execLoading.value = true
  try {
    if (row.status === 'new') {
      await http.post(`/api/work-orders/${row.id}/start/`)
      await fetch()
    }
    const woResp = await http.get<WorkOrder>(`/api/work-orders/${row.id}/`)
    activeWorkOrder.value = woResp.data
    if (row.process_template) {
      await http.post(`/api/work-orders/${row.id}/init_executions/`)
      await loadExecutions(row.id)
      progressTarget.value = currentProgress.value
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载工序失败')
  } finally {
    execLoading.value = false
  }
}

async function onBindTemplate() {
  const wo = activeWorkOrder.value
  if (!wo) return
  if (!bindTemplateId.value) return ElMessage.error('请选择工艺模板')
  bindingTemplate.value = true
  try {
    const resp = await http.patch<WorkOrder>(`/api/work-orders/${wo.id}/`, {
      process_template: bindTemplateId.value,
    })
    activeWorkOrder.value = resp.data
    ElMessage.success('已绑定工艺模板')
    await http.post(`/api/work-orders/${wo.id}/init_executions/`)
    await loadExecutions(wo.id)
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '绑定失败')
  } finally {
    bindingTemplate.value = false
  }
}

async function onMarkPass(row: OperationExecution) {
  try {
    await http.patch(`/api/operation-executions/${row.id}/`, { qc_result: 'pass' })
    ElMessage.success('已完成')
    if (activeWorkOrder.value) {
      await loadExecutions(activeWorkOrder.value.id)
      progressTarget.value = currentProgress.value
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function onMarkFail(row: OperationExecution) {
  try {
    await http.patch(`/api/operation-executions/${row.id}/`, { qc_result: 'fail' })
    ElMessage.success('已标记不合格')
    if (activeWorkOrder.value) {
      await loadExecutions(activeWorkOrder.value.id)
      progressTarget.value = currentProgress.value
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function onCompleteWorkOrder() {
  const wo = activeWorkOrder.value
  if (!wo) return
  completing.value = true
  try {
    await http.post(`/api/work-orders/${wo.id}/complete/`, { force: true })
    ElMessage.success('已完工')
    execOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '完工失败')
  } finally {
    completing.value = false
  }
}

async function onApplyProgress() {
  const wo = activeWorkOrder.value
  if (!wo) return
  if (!wo.process_template) return ElMessage.error('请先绑定工艺模板')

  const total = execItems.value.length
  if (total <= 0) return ElMessage.error('暂无工序步骤')

  const minProgress = currentProgress.value
  const target = Math.max(minProgress, Math.min(100, Number(progressTarget.value || 0)))
  progressTarget.value = target

  const done = execItems.value.filter((x) => x.qc_result === 'pass').length
  const targetDone = Math.ceil((target * total) / 100)
  const need = targetDone - done
  if (need <= 0) return ElMessage.success('进度已更新')

  const toMark = execItems.value.filter((x) => x.qc_result !== 'pass').slice(0, need)
  if (toMark.length <= 0) return ElMessage.success('进度已更新')

  progressEditing.value = true
  try {
    for (const x of toMark) {
      await http.patch(`/api/operation-executions/${x.id}/`, { qc_result: 'pass' })
    }
    await loadExecutions(wo.id)
    progressTarget.value = currentProgress.value
    ElMessage.success('进度已更新')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '进度更新失败')
  } finally {
    progressEditing.value = false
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
        <div style="font-weight: 600">我的工单</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索工单号 / 设备" clearable style="width: 260px" />
          <el-button :loading="loading" @click="onCreate">新建工单</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="工单号" width="160" />
      <el-table-column label="设备" min-width="220">
        <template #default="{ row }">{{ deviceNameMap.get(row.device) || row.device }}</template>
      </el-table-column>
      <el-table-column prop="work_order_type" label="类型" width="120">
        <template #default="{ row }">{{ typeLabelMap.get(row.work_order_type) || row.work_order_type }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="120">
        <template #default="{ row }">{{ statusLabelMap.get(row.status) || row.status }}</template>
      </el-table-column>
      <el-table-column prop="planned_end_time" label="计划结束" width="190" />
      <el-table-column label="操作" width="260">
        <template #default="{ row }">
          <el-button size="small" type="primary" :disabled="row.status !== 'new'" @click="onStart(row)">开始</el-button>
          <el-button
            size="small"
            :disabled="row.status === 'to_accept' || row.status === 'completed' || row.status === 'closed'"
            @click="onOpenExecute(row)"
            >执行</el-button
          >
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

  <el-dialog v-model="dialogOpen" title="新建工单" width="720px" :close-on-click-modal="false">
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
          <el-form-item label="工艺模板（可选）">
            <el-select v-model="form.process_template" filterable clearable style="width: 100%">
              <el-option
                v-for="t in filteredTemplates"
                :key="t.id"
                :label="`${t.code} ${t.name} ${t.version}`"
                :value="t.id"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="计划结束时间">
            <el-date-picker v-model="form.planned_end_time" type="datetime" value-format="YYYY-MM-DDTHH:mm:ssZ" style="width: 100%" />
          </el-form-item>
        </el-col>
      </el-row>
    </el-form>
    <template #footer>
      <el-button @click="dialogOpen = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">创建</el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="execOpen" title="工单执行" size="720px">
    <div v-loading="execLoading">
      <el-descriptions v-if="activeWorkOrder" :column="1" border>
        <el-descriptions-item label="工单号">{{ activeWorkOrder.code }}</el-descriptions-item>
        <el-descriptions-item label="设备">{{ deviceNameMap.get(activeWorkOrder.device) || activeWorkOrder.device }}</el-descriptions-item>
        <el-descriptions-item label="类型">
          {{ typeLabelMap.get(activeWorkOrder.work_order_type) || activeWorkOrder.work_order_type }}
        </el-descriptions-item>
        <el-descriptions-item label="状态">{{ statusLabelMap.get(activeWorkOrder.status) || activeWorkOrder.status }}</el-descriptions-item>
      </el-descriptions>

      <el-card style="margin-top: 12px" shadow="never">
        <template #header>
          <div style="display: flex; justify-content: space-between; align-items: center">
            <div style="font-weight: 600">工序步骤</div>
            <div style="display: flex; gap: 8px">
              <div style="display: flex; align-items: center; gap: 8px">
                <div style="min-width: 80px">进度：{{ currentProgress }}%</div>
                <el-input-number
                  v-model="progressTarget"
                  :min="currentProgress"
                  :max="100"
                  :disabled="!activeWorkOrder?.process_template"
                  style="width: 140px"
                />
                <el-button :disabled="!activeWorkOrder?.process_template" :loading="progressEditing" @click="onApplyProgress">
                  更新进度
                </el-button>
              </div>
              <el-button type="primary" :disabled="!canComplete" :loading="completing" @click="onCompleteWorkOrder">
                完工
              </el-button>
            </div>
          </div>
        </template>

        <div v-if="activeWorkOrder && !activeWorkOrder.process_template" style="display: flex; gap: 8px; align-items: center">
          <el-select v-model="bindTemplateId" filterable style="width: 420px">
            <el-option v-for="t in execTemplates" :key="t.id" :label="`${t.code} ${t.name} ${t.version}`" :value="t.id" />
          </el-select>
          <el-button type="primary" :loading="bindingTemplate" @click="onBindTemplate">绑定模板</el-button>
        </div>

        <el-table :data="execItems" size="small" style="width: 100%; margin-top: 12px">
          <el-table-column type="index" label="#" width="60" />
          <el-table-column prop="operation_content" label="工序内容" min-width="280" />
          <el-table-column label="状态" width="120">
            <template #default="{ row }">
              <el-tag v-if="row.qc_result === 'pass'" type="success">{{ qcLabelMap.get(row.qc_result) }}</el-tag>
              <el-tag v-else-if="row.qc_result === 'fail'" type="danger">{{ qcLabelMap.get(row.qc_result) }}</el-tag>
              <el-tag v-else type="warning">{{ qcLabelMap.get(row.qc_result) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="actual_time" label="完成时间" width="190" />
          <el-table-column label="操作" width="180">
            <template #default="{ row }">
              <el-button size="small" type="primary" :disabled="row.qc_result === 'pass'" @click="onMarkPass(row)">
                完成
              </el-button>
              <el-button size="small" type="danger" plain :disabled="row.qc_result === 'pass'" @click="onMarkFail(row)">
                不合格
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>
  </el-drawer>
</template>

