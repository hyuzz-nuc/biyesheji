<script setup lang="ts">
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

import type { Alert, Material, WorkOrder } from '@/api/maintenance'
import { getAnalytics, listPaged } from '@/api/maintenance'
import { useAuthStore } from '@/stores/auth'

const loading = ref(false)
const lowStockCount = ref(0)
const unresolvedAlertCount = ref(0)
const openWorkOrderCount = ref(0)
const workOrderByStatus = ref<Array<{ status: string; count: number }>>([])
const unresolvedAlertByType = ref<Array<{ alert_type: string; count: number }>>([])
const unresolvedAlertByLevel = ref<Array<{ level: string; count: number }>>([])
const lowStockMaterials = ref<Material[]>([])
const recentWorkOrders = ref<WorkOrder[]>([])

const workOrderBarEl = ref<HTMLDivElement | null>(null)
const alertTypePieEl = ref<HTMLDivElement | null>(null)
const alertLevelPieEl = ref<HTMLDivElement | null>(null)
const lowStockBarEl = ref<HTMLDivElement | null>(null)
const recentProgressBarEl = ref<HTMLDivElement | null>(null)

let workOrderBar: echarts.ECharts | null = null
let alertTypePie: echarts.ECharts | null = null
let alertLevelPie: echarts.ECharts | null = null
let lowStockBar: echarts.ECharts | null = null
let recentProgressBar: echarts.ECharts | null = null

const zoomOpen = ref(false)
const zoomTitle = ref('')
const zoomEl = ref<HTMLDivElement | null>(null)
let zoomChart: echarts.ECharts | null = null
let zoomOption: echarts.EChartsOption | null = null

let workOrderBarOption: echarts.EChartsOption | null = null
let alertTypePieOption: echarts.EChartsOption | null = null
let alertLevelPieOption: echarts.EChartsOption | null = null
let lowStockBarOption: echarts.EChartsOption | null = null
let recentProgressBarOption: echarts.EChartsOption | null = null

const auth = useAuthStore()
let ws: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null
const alive = ref(true)

const statusLabelMap = new Map<string, string>([
  ['new', '新建'],
  ['in_progress', '进行中'],
  ['to_accept', '待验收'],
  ['completed', '已完成'],
  ['closed', '已关闭'],
])

const alertTypeLabelMap = new Map<string, string>([
  ['device_maintenance_due', '设备维保到期'],
  ['work_order_overdue', '工单超时'],
  ['material_low_stock', '库存不足'],
])

const alertLevelLabelMap = new Map<string, string>([
  ['info', '提示'],
  ['warning', '警告'],
  ['critical', '严重'],
])

