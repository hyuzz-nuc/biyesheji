from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone
from rest_framework import status
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny

from .alerts import recompute_alerts
from .models import (
    Alert,
    Device,
    DeviceCategory,
    FaultRecord,
    Material,
    MaterialLedger,
    MaterialRequest,
    MaterialRequestStatus,
    NonconformingItem,
    OperationExecution,
    ProcessTemplate,
    QCResult,
    WorkOrderStatus,
    LedgerBizType,
    WorkOrder,
)
from .serializers import (
    AlertSerializer,
    DeviceCategorySerializer,
    DeviceSerializer,
    FaultRecordSerializer,
    MaterialLedgerSerializer,
    MaterialSerializer,
    MaterialRequestSerializer,
    NonconformingItemSerializer,
    OperationExecutionSerializer,
    ProcessTemplateSerializer,
    UserLiteSerializer,
    WorkOrderSerializer,
)

User = get_user_model()

class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all().order_by('id')
    serializer_class = UserLiteSerializer
    search_fields = ['username', 'first_name', 'last_name', 'email']
    ordering_fields = ['id', 'username']

    def get_permissions(self):
        if getattr(self, 'action', None) == 'me':
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]

    @action(detail=False, methods=['get'])
    def me(self, request):
        return Response(self.get_serializer(request.user).data)


class RegisterWorkerView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = str(request.data.get('username') or '').strip()
        password = str(request.data.get('password') or '')
        if not username:
            raise ValidationError({'username': '请输入用户名'})
        if not password or len(password) < 6:
            raise ValidationError({'password': '密码至少 6 位'})
        if User.objects.filter(username=username).exists():
            raise ValidationError({'username': '用户名已存在'})

        user = User.objects.create_user(username=username, password=password, is_staff=False, is_superuser=False)
        return Response(UserLiteSerializer(user).data, status=status.HTTP_201_CREATED)

class DeviceCategoryViewSet(viewsets.ModelViewSet):
    queryset = DeviceCategory.objects.all().order_by('-id')
    serializer_class = DeviceCategorySerializer
    search_fields = ['code', 'name', 'device_type']
    ordering_fields = ['id', 'code', 'name', 'standard_maintenance_cycle_days', 'updated_at']
    permission_classes = [IsAdminOrReadOnly]


class DeviceViewSet(viewsets.ModelViewSet):
    queryset = Device.objects.select_related('category', 'owner').all().order_by('-id')
    serializer_class = DeviceSerializer
    search_fields = ['code', 'name', 'spec_model', 'manufacturer']
    ordering_fields = ['id', 'code', 'name', 'status', 'next_planned_maintenance_date', 'updated_at']
    filterset_fields = ['status', 'category']
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            return qs.filter(owner=user)
        return qs


class ProcessTemplateViewSet(viewsets.ModelViewSet):
    queryset = ProcessTemplate.objects.select_related('device_category').all().order_by('-id')
    serializer_class = ProcessTemplateSerializer
    search_fields = ['code', 'name', 'version']
    ordering_fields = ['id', 'code', 'name', 'status', 'audit_status', 'updated_at']
    filterset_fields = ['status', 'audit_status', 'device_category']
    permission_classes = [IsAdminOrReadOnly]


