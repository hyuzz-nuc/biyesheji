<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { reactive, ref } from 'vue'

import { http } from '@/api/http'
import type { DeviceCategory } from '@/api/maintenance'
import { usePagedResource } from '@/composables/usePagedResource'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const { loading, items, count, page, pageSize, search, fetch, onSearch } = usePagedResource<DeviceCategory>(
  '/api/device-categories/',
)

const dialogOpen = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const saving = ref(false)

const form = reactive({
  id: null as number | null,
  code: '',
  name: '',
  device_type: '',
  standard_maintenance_cycle_days: 30 as number | null,
  safety_spec: '',
})

function resetForm() {
  form.id = null
  form.code = ''
  form.name = ''
  form.device_type = ''
  form.standard_maintenance_cycle_days = 30
  form.safety_spec = ''
}

function onCreate() {
  dialogMode.value = 'create'
  resetForm()
  dialogOpen.value = true
}

function onEdit(row: DeviceCategory) {
  dialogMode.value = 'edit'
  form.id = row.id
  form.code = row.code || ''
  form.name = row.name || ''
  form.device_type = row.device_type || ''
  form.standard_maintenance_cycle_days = row.standard_maintenance_cycle_days ?? 30
  form.safety_spec = row.safety_spec || ''
  dialogOpen.value = true
}

async function onDelete(row: DeviceCategory) {
  await ElMessageBox.confirm(`确认删除设备分类「${row.code} ${row.name}」？`, '删除确认', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  })
  await http.delete(`/api/device-categories/${row.id}/`)
  ElMessage.success('已删除')
  await fetch()
}

async function onSave() {
  if (!form.code.trim()) return ElMessage.error('请输入编码')
  if (!form.name.trim()) return ElMessage.error('请输入名称')
  if (!form.device_type.trim()) return ElMessage.error('请输入类型')

  const cycle = form.standard_maintenance_cycle_days ?? 30
  if (cycle <= 0) return ElMessage.error('维保周期必须大于 0')

  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await http.post('/api/device-categories/', {
        code: form.code.trim(),
        name: form.name.trim(),
        device_type: form.device_type.trim(),
        standard_maintenance_cycle_days: cycle,
        safety_spec: form.safety_spec,
        key_params_template: {},
      })
      ElMessage.success('已新增')
    } else {
      if (!form.id) return
      await http.patch(`/api/device-categories/${form.id}/`, {
        code: form.code.trim(),
        name: form.name.trim(),
        device_type: form.device_type.trim(),
        standard_maintenance_cycle_days: cycle,
        safety_spec: form.safety_spec,
      })
      ElMessage.success('已保存')
    }
    dialogOpen.value = false
    await fetch()
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="font-weight: 600">设备分类</div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索 code / name / type" clearable style="width: 260px" />
          <el-button v-if="auth.isAdmin" :loading="loading" @click="onCreate">新增</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="code" label="编码" width="120" />
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column prop="device_type" label="类型" width="120" />
      <el-table-column prop="standard_maintenance_cycle_days" label="维保周期(天)" width="120" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column v-if="auth.isAdmin" label="操作" width="160">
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
    :title="dialogMode === 'create' ? '新增设备分类' : '编辑设备分类'"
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
          <el-form-item label="类型">
            <el-input v-model="form.device_type" autocomplete="off" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="维保周期(天)">
            <el-input-number v-model="form.standard_maintenance_cycle_days" :min="1" :step="1" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="安全规范">
            <el-input v-model="form.safety_spec" type="textarea" :rows="4" />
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
