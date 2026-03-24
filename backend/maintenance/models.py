from django.conf import settings
from django.db import models

from .fields import JsonTextField

class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class DeviceCategory(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    device_type = models.CharField(max_length=64)
    key_params_template = JsonTextField(default=dict, blank=True)
    standard_maintenance_cycle_days = models.PositiveIntegerField(default=30)
    safety_spec = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class DeviceStatus(models.TextChoices):
    IN_USE = 'in_use', '在用'
    STOPPED = 'stopped', '停用'
    MAINTENANCE = 'maintenance', '检修'
    SCRAPPED = 'scrapped', '报废'


class Device(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    category = models.ForeignKey(DeviceCategory, on_delete=models.PROTECT, related_name='devices')
    spec_model = models.CharField(max_length=128, blank=True)
    manufacturer = models.CharField(max_length=128, blank=True)
    commissioned_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=DeviceStatus.choices, default=DeviceStatus.IN_USE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_devices')
    technical_params = JsonTextField(default=dict, blank=True)
    last_maintenance_date = models.DateField(null=True, blank=True)
    next_planned_maintenance_date = models.DateField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class TemplateStatus(models.TextChoices):
    ENABLED = 'enabled', '启用'
    DISABLED = 'disabled', '停用'


class AuditStatus(models.TextChoices):
    PENDING = 'pending', '待审'
    APPROVED = 'approved', '已审'
    REJECTED = 'rejected', '驳回'


class ProcessTemplate(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    device_category = models.ForeignKey(DeviceCategory, on_delete=models.PROTECT, related_name='process_templates')
    version = models.CharField(max_length=32, default='v1')
    standard_steps = JsonTextField(default=list, blank=True)
    quality_standard = JsonTextField(default=dict, blank=True)
    standard_bom = JsonTextField(default=list, blank=True)
    status = models.CharField(max_length=32, choices=TemplateStatus.choices, default=TemplateStatus.ENABLED)
    audit_status = models.CharField(max_length=32, choices=AuditStatus.choices, default=AuditStatus.PENDING)

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class WorkOrderType(models.TextChoices):
    MAINTENANCE = 'maintenance', '维保'
    INSPECTION = 'inspection', '点检'
    REPAIR = 'repair', '维修'


class WorkOrderStatus(models.TextChoices):
    NEW = 'new', '新建'
    IN_PROGRESS = 'in_progress', '进行中'
    TO_ACCEPT = 'to_accept', '待验收'
    COMPLETED = 'completed', '已完成'
    CLOSED = 'closed', '已关闭'


class WorkOrder(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True)
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name='work_orders')
    work_order_type = models.CharField(max_length=32, choices=WorkOrderType.choices, default=WorkOrderType.MAINTENANCE)
    status = models.CharField(max_length=32, choices=WorkOrderStatus.choices, default=WorkOrderStatus.NEW)
    process_template = models.ForeignKey(ProcessTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='work_orders')
    planned_start_time = models.DateTimeField(null=True, blank=True)
    planned_end_time = models.DateTimeField(null=True, blank=True)
    actual_start_time = models.DateTimeField(null=True, blank=True)
    actual_end_time = models.DateTimeField(null=True, blank=True)
    rejected_reason = models.TextField(blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rejected_work_orders',
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_work_orders')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_work_orders')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['device'],
                condition=models.Q(status__in=[WorkOrderStatus.NEW, WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.TO_ACCEPT]),
                name='uniq_active_workorder_per_device',
            )
        ]

    def __str__(self) -> str:
        return self.code


class QCResult(models.TextChoices):
    PENDING = 'pending', '待检'
    PASS = 'pass', '合格'
    FAIL = 'fail', '不合格'


class OperationExecution(TimeStampedModel):
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, related_name='executions')
    operation_content = models.TextField()
    executor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='operation_executions')
    actual_time = models.DateTimeField(null=True, blank=True)
    operation_record = JsonTextField(default=dict, blank=True)
    qc_result = models.CharField(max_length=16, choices=QCResult.choices, default=QCResult.PENDING)


class MaterialStatus(models.TextChoices):
    ENABLED = 'enabled', '启用'
    DISABLED = 'disabled', '停用'


class Material(TimeStampedModel):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    device = models.ForeignKey(Device, on_delete=models.PROTECT, null=True, blank=True, related_name='materials')
    spec_model = models.CharField(max_length=128, blank=True)
    unit = models.CharField(max_length=32, default='件')
    safety_stock = models.IntegerField(default=0)
    current_stock = models.IntegerField(default=0)
    status = models.CharField(max_length=32, choices=MaterialStatus.choices, default=MaterialStatus.ENABLED)

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class LedgerBizType(models.TextChoices):
    INBOUND = 'inbound', '入库'
    OUTBOUND = 'outbound', '出库'
    ADJUST = 'adjust', '调整'
    SCRAP = 'scrap', '报废'


class MaterialLedger(TimeStampedModel):
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name='ledgers')
    biz_no = models.CharField(max_length=64, blank=True)
    biz_type = models.CharField(max_length=32, choices=LedgerBizType.choices)
    quantity_change = models.IntegerField()
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='material_ledgers')
    operated_at = models.DateTimeField()


class MaterialRequestStatus(models.TextChoices):
    PENDING = 'pending', '待审批'
    APPROVED = 'approved', '已批准'
    REJECTED = 'rejected', '已驳回'


class MaterialRequest(TimeStampedModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, null=True, blank=True, related_name='material_requests')
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name='requests')
    quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=32, choices=MaterialRequestStatus.choices, default=MaterialRequestStatus.PENDING)
    reason = models.TextField(blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='material_requests',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_material_requests',
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_reason = models.TextField(blank=True)


class NonconformingItem(TimeStampedModel):
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name='nonconforming_items')
    quantity = models.PositiveIntegerField(default=1)
    phenomenon = models.TextField()
    handling_method = models.CharField(max_length=64)
    result = models.TextField(blank=True)
    handled_at = models.DateTimeField()


class FaultStatus(models.TextChoices):
    PENDING = 'pending', '待处理'
    PROCESSING = 'processing', '处理中'
    DONE = 'done', '已处理'
    CLOSED = 'closed', '关闭'


class FaultRecord(TimeStampedModel):
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name='fault_records')
    phenomenon = models.TextField()
    cause_analysis = models.TextField(blank=True)
    measures = models.TextField(blank=True)
    recorded_at = models.DateTimeField()
    status = models.CharField(max_length=32, choices=FaultStatus.choices, default=FaultStatus.PENDING)


class AlertType(models.TextChoices):
    DEVICE_MAINTENANCE_DUE = 'device_maintenance_due', '设备维保到期'
    WORK_ORDER_OVERDUE = 'work_order_overdue', '工单超时'
    MATERIAL_LOW_STOCK = 'material_low_stock', '库存不足'


class AlertLevel(models.TextChoices):
    INFO = 'info', '提示'
    WARNING = 'warning', '警告'
    CRITICAL = 'critical', '严重'


class Alert(TimeStampedModel):
    fingerprint = models.CharField(max_length=128, unique=True)
    alert_type = models.CharField(max_length=64, choices=AlertType.choices)
    level = models.CharField(max_length=16, choices=AlertLevel.choices, default=AlertLevel.WARNING)
    message = models.TextField()
    device = models.ForeignKey(Device, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    work_order = models.ForeignKey(WorkOrder, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    resolved = models.BooleanField(default=False)
