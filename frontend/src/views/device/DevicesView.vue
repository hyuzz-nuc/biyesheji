<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import type { Device, DeviceCategory, UserLite } from '@/api/maintenance'
import { getAll } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'
import { useAuthStore } from '@/stores/auth'

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<Device>('/api/devices/')

const auth = useAuthStore()
const categories = ref<DeviceCategory[]>([])
const categoryNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const c of categories.value) m.set(c.id, c.name)
  return m
})

const workers = ref<UserLite[]>([])
const workerNameMap = computed(() => {
  const m = new Map<number, string>()
  for (const u of workers.value) m.set(u.id, u.username)
  return m
})

const statusLabelMap = new Map<string, string>([
  ['in_use', '在用'],
  ['stopped', '停用'],
  ['maintenance', '检修'],
  ['scrapped', '报废'],
])

const dialogOpen = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const saving = ref(false)

const form = reactive({
  id: null as number | null,
  code: '',
  name: '',
  category: null as number | null,
  owner: null as number | null,
  status: 'in_use',
  spec_model: '',
  manufacturer: '',
  commissioned_date: null as string | null,
  next_planned_maintenance_date: null as string | null,
})

function resetForm() {
  form.id = null
  form.code = ''
  form.name = ''
  form.category = null
  form.owner = null
  form.status = 'in_use'
  form.spec_model = ''
  form.manufacturer = ''
  form.commissioned_date = null
  form.next_planned_maintenance_date = null
}

async function loadCategories() {
  try {
    categories.value = await getAll<DeviceCategory>('/api/device-categories/', {})
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载设备分类失败')
  }
}

async function loadWorkers() {
  if (!auth.isAdmin) {
    workers.value = []
    return
  }
  try {
    const us = await getAll<UserLite>('/api/users/', {})
    workers.value = us.filter((u) => !u.is_staff)
  } catch (e: any) {
    workers.value = []
    ElMessage.error(e?.response?.data?.detail || '加载工人列表失败')
  }
}

function onCreate() {
  dialogMode.value = 'create'
  resetForm()
  dialogOpen.value = true
}

function onEdit(row: Device) {
  dialogMode.value = 'edit'
  form.id = row.id
  form.code = row.code
  form.name = row.name
  form.category = row.category
  form.owner = row.owner
  form.status = row.status
  form.spec_model = row.spec_model || ''
  form.manufacturer = row.manufacturer || ''
  form.commissioned_date = row.commissioned_date
  form.next_planned_maintenance_date = row.next_planned_maintenance_date
  dialogOpen.value = true
}

async function onDelete(row: Device) {
  await ElMessageBox.confirm(`确认删除设备「${row.code} ${row.name}」？`, '删除确认', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  })
  await http.delete(`/api/devices/${row.id}/`)
  ElMessage.success('已删除')
  await fetch()
}

async function onSave() {
  if (!form.code.trim()) return ElMessage.error('请输入编码')
  if (!form.name.trim()) return ElMessage.error('请输入名称')
  if (!form.category) return ElMessage.error('请选择分类')

  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await http.post('/api/devices/', {
        code: form.code.trim(),
        name: form.name.trim(),
        category: form.category,
        owner: form.owner,
        status: form.status,
        spec_model: form.spec_model,
        manufacturer: form.manufacturer,
        commissioned_date: form.commissioned_date,
        next_planned_maintenance_date: form.next_planned_maintenance_date,
        technical_params: {},
      })
      ElMessage.success('已新增')
    } else {
      if (!form.id) return
      await http.patch(`/api/devices/${form.id}/`, {
        code: form.code.trim(),
        name: form.name.trim(),
        category: form.category,
        owner: form.owner,
        status: form.status,
        spec_model: form.spec_model,
        manufacturer: form.manufacturer,
        commissioned_date: form.commissioned_date,
        next_planned_maintenance_date: form.next_planned_maintenance_date,
      })
      ElMessage.success('已保存')
    }
    dialogOpen.value = false
    await fetch()
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadCategories()
  loadWorkers()
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">设备台账</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索 code / name / 型号 / 厂家" clearable style="width: 280px" />
          <el-button :loading="loading" @click="onCreate">新增</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="编码" width="120" />
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column label="分类" width="160">
        <template #default="{ row }">{{ categoryNameMap.get(row.category) || row.category }}</template>
      </el-table-column>
      <el-table-column v-if="auth.isAdmin" label="负责人" width="160">
        <template #default="{ row }">{{ (row.owner && workerNameMap.get(row.owner)) || row.owner || '-' }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="120">
        <template #default="{ row }">{{ statusLabelMap.get(row.status) || row.status }}</template>
      </el-table-column>
      <el-table-column prop="next_planned_maintenance_date" label="下次维保" width="140" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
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
    :title="dialogMode === 'create' ? '新增设备' : '编辑设备'"
    width="640px"
    :close-on-click-modal="false"
  >
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="编码">
            <el-input v-model="form.code" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="名称">
            <el-input v-model="form.name" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="分类">
            <el-select v-model="form.category" filterable style="width: 100%">
              <el-option v-for="c in categories" :key="c.id" :label="`${c.code} ${c.name}`" :value="c.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col v-if="auth.isAdmin" :span="12">
          <el-form-item label="负责人（工人）">
            <el-select v-model="form.owner" filterable clearable style="width: 100%">
              <el-option v-for="u in workers" :key="u.id" :label="u.username" :value="u.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="状态">
            <el-select v-model="form.status" style="width: 100%">
              <el-option label="在用" value="in_use" />
              <el-option label="停用" value="stopped" />
              <el-option label="检修" value="maintenance" />
              <el-option label="报废" value="scrapped" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="型号">
            <el-input v-model="form.spec_model" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="厂家">
            <el-input v-model="form.manufacturer" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="投产日期">
            <el-date-picker v-model="form.commissioned_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="下次维保日期">
            <el-date-picker
              v-model="form.next_planned_maintenance_date"
              type="date"
              value-format="YYYY-MM-DD"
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
</template>
