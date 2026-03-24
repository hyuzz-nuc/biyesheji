import type { PageResp } from '@/types/api'

import { http } from '@/api/http'

export type Id = number

export type UserLite = {
  id: Id
  username: string
  first_name: string
  last_name: string
  email: string
  is_staff: boolean
}

export type DeviceCategory = {
  id: Id
  code: string
  name: string
  device_type: string
  key_params_template: Record<string, any>
  standard_maintenance_cycle_days: number
  safety_spec: string
  created_at: string
  updated_at: string
}

export type Device = {
  id: Id
  code: string
  name: string
  category: Id
  spec_model: string
  manufacturer: string
  commissioned_date: string | null
  status: string
  owner: Id | null
  technical_params: Record<string, any>
  last_maintenance_date: string | null
  next_planned_maintenance_date: string | null
  created_at: string
  updated_at: string
}

export type ProcessTemplate = {
  id: Id
  code: string
  name: string
  device_category: Id
  version: string
  standard_steps: any[]
  quality_standard: Record<string, any>
  standard_bom: any[]
  status: string
  audit_status: string
  created_at: string
  updated_at: string
}

export type WorkOrder = {
  id: Id
  code: string
  device: Id
  work_order_type: string
  status: string
  process_template: Id | null
  execution_total?: number
  execution_done?: number
  progress?: number
  planned_start_time: string | null
  planned_end_time: string | null
  actual_start_time: string | null
  actual_end_time: string | null
  rejected_reason?: string
  rejected_by?: Id | null
  rejected_at?: string | null
  created_by: Id | null
  owner: Id | null
  created_at: string
  updated_at: string
}

export type OperationExecution = {
  id: Id
  work_order: Id
  operation_content: string
  executor: Id | null
  actual_time: string | null
  operation_record: Record<string, any>
  qc_result: string
  created_at: string
  updated_at: string
}

export type Material = {
  id: Id
  code: string
  name: string
  device: Id | null
  spec_model: string
  unit: string
  safety_stock: number
  current_stock: number
  status: string
  created_at: string
  updated_at: string
}

export type MaterialLedger = {
  id: Id
  material: Id
  biz_no: string
  biz_type: string
  quantity_change: number
  operator: Id | null
  operated_at: string
  created_at: string
  updated_at: string
}

export type MaterialRequest = {
  id: Id
  device: Id | null
  material: Id
  quantity: number
  status: string
  reason: string
  requested_by: Id | null
  approved_by: Id | null
  approved_at: string | null
  rejected_reason: string
  created_at: string
  updated_at: string
}

export type NonconformingItem = {
  id: Id
  material: Id
  quantity: number
  phenomenon: string
  handling_method: string
  result: string
  handled_at: string
  created_at: string
  updated_at: string
}

export type FaultRecord = {
  id: Id
  device: Id
  phenomenon: string
  cause_analysis: string
  measures: string
  recorded_at: string
  status: string
  created_at: string
  updated_at: string
}

export type Alert = {
  id: Id
  fingerprint: string
  alert_type: string
  level: string
  message: string
  device: Id | null
  work_order: Id | null
  material: Id | null
  resolved: boolean
  created_at: string
  updated_at: string
}

export type AnalyticsResp = {
  workOrderByStatus: Array<{ status: string; count: number }>
  lowStockCount: number
  openWorkOrderCount: number
  unresolvedAlertCount: number
  unresolvedAlertByType: Array<{ alert_type: string; count: number }>
  unresolvedAlertByLevel: Array<{ level: string; count: number }>
}

export async function listPaged<T>(url: string, params: Record<string, any>) {
  const resp = await http.get<PageResp<T>>(url, { params })
  return resp.data
}

export async function getAll<T>(url: string, params: Record<string, any> = {}) {
  const first = await listPaged<T>(url, { page: 1, page_size: 200, ...params })
  const results = [...first.results]
  const perPage = first.results.length || 200
  const totalPages = Math.ceil(first.count / perPage)
  for (let p = 2; p <= totalPages; p++) {
    const page = await listPaged<T>(url, { page: p, page_size: 200, ...params })
    results.push(...page.results)
  }
  return results
}

export async function getAnalytics() {
  const resp = await http.get<AnalyticsResp>('/api/analytics/')
  return resp.data
}