class WorkOrderViewSet(viewsets.ModelViewSet):
    queryset = WorkOrder.objects.select_related('device', 'process_template', 'created_by', 'owner').all().order_by('-id')
    serializer_class = WorkOrderSerializer
    search_fields = ['code', 'device__code', 'device__name']
    ordering_fields = ['id', 'code', 'status', 'planned_end_time', 'updated_at']
    filterset_fields = ['status', 'work_order_type', 'device', 'owner']

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            execution_total=Count('executions', distinct=True),
            execution_done=Count(
                'executions',
                filter=Q(executions__qc_result__in=[QCResult.PASS, QCResult.FAIL]),
                distinct=True,
            ),
        )
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            return qs.filter(owner=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if user.is_staff:
            serializer.save(created_by=user)
        else:
            device = serializer.validated_data.get('device')
            if device is None or device.owner_id != user.id:
                raise PermissionDenied('只能为自己的设备创建工单')
            serializer.save(created_by=user, owner=user)

    def perform_update(self, serializer):
        user = self.request.user
        if user.is_staff:
            serializer.save()
            return

        allowed_keys = {
            'status',
            'process_template',
            'planned_end_time',
            'planned_start_time',
            'actual_start_time',
            'actual_end_time',
        }
        incoming = set(self.request.data.keys())
        if not incoming.issubset(allowed_keys):
            raise PermissionDenied('工人端仅允许更新工单执行相关字段')
        serializer.save()

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        wo: WorkOrder = self.get_object()
        user = request.user
        if not user.is_staff and wo.owner_id != user.id:
            raise PermissionDenied('无权限操作该工单')

        if wo.status == WorkOrderStatus.NEW:
            wo.status = WorkOrderStatus.IN_PROGRESS
        if wo.actual_start_time is None:
            wo.actual_start_time = timezone.now()
        wo.save(update_fields=['status', 'actual_start_time', 'updated_at'])
        return Response(self.get_serializer(wo).data)

    @action(detail=True, methods=['post'])
    def init_executions(self, request, pk=None):
        wo: WorkOrder = self.get_object()
        user = request.user
        if not user.is_staff and wo.owner_id != user.id:
            raise PermissionDenied('无权限操作该工单')
        if wo.process_template_id is None:
            raise ValidationError('请先绑定工艺模板')

        steps = wo.process_template.standard_steps or []
        created = 0
        for s in steps:
            if isinstance(s, str):
                content = s.strip()
            elif isinstance(s, dict):
                content = str(s.get('content') or s.get('name') or s.get('title') or '').strip()
            else:
                content = str(s).strip()
            if not content:
                continue
            obj, is_created = OperationExecution.objects.get_or_create(
                work_order=wo,
                operation_content=content,
                defaults={'executor': user if not user.is_staff else None, 'qc_result': QCResult.PENDING},
            )
            created += int(is_created)

        return Response({'created': created})

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def complete(self, request, pk=None):
        wo: WorkOrder = self.get_object()
        user = request.user
        if not user.is_staff and wo.owner_id != user.id:
            raise PermissionDenied('无权限操作该工单')

        force = bool(request.data.get('force'))
        pending_qs = wo.executions.filter(qc_result=QCResult.PENDING)
        pending_count = pending_qs.count()
        if pending_count > 0 and not force:
            raise ValidationError('仍有未完成工序，无法完工')
        if pending_count > 0 and force:
            now = timezone.now()
            pending_qs.update(qc_result=QCResult.PASS, updated_at=now)
            wo.executions.filter(actual_time__isnull=True).update(actual_time=now, updated_at=now)

        wo.status = WorkOrderStatus.TO_ACCEPT
        wo.actual_end_time = timezone.now()
        wo.save(update_fields=['status', 'actual_end_time', 'updated_at'])
        return Response(self.get_serializer(wo).data)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def accept(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可验收')
        wo: WorkOrder = self.get_object()
        if wo.status != WorkOrderStatus.TO_ACCEPT:
            return Response(self.get_serializer(wo).data)

        if wo.executions.filter(qc_result=QCResult.PENDING).exists():
            raise ValidationError('仍有未完成工序，无法验收通过')
        if wo.executions.filter(qc_result=QCResult.FAIL).exists():
            raise ValidationError('存在不合格工序，请驳回重开')

        wo.status = WorkOrderStatus.COMPLETED
        if wo.actual_end_time is None:
            wo.actual_end_time = timezone.now()
        wo.rejected_reason = ''
        wo.rejected_by = None
        wo.rejected_at = None
        wo.save(update_fields=['status', 'actual_end_time', 'rejected_reason', 'rejected_by', 'rejected_at', 'updated_at'])
        return Response(self.get_serializer(wo).data)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def reject(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可驳回')
        wo: WorkOrder = self.get_object()
        if wo.status != WorkOrderStatus.TO_ACCEPT:
            return Response(self.get_serializer(wo).data)

        reason = str(request.data.get('reason') or '').strip()

        now = timezone.now()
        wo.executions.filter(qc_result=QCResult.FAIL).update(qc_result=QCResult.PENDING, actual_time=None, updated_at=now)

        wo.status = WorkOrderStatus.IN_PROGRESS
        wo.actual_end_time = None
        wo.rejected_reason = reason
        wo.rejected_by = request.user
        wo.rejected_at = now
        wo.save(update_fields=['status', 'actual_end_time', 'rejected_reason', 'rejected_by', 'rejected_at', 'updated_at'])
        return Response(self.get_serializer(wo).data)


class OperationExecutionViewSet(viewsets.ModelViewSet):
    queryset = OperationExecution.objects.select_related('work_order', 'executor').all().order_by('-id')
    serializer_class = OperationExecutionSerializer
    search_fields = ['operation_content', 'work_order__code']
    ordering_fields = ['id', 'qc_result', 'actual_time', 'updated_at']
    filterset_fields = ['work_order', 'qc_result', 'executor']

    def get_queryset(self):
        qs = super().get_queryset()
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            return qs.filter(work_order__owner=user)
        return qs

    def perform_update(self, serializer):
        user = self.request.user
        obj: OperationExecution = self.get_object()
        if not user.is_staff and obj.work_order.owner_id != user.id:
            raise PermissionDenied('无权限操作该工单工序')
        inst: OperationExecution = serializer.save(executor=user if not user.is_staff else serializer.instance.executor)
        if inst.qc_result in [QCResult.PASS, QCResult.FAIL] and inst.actual_time is None:
            inst.actual_time = timezone.now()
            inst.save(update_fields=['actual_time', 'updated_at'])


class MaterialViewSet(viewsets.ModelViewSet):
    queryset = Material.objects.all().order_by('-id')
    serializer_class = MaterialSerializer
    search_fields = ['code', 'name', 'spec_model']
    ordering_fields = ['id', 'code', 'name', 'current_stock', 'safety_stock', 'updated_at']
    filterset_fields = ['status', 'device']
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        return super().get_queryset()


class MaterialLedgerViewSet(viewsets.ModelViewSet):
    queryset = MaterialLedger.objects.select_related('material', 'operator').all().order_by('-id')
    serializer_class = MaterialLedgerSerializer
    search_fields = ['biz_no', 'material__code', 'material__name']
    ordering_fields = ['id', 'operated_at', 'quantity_change', 'updated_at']
    filterset_fields = ['biz_type', 'material']

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        if not user.is_staff:
            raise PermissionDenied('仅管理员可调整库存')
        ledger: MaterialLedger = serializer.save()
        material = ledger.material
        material.current_stock = material.current_stock + ledger.quantity_change
        material.save(update_fields=['current_stock', 'updated_at'])
        recompute_alerts()


class MaterialRequestViewSet(viewsets.ModelViewSet):
    queryset = MaterialRequest.objects.select_related('device', 'material', 'requested_by', 'approved_by').all().order_by('-id')
    serializer_class = MaterialRequestSerializer
    search_fields = ['device__code', 'device__name', 'material__code', 'material__name', 'reason', 'rejected_reason']
    ordering_fields = ['id', 'status', 'quantity', 'created_at', 'updated_at']
    filterset_fields = ['status', 'device', 'material', 'requested_by']

    def get_queryset(self):
        qs = super().get_queryset()
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            return qs.filter(requested_by=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        material = serializer.validated_data.get('material')
        quantity = int(serializer.validated_data.get('quantity') or 0)
        if not user.is_staff:
            if material is None:
                raise ValidationError('请选择物料')
            if quantity <= 0:
                raise ValidationError('请输入数量')
            material.refresh_from_db(fields=['current_stock'])
            if material.current_stock < quantity:
                raise ValidationError('申领数量超出库存')
        requested_by = user
        if user.is_staff:
            requested_by = serializer.validated_data.get('requested_by') or user
        if user.is_staff:
            serializer.save(status=MaterialRequestStatus.PENDING, requested_by=requested_by)
        else:
            serializer.save(status=MaterialRequestStatus.PENDING, requested_by=requested_by, device=None)

    def perform_update(self, serializer):
        if not self.request.user.is_staff:
            raise PermissionDenied('仅管理员可修改申领单')
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        obj: MaterialRequest = self.get_object()
        user = request.user
        if not user.is_staff:
            if obj.requested_by_id != user.id:
                raise PermissionDenied('无权限操作该申领单')
            if obj.status != MaterialRequestStatus.PENDING:
                raise ValidationError('仅待审批状态可撤销')
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def approve(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可审批')
        obj: MaterialRequest = self.get_object()
        if obj.status != MaterialRequestStatus.PENDING:
            return Response(self.get_serializer(obj).data)

        material = obj.material
        material.refresh_from_db(fields=['current_stock'])
        if material.current_stock < obj.quantity:
            raise ValidationError('库存不足，无法出库')

        ledger = MaterialLedger.objects.create(
            material_id=material.id,
            biz_no=f'REQ:{obj.id}',
            biz_type=LedgerBizType.OUTBOUND,
            quantity_change=-int(obj.quantity),
            operator=request.user,
            operated_at=timezone.now(),
        )
        material.current_stock = material.current_stock + ledger.quantity_change
        material.save(update_fields=['current_stock', 'updated_at'])

        obj.status = MaterialRequestStatus.APPROVED
        obj.approved_by = request.user
        obj.approved_at = timezone.now()
        obj.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

        recompute_alerts()
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可审批')
        obj: MaterialRequest = self.get_object()
        if obj.status != MaterialRequestStatus.PENDING:
            return Response(self.get_serializer(obj).data)
        obj.status = MaterialRequestStatus.REJECTED
        obj.approved_by = request.user
        obj.approved_at = timezone.now()
        obj.rejected_reason = str(request.data.get('reason') or '').strip()
        obj.save(update_fields=['status', 'approved_by', 'approved_at', 'rejected_reason', 'updated_at'])
        return Response(self.get_serializer(obj).data)


class NonconformingItemViewSet(viewsets.ModelViewSet):
    queryset = NonconformingItem.objects.select_related('material').all().order_by('-id')
    serializer_class = NonconformingItemSerializer
    search_fields = ['phenomenon', 'handling_method', 'material__code', 'material__name']
    ordering_fields = ['id', 'handled_at', 'updated_at']
    filterset_fields = ['material']
    permission_classes = [IsAdminOrReadOnly]

    @transaction.atomic
    def perform_create(self, serializer):
        if not self.request.user.is_staff:
            raise PermissionDenied('仅管理员可登记不合格品')
        inst: NonconformingItem = serializer.save()

        qty = int(getattr(inst, 'quantity', 0) or 0)
        if qty <= 0:
            raise ValidationError('数量必须大于 0')

        material = inst.material
        material.refresh_from_db(fields=['current_stock'])
        if material.current_stock < qty:
            raise ValidationError('库存不足，无法登记不合格品')

        ledger = MaterialLedger.objects.create(
            material_id=material.id,
            biz_no=f'NC:{inst.id}',
            biz_type=LedgerBizType.SCRAP,
            quantity_change=-qty,
            operator=self.request.user,
            operated_at=inst.handled_at,
        )
        material.current_stock = material.current_stock + ledger.quantity_change
        material.save(update_fields=['current_stock', 'updated_at'])
        recompute_alerts()


class FaultRecordViewSet(viewsets.ModelViewSet):
    queryset = FaultRecord.objects.select_related('device').all().order_by('-id')
    serializer_class = FaultRecordSerializer
    search_fields = ['phenomenon', 'device__code', 'device__name']
    ordering_fields = ['id', 'recorded_at', 'status', 'updated_at']
    filterset_fields = ['status', 'device']

    def get_queryset(self):
        qs = super().get_queryset()
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            return qs.filter(device__owner=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if user.is_staff:
            serializer.save()
        else:
            device = serializer.validated_data.get('device')
            if device is None or device.owner_id != user.id:
                raise PermissionDenied('只能对自己的设备上报故障')
            serializer.save(status='pending')


class AlertViewSet(viewsets.ModelViewSet):
    queryset = Alert.objects.select_related('device', 'work_order', 'material').all().order_by('-id')
    serializer_class = AlertSerializer
    search_fields = ['message', 'alert_type', 'level']
    ordering_fields = ['id', 'created_at', 'level', 'resolved']
    filterset_fields = ['alert_type', 'level', 'resolved']

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可处理告警')
        alert = self.get_object()
        alert.resolved = True
        alert.save(update_fields=['resolved', 'updated_at'])
        return Response(self.get_serializer(alert).data)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def apply_strategy(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可执行解决策略')

        alert: Alert = self.get_object()
        if alert.resolved:
            return Response(self.get_serializer(alert).data)

        if alert.alert_type != 'material_low_stock' or alert.material_id is None:
            raise ValidationError('该告警类型暂不支持策略处理')

        try:
            quantity_add = int(request.data.get('quantity_add') or 0)
        except Exception:
            raise ValidationError('quantity_add 必须是整数')
        if quantity_add <= 0:
            raise ValidationError('quantity_add 必须大于 0')

        ledger = MaterialLedger.objects.create(
            material_id=alert.material_id,
            biz_no=str(request.data.get('biz_no') or f'ALERT:{alert.id}'),
            biz_type=LedgerBizType.INBOUND,
            quantity_change=quantity_add,
            operator=request.user,
            operated_at=timezone.now(),
        )
        material = ledger.material
        material.current_stock = material.current_stock + ledger.quantity_change
        material.save(update_fields=['current_stock', 'updated_at'])

        material.refresh_from_db(fields=['current_stock', 'safety_stock'])
        if material.current_stock >= material.safety_stock:
            alert.resolved = True
            alert.save(update_fields=['resolved', 'updated_at'])

        return Response({'alert': self.get_serializer(alert).data, 'material': MaterialSerializer(material).data})

    @action(detail=False, methods=['post'])
    def recompute(self, request):
        if not request.user.is_staff:
            raise PermissionDenied('仅管理员可重新计算告警')
        result = recompute_alerts()
        return Response(result)


class AnalyticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        now = timezone.now()

        work_order_by_status = list(
            WorkOrder.objects.values('status')
            .annotate(count=Count('id'))
            .order_by('status')
        )

        low_stock_count = Material.objects.filter(current_stock__lt=F('safety_stock')).count()
        open_work_order_count = WorkOrder.objects.exclude(status__in=[WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED]).count()

        unresolved_alert_count = Alert.objects.filter(resolved=False).count()
        unresolved_alert_by_type = list(
            Alert.objects.filter(resolved=False)
            .values('alert_type')
            .annotate(count=Count('id'))
            .order_by('alert_type')
        )
        unresolved_alert_by_level = list(
            Alert.objects.filter(resolved=False)
            .values('level')
            .annotate(count=Count('id'))
            .order_by('level')
        )

        return Response(
            {
                'workOrderByStatus': work_order_by_status,
                'lowStockCount': low_stock_count,
                'openWorkOrderCount': open_work_order_count,
                'unresolvedAlertCount': unresolved_alert_count,
                'unresolvedAlertByType': unresolved_alert_by_type,
                'unresolvedAlertByLevel': unresolved_alert_by_level,
            }
        )