async function refresh() {
  if (loading.value) return
  loading.value = true
  try {
    const [data, materialsPage, workOrdersPage, alertsPage] = await Promise.all([
      getAnalytics(),
      listPaged<Material>('/api/materials/', { page: 1, page_size: 200, ordering: 'current_stock' }),
      listPaged<WorkOrder>('/api/work-orders/', { page: 1, page_size: 10, ordering: '-updated_at' }),
      listPaged<Alert>('/api/alerts/', { page: 1, page_size: 1, resolved: false }),
    ])
    lowStockCount.value = data.lowStockCount
    workOrderByStatus.value = data.workOrderByStatus
    unresolvedAlertByType.value = data.unresolvedAlertByType
    unresolvedAlertByLevel.value = data.unresolvedAlertByLevel
    lowStockMaterials.value = materialsPage.results
      .filter((m) => m.current_stock < m.safety_stock)
      .sort((a, b) => (b.safety_stock - b.current_stock) - (a.safety_stock - a.current_stock))
      .slice(0, 10)
    recentWorkOrders.value = workOrdersPage.results
    unresolvedAlertCount.value = alertsPage.count
    openWorkOrderCount.value = data.workOrderByStatus
      .filter((x) => x.status !== 'completed' && x.status !== 'closed')
      .reduce((sum, x) => sum + x.count, 0)

    const barLabels = data.workOrderByStatus.map((x) => statusLabelMap.get(x.status) || x.status)
    const barValues = data.workOrderByStatus.map((x) => x.count)
    workOrderBarOption = {
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: barLabels },
      yAxis: { type: 'value' },
      series: [{ type: 'bar', data: barValues, itemStyle: { borderRadius: [6, 6, 0, 0] } }],
    }
    workOrderBar?.setOption(workOrderBarOption)

    const typePieData = data.unresolvedAlertByType.map((x) => ({
      name: alertTypeLabelMap.get(x.alert_type) || x.alert_type,
      value: x.count,
    }))
    alertTypePieOption = {
      tooltip: { trigger: 'item' },
      series: [{ type: 'pie', radius: ['45%', '72%'], data: typePieData }],
    }
    alertTypePie?.setOption(alertTypePieOption)

    const levelPieData = data.unresolvedAlertByLevel.map((x) => ({
      name: alertLevelLabelMap.get(x.level) || x.level,
      value: x.count,
    }))
    alertLevelPieOption = {
      tooltip: { trigger: 'item' },
      series: [{ type: 'pie', radius: ['45%', '72%'], data: levelPieData }],
    }
    alertLevelPie?.setOption(alertLevelPieOption)

    const lowStockLabels = lowStockMaterials.value.map((m) => `${m.code} ${m.name}`)
    const lowStockValues = lowStockMaterials.value.map((m) => Math.max(0, m.safety_stock - m.current_stock))
    lowStockBarOption = {
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: lowStockLabels, axisLabel: { interval: 0, rotate: 25 } },
      yAxis: { type: 'value' },
      series: [{ type: 'bar', data: lowStockValues, itemStyle: { borderRadius: [6, 6, 0, 0] } }],
    }
    lowStockBar?.setOption(lowStockBarOption)

    const recentLabels = recentWorkOrders.value.map((x) => x.code)
    const recentValues = recentWorkOrders.value.map((x) => x.progress || 0)
    recentProgressBarOption = {
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: recentLabels, axisLabel: { interval: 0, rotate: 20 } },
      yAxis: { type: 'value', max: 100 },
      series: [{ type: 'bar', data: recentValues, itemStyle: { borderRadius: [6, 6, 0, 0] } }],
    }
    recentProgressBar?.setOption(recentProgressBarOption)
  } catch (e: any) {
    lowStockCount.value = 0
    unresolvedAlertCount.value = 0
    openWorkOrderCount.value = 0
    workOrderByStatus.value = []
    unresolvedAlertByType.value = []
    unresolvedAlertByLevel.value = []
    lowStockMaterials.value = []
    recentWorkOrders.value = []
    ElMessage.error(e?.response?.data?.detail || '仪表盘加载失败')
  } finally {
    loading.value = false
  }
}

async function refreshAndRedraw() {
  await refresh()
  await nextTick()
  onResize()
}

function openZoom(title: string, option: echarts.EChartsOption | null) {
  if (!option) return
  zoomTitle.value = title
  zoomOption = option
  zoomOpen.value = true
}

function onResize() {
  workOrderBar?.resize()
  alertTypePie?.resize()
  alertLevelPie?.resize()
  lowStockBar?.resize()
  recentProgressBar?.resize()
  zoomChart?.resize()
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
  ws.onmessage = async () => {
    await refreshAndRedraw()
  }
  ws.onclose = () => {
    if (!alive.value) return
    reconnectTimer = setTimeout(() => {
      if (!alive.value) return
      connectWs()
    }, 2000)
  }
  ws.onerror = () => {
    ws?.close()
  }
}

function startPoll() {
  clearPoll()
  pollTimer = setInterval(async () => {
    if (!alive.value) return
    await refreshAndRedraw()
  }, 15000)
}

onMounted(async () => {
  if (workOrderBarEl.value) workOrderBar = echarts.init(workOrderBarEl.value)
  if (alertTypePieEl.value) alertTypePie = echarts.init(alertTypePieEl.value)
  if (alertLevelPieEl.value) alertLevelPie = echarts.init(alertLevelPieEl.value)
  if (lowStockBarEl.value) lowStockBar = echarts.init(lowStockBarEl.value)
  if (recentProgressBarEl.value) recentProgressBar = echarts.init(recentProgressBarEl.value)
  window.addEventListener('resize', onResize)
  connectWs()
  startPoll()
  await refreshAndRedraw()
})

