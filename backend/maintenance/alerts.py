from datetime import date

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import (
    Alert,
    AlertLevel,
    AlertType,
    Device,
    Material,
    WorkOrder,
    WorkOrderStatus,
)


def recompute_alerts():
    today = date.today()
    now = timezone.now()

    due_devices = list(
        Device.objects.filter(next_planned_maintenance_date__isnull=False, next_planned_maintenance_date__lte=today)
        .exclude(status='scrapped')
        .values('id', 'code', 'name', 'next_planned_maintenance_date')
    )

    overdue_work_orders = list(
        WorkOrder.objects.filter(planned_end_time__isnull=False, planned_end_time__lt=now)
        .exclude(status__in=[WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED])
        .values('id', 'code', 'planned_end_time')
    )

    low_stock_materials = list(
        Material.objects.filter(current_stock__lt=F('safety_stock'))
        .values('id', 'code', 'name', 'current_stock', 'safety_stock')
    )

    active_fingerprints = set()
    created = 0
    updated = 0
    resolved = 0

    with transaction.atomic():
        for d in due_devices:
            fp = f"device_due:{d['id']}"
            active_fingerprints.add(fp)
            message = f"设备 {d['code']}（{d['name']}）维保到期，计划日期 {d['next_planned_maintenance_date']}"
            obj, is_created = Alert.objects.update_or_create(
                fingerprint=fp,
                defaults={
                    'alert_type': AlertType.DEVICE_MAINTENANCE_DUE,
                    'level': AlertLevel.WARNING,
                    'message': message,
                    'device_id': d['id'],
                    'work_order': None,
                    'material': None,
                    'resolved': False,
                },
            )
            created += int(is_created)
            updated += int(not is_created)

        for wo in overdue_work_orders:
            fp = f"work_order_overdue:{wo['id']}"
            active_fingerprints.add(fp)
            message = f"工单 {wo['code']} 已超时，计划结束 {wo['planned_end_time']}"
            obj, is_created = Alert.objects.update_or_create(
                fingerprint=fp,
                defaults={
                    'alert_type': AlertType.WORK_ORDER_OVERDUE,
                    'level': AlertLevel.CRITICAL,
                    'message': message,
                    'device': None,
                    'work_order_id': wo['id'],
                    'material': None,
                    'resolved': False,
                },
            )
            created += int(is_created)
            updated += int(not is_created)

        for m in low_stock_materials:
            fp = f"material_low_stock:{m['id']}"
            active_fingerprints.add(fp)
            safety_stock = int(m.get('safety_stock') or 0)
            current_stock = int(m.get('current_stock') or 0)
            ratio = None
            if safety_stock > 0:
                ratio = current_stock / safety_stock

            if ratio is not None and ratio < 0.5:
                level = AlertLevel.CRITICAL
                message = f"物料 {m['code']}（{m['name']}）严重库存不足：{current_stock} < {int(safety_stock * 0.5)}"
            elif ratio is not None and ratio < 0.8:
                level = AlertLevel.WARNING
                message = f"物料 {m['code']}（{m['name']}）库存不足：{current_stock} < {int(safety_stock * 0.8)}"
            else:
                level = AlertLevel.WARNING
                message = f"物料 {m['code']}（{m['name']}）库存低于安全库存：{current_stock} < {safety_stock}"
            obj, is_created = Alert.objects.update_or_create(
                fingerprint=fp,
                defaults={
                    'alert_type': AlertType.MATERIAL_LOW_STOCK,
                    'level': level,
                    'message': message,
                    'device': None,
                    'work_order': None,
                    'material_id': m['id'],
                    'resolved': False,
                },
            )
            created += int(is_created)
            updated += int(not is_created)

        qs = Alert.objects.filter(resolved=False).exclude(fingerprint__in=active_fingerprints)
        resolved = qs.update(resolved=True)

    return {
        'created': created,
        'updated': updated,
        'resolved': resolved,
        'active': len(active_fingerprints),
    }
