import { createRouter, createWebHistory } from 'vue-router'

import MainLayout from '@/layouts/MainLayout.vue'
import WorkerLayout from '@/layouts/WorkerLayout.vue'
import LoginView from '@/views/LoginView.vue'
import RegisterView from '@/views/RegisterView.vue'
import AlertsView from '@/views/alerts/AlertsView.vue'
import DashboardView from '@/views/dashboard/DashboardView.vue'
import DeviceCategoriesView from '@/views/device/DeviceCategoriesView.vue'
import DevicesView from '@/views/device/DevicesView.vue'
import FaultRecordsView from '@/views/fault/FaultRecordsView.vue'
import MaterialsView from '@/views/material/MaterialsView.vue'
import MaterialLedgersView from '@/views/material/MaterialLedgersView.vue'
import MaterialRequestsView from '@/views/material/MaterialRequestsView.vue'
import NonconformingItemsView from '@/views/material/NonconformingItemsView.vue'
import WorkerDashboardView from '@/views/worker/WorkerDashboardView.vue'
import WorkerWorkOrdersView from '@/views/worker/WorkerWorkOrdersView.vue'
import OperationExecutionsView from '@/views/workorder/OperationExecutionsView.vue'
import ProcessTemplatesView from '@/views/workorder/ProcessTemplatesView.vue'
import WorkOrdersView from '@/views/workorder/WorkOrdersView.vue'

import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView },
    { path: '/register', name: 'register', component: RegisterView },
    {
      path: '/worker',
      component: WorkerLayout,
      children: [
        { path: '', name: 'worker-dashboard', component: WorkerDashboardView },
        { path: 'work-orders', name: 'worker-work-orders', component: WorkerWorkOrdersView },
        { path: 'material-requests', name: 'worker-material-requests', component: MaterialRequestsView },
        { path: 'fault-reports', name: 'worker-fault-reports', component: FaultRecordsView },
      ],
    },
    {
      path: '/',
      component: MainLayout,
      children: [
        { path: '', name: 'dashboard', component: DashboardView },
        { path: 'device-categories', name: 'device-categories', component: DeviceCategoriesView },
        { path: 'devices', name: 'devices', component: DevicesView },
        { path: 'process-templates', name: 'process-templates', component: ProcessTemplatesView },
        { path: 'work-orders', name: 'work-orders', component: WorkOrdersView },
        { path: 'operation-executions', name: 'operation-executions', component: OperationExecutionsView },
        { path: 'materials', name: 'materials', component: MaterialsView },
        { path: 'material-ledgers', name: 'material-ledgers', component: MaterialLedgersView },
        { path: 'material-requests', name: 'material-requests', component: MaterialRequestsView },
        { path: 'nonconforming-items', name: 'nonconforming-items', component: NonconformingItemsView },
        { path: 'fault-records', name: 'fault-records', component: FaultRecordsView },
        { path: 'alerts', name: 'alerts', component: AlertsView },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.isAuthed && to.path !== '/login' && to.path !== '/register') return { path: '/login' }
  if ((to.path === '/login' || to.path === '/register') && auth.isAuthed) return { path: auth.homePath }

  if (auth.isAuthed && auth.me == null) {
    try {
      await auth.fetchMe()
    } catch {
      auth.logout()
      return { path: '/login' }
    }
  }

  if (auth.loginRole === 'admin' && auth.me && !auth.me.is_staff) {
    auth.logout()
    return { path: '/login' }
  }

  if (to.path !== '/login') {
    if (auth.loginRole === 'worker' && !to.path.startsWith('/worker')) return { path: '/worker' }
    if (auth.loginRole === 'admin' && to.path.startsWith('/worker')) return { path: '/' }
  }
  return true
})

export default router