onUnmounted(() => {
  alive.value = false
  clearReconnect()
  clearPoll()
  ws?.close()
  ws = null
  window.removeEventListener('resize', onResize)
  workOrderBar?.dispose()
  alertTypePie?.dispose()
  alertLevelPie?.dispose()
  lowStockBar?.dispose()
  recentProgressBar?.dispose()
})

watch(
  zoomOpen,
  async (open) => {
    if (!open) {
      zoomChart?.dispose()
      zoomChart = null
      zoomOption = null
      return
    }
    await nextTick()
    if (!zoomEl.value || !zoomOption) return
    zoomChart?.dispose()
    zoomChart = echarts.init(zoomEl.value)
    zoomChart.setOption(zoomOption)
    zoomChart.resize()
  },
  { flush: 'post' },
)
</script>

<template>
  <div class="dash-page">
    <el-card class="dash-card dash-card--kpi">
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between">
          <div style="font-weight: 600">仪表盘</div>
          <el-button type="primary" :loading="loading" @click="refreshAndRedraw">刷新</el-button>
        </div>
      </template>
      <el-row :gutter="16">
        <el-col :xs="12" :sm="12" :md="6">
          <el-statistic title="低库存物料" :value="lowStockCount" />
        </el-col>
        <el-col :xs="12" :sm="12" :md="6">
          <el-statistic title="未完成工单" :value="openWorkOrderCount" />
        </el-col>
        <el-col :xs="12" :sm="12" :md="6">
          <el-statistic title="未处理告警" :value="unresolvedAlertCount" />
        </el-col>
        <el-col :xs="12" :sm="12" :md="6">
          <el-statistic title="告警类型数" :value="unresolvedAlertByType.length" />
        </el-col>
      </el-row>
    </el-card>

    <el-row :gutter="16">
      <el-col :xs="24" :md="12">
        <el-card class="dash-card dash-card--a">
          <template #header>工单状态统计</template>
          <div class="dash-chart" ref="workOrderBarEl" @click="openZoom('工单状态统计', workOrderBarOption)" />
        </el-card>
      </el-col>
      <el-col :xs="24" :md="12">
        <el-card class="dash-card dash-card--b">
          <template #header>未处理告警类型占比</template>
          <div class="dash-chart" ref="alertTypePieEl" @click="openZoom('未处理告警类型占比', alertTypePieOption)" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :xs="24" :md="12">
        <el-card class="dash-card dash-card--c">
          <template #header>未处理告警等级占比</template>
          <div class="dash-chart" ref="alertLevelPieEl" @click="openZoom('未处理告警等级占比', alertLevelPieOption)" />
        </el-card>
      </el-col>
      <el-col :xs="24" :md="12">
        <el-card class="dash-card dash-card--d">
          <template #header>低库存缺口 TOP10</template>
          <div class="dash-chart" ref="lowStockBarEl" @click="openZoom('低库存缺口 TOP10', lowStockBarOption)" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :xs="24" :md="24">
        <el-card class="dash-card dash-card--e">
          <template #header>最近更新工单进度（TOP10）</template>
          <div class="dash-chart" ref="recentProgressBarEl" @click="openZoom('最近更新工单进度（TOP10）', recentProgressBarOption)" />
        </el-card>
      </el-col>
    </el-row>
  </div>

  <el-dialog v-model="zoomOpen" :title="zoomTitle" width="92vw" top="5vh" destroy-on-close>
    <div ref="zoomEl" style="height: 78vh; width: 100%" />
  </el-dialog>
</template>

<style scoped>
.dash-page {
  width: 100%;
  padding: 12px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.dash-chart {
  height: var(--dash-chart-h);
  width: 100%;
  cursor: pointer;
}

.dash-card--kpi {
  background: var(--dash-card-kpi);
}
.dash-card--a {
  background: var(--dash-card-a);
}
.dash-card--b {
  background: var(--dash-card-b);
}
.dash-card--c {
  background: var(--dash-card-c);
}
.dash-card--d {
  background: var(--dash-card-d);
}
.dash-card--e {
  background: var(--dash-card-e);
}
</style>
