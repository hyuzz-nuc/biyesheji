<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

import type { Alert } from '@/api/maintenance'
import { http } from '@/api/http'
import { usePagedResource } from '@/composables/usePagedResource'
import { useAuthStore } from '@/stores/auth'

const { loading, items, count, page, pageSize, search, onSearch, fetch } = usePagedResource<Alert>('/api/alerts/')

const wsStatus = ref<'disconnected' | 'connected'>('disconnected')
const auth = useAuthStore()
let ws: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null
const alive = ref(true)

const canManage = computed(() => auth.isAdmin)

const strategyOpen = ref(false)
const strategyLoading = ref(false)
const strategyAlert = ref<Alert | null>(null)
const strategyForm = reactive({
  quantity_add: 10,
  biz_no: '',
})

async function onResolve(id: number) {
  try {
    await http.post(`/api/alerts/${id}/resolve/`)
    ElMessage.success('已处理')
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function onRecompute() {
  try {
    const resp = await http.post('/api/alerts/recompute/')
    ElMessage.success(`生成/更新 ${resp.data.created + resp.data.updated} 条，自动关闭 ${resp.data.resolved} 条`)
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

function openStrategy(row: Alert) {
  strategyAlert.value = row
  strategyForm.quantity_add = 10
  strategyForm.biz_no = `ALERT:${row.id}`
  strategyOpen.value = true
}

async function onApplyStrategy() {
  if (!strategyAlert.value) return
  strategyLoading.value = true
  try {
    await http.post(`/api/alerts/${strategyAlert.value.id}/apply_strategy/`, {
      quantity_add: strategyForm.quantity_add,
      biz_no: strategyForm.biz_no || undefined,
    })
    ElMessage.success('已执行策略')
    strategyOpen.value = false
    await fetch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '执行失败')
  } finally {
    strategyLoading.value = false
  }
}

function clearReconnect() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
}

function clearPoll() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

function connectWs() {
  if (!auth.accessToken) return
  clearReconnect()
  ws?.close()
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  const url = `${proto}://${location.host}/ws/alerts/?token=${encodeURIComponent(auth.accessToken)}`
  ws = new WebSocket(url)
  ws.onopen = () => {
    wsStatus.value = 'connected'
  }
  ws.onclose = () => {
    wsStatus.value = 'disconnected'
    if (!alive.value) return
    reconnectTimer = setTimeout(() => {
      if (!alive.value) return
      connectWs()
    }, 2000)
  }
  ws.onmessage = async () => {
    await fetch()
  }
  ws.onerror = () => {
    ws?.close()
  }
}

function startPoll() {
  clearPoll()
  pollTimer = setInterval(async () => {
    if (!alive.value) return
    if (wsStatus.value === 'connected') return
    await fetch()
  }, 8000)
}

onMounted(() => {
  connectWs()
  startPoll()
})

onUnmounted(() => {
  alive.value = false
  clearReconnect()
  clearPoll()
  ws?.close()
  ws = null
})
</script>

<template>
  <el-card>
    <template #header>
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div style="display: flex; align-items: center; gap: 10px">
          <div style="font-weight: 600">告警中心</div>
          <el-tag v-if="wsStatus === 'connected'" type="success">实时已连接</el-tag>
          <el-tag v-else type="info">实时未连接</el-tag>
        </div>
        <div style="display: flex; gap: 8px">
          <el-input v-model="search" placeholder="搜索告警内容" clearable style="width: 260px" />
          <el-button :loading="loading" @click="onSearch">查询</el-button>
          <el-button type="primary" :loading="loading" @click="onRecompute">重新计算</el-button>
        </div>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" style="width: 100%">
      <el-table-column prop="level" label="等级" width="110" />
      <el-table-column prop="alert_type" label="类型" width="160" />
      <el-table-column prop="message" label="内容" min-width="420" />
      <el-table-column prop="resolved" label="状态" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.resolved" type="success">已处理</el-tag>
          <el-tag v-else type="warning">未处理</el-tag>
        </template>
      </el-table-column>
      <el-table-column v-if="canManage" label="操作" width="240">
        <template #default="{ row }">
          <div style="display: flex; gap: 8px">
            <el-button size="small" type="primary" :disabled="row.resolved" @click="onResolve(row.id)">标记已处理</el-button>
            <el-button
              v-if="row.alert_type === 'material_low_stock'"
              size="small"
              type="success"
              plain
              :disabled="row.resolved"
              @click="openStrategy(row)"
            >
              补库存并解决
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

  <el-dialog v-model="strategyOpen" title="库存告警解决策略" width="560px" :close-on-click-modal="false">
    <el-form label-position="top">
      <el-form-item label="入库数量">
        <el-input-number v-model="strategyForm.quantity_add" :min="1" style="width: 100%" />
      </el-form-item>
      <el-form-item label="业务单号（可选）">
        <el-input v-model="strategyForm.biz_no" placeholder="例如：ALERT:123" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="strategyOpen = false">取消</el-button>
      <el-button type="primary" :loading="strategyLoading" @click="onApplyStrategy">执行</el-button>
    </template>
  </el-dialog>
</template>
