from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Alert,
    Device,
    DeviceCategory,
    FaultRecord,
    Material,
    MaterialLedger,
    MaterialRequest,
    NonconformingItem,
    OperationExecution,
    ProcessTemplate,
    WorkOrder,
    WorkOrderStatus,
)

User = get_user_model()


class UserLiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'is_staff']


class DeviceCategorySerializer(serializers.ModelSerializer):
    key_params_template = serializers.JSONField()

    class Meta:
        model = DeviceCategory
        fields = '__all__'


class DeviceSerializer(serializers.ModelSerializer):
    technical_params = serializers.JSONField()

    class Meta:
        model = Device
        fields = '__all__'


class ProcessTemplateSerializer(serializers.ModelSerializer):
    standard_steps = serializers.JSONField()
    quality_standard = serializers.JSONField()
    standard_bom = serializers.JSONField()

    class Meta:
        model = ProcessTemplate
        fields = '__all__'


class WorkOrderSerializer(serializers.ModelSerializer):
    execution_total = serializers.IntegerField(read_only=True)
    execution_done = serializers.IntegerField(read_only=True)
    progress = serializers.SerializerMethodField()

    class Meta:
        model = WorkOrder
        fields = '__all__'

    def get_progress(self, obj: WorkOrder):
        total = int(getattr(obj, 'execution_total', 0) or 0)
        done = int(getattr(obj, 'execution_done', 0) or 0)
        if total <= 0:
            return 0
        return int(done * 100 / total)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        device = attrs.get('device') or getattr(self.instance, 'device', None)
        status = attrs.get('status') or getattr(self.instance, 'status', None)
        process_template = attrs.get('process_template') or getattr(self.instance, 'process_template', None)

        if process_template is not None and getattr(process_template, 'status', None) != 'enabled':
            raise serializers.ValidationError({'process_template': '所选工艺模板未启用'})

        if device is not None and process_template is not None:
            if process_template.device_category_id != device.category_id:
                raise serializers.ValidationError({'process_template': '工艺模板与设备分类不匹配'})

        if device is not None and status is not None:
            active_statuses = [
                WorkOrderStatus.NEW,
                WorkOrderStatus.IN_PROGRESS,
                WorkOrderStatus.TO_ACCEPT,
            ]
            if status in active_statuses:
                qs = WorkOrder.objects.filter(device=device, status__in=active_statuses)
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    raise serializers.ValidationError({'device': '该设备已存在未完成工单，禁止同时开启多个工单流程'})
        return attrs


class OperationExecutionSerializer(serializers.ModelSerializer):
    operation_record = serializers.JSONField()

    class Meta:
        model = OperationExecution
        fields = '__all__'


class MaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Material
        fields = '__all__'


class MaterialLedgerSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialLedger
        fields = '__all__'

class MaterialRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialRequest
        fields = '__all__'


class NonconformingItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NonconformingItem
        fields = '__all__'


class FaultRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = FaultRecord
        fields = '__all__'


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = '__all__'
