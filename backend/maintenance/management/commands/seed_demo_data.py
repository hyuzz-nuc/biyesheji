import random
from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from maintenance.alerts import recompute_alerts
from maintenance.models import (
    FaultRecord,
    Material,
    MaterialLedger,
    NonconformingItem,
    OperationExecution,
    ProcessTemplate,
    WorkOrder,
    WorkOrderStatus,
    WorkOrderType,
    Device,
    DeviceCategory,
    LedgerBizType,
)

User = get_user_model()


def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 0)))


def random_dt(start: datetime, end: datetime) -> datetime:
    delta = int((end - start).total_seconds())
    return start + timedelta(seconds=random.randint(0, max(delta, 0)))


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true')
        parser.add_argument('--n', type=int, default=100)
        parser.add_argument('--worker-count', type=int, default=5)
        parser.add_argument('--worker-password', type=str, default='123456')

    @transaction.atomic
    def handle(self, *args, **options):
        n = int(options.get('n') or 100)
        n = max(n, 1)
        worker_count = int(options.get('worker_count') or 5)
        worker_count = max(worker_count, 1)
        worker_password = str(options.get('worker_password') or '123456')
        if options.get('reset'):
            OperationExecution.objects.all().delete()
            MaterialLedger.objects.all().delete()
            NonconformingItem.objects.all().delete()
            FaultRecord.objects.all().delete()
            WorkOrder.objects.all().delete()
            ProcessTemplate.objects.all().delete()
            Device.objects.all().delete()
            DeviceCategory.objects.all().delete()

        admin_user, _ = User.objects.get_or_create(username='admin', defaults={'email': 'admin@example.com'})
        if not admin_user.is_superuser:
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.set_password('admin123456')
            admin_user.save()

        workers = []
        for i in range(1, worker_count + 1):
            u, created = User.objects.get_or_create(username=f'user{i}', defaults={'email': f'user{i}@example.com'})
            if u.is_staff or u.is_superuser:
                u.is_staff = False
                u.is_superuser = False
            u.set_password(worker_password)
            u.save()
            workers.append(u)

        users = [admin_user, *workers]

        device_types = ['机械', '电气', '仪表']
        categories = []
        for i in range(1, 11):
            c, _ = DeviceCategory.objects.get_or_create(
                code=f'CAT{i:03d}',
                defaults={
                    'name': f'设备分类{i}',
                    'device_type': random.choice(device_types),
                    'key_params_template': {'temp': 'number', 'pressure': 'number'},
                    'standard_maintenance_cycle_days': random.choice([7, 15, 30, 45, 60]),
                    'safety_spec': '按规范执行，断电挂牌，佩戴防护用品。',
                },
            )
            categories.append(c)

        devices = []
        today = date.today()
        for i in range(1, n + 1):
            cat = random.choice(categories)
            commissioned = random_date(today - timedelta(days=365 * 3), today - timedelta(days=30))
            last_maint = random_date(today - timedelta(days=180), today - timedelta(days=1))
            next_maint = last_maint + timedelta(days=cat.standard_maintenance_cycle_days)
            d, _ = Device.objects.get_or_create(
                code=f'DEV{i:04d}',
                defaults={
                    'name': f'设备{i}',
                    'category': cat,
                    'spec_model': f'MODEL-{random.randint(1, 50)}',
                    'manufacturer': random.choice(['A厂', 'B厂', 'C厂']),
                    'commissioned_date': commissioned,
                    'status': 'in_use',
                    'owner': random.choice(workers),
                    'technical_params': {'power': random.randint(1, 200), 'rpm': random.randint(100, 3000)},
                    'last_maintenance_date': last_maint,
                    'next_planned_maintenance_date': next_maint,
                },
            )
            devices.append(d)

        materials = []
        for i in range(1, 21):
            safety = random.randint(10, 100)
            stock = random.randint(0, 150)
            m, _ = Material.objects.get_or_create(
                code=f'MAT{i:04d}',
                defaults={
                    'name': f'物料{i}',
                    'spec_model': f'SPEC-{random.randint(1, 30)}',
                    'unit': random.choice(['件', '箱', '米']),
                    'safety_stock': safety,
                    'current_stock': stock,
                    'status': 'enabled',
                },
            )
            materials.append(m)

        templates = []
        template_count = max(15, n // 12)
        for i in range(1, template_count + 1):
            cat = random.choice(categories)
            step_count = random.randint(3, 8)
            steps = [{'name': f'步骤{j}', 'desc': f'执行步骤{j}'} for j in range(1, step_count + 1)]
            bom_count = random.randint(1, 4)
            bom = []
            for _ in range(bom_count):
                mat = random.choice(materials)
                bom.append({'materialCode': mat.code, 'qty': random.randint(1, 5)})
            t, _ = ProcessTemplate.objects.get_or_create(
                code=f'PT{i:04d}',
                defaults={
                    'name': f'工艺模板{i}',
                    'device_category': cat,
                    'version': f'v{random.randint(1, 3)}',
                    'standard_steps': steps,
                    'quality_standard': {'requirement': '检查无异常，参数达标。'},
                    'standard_bom': bom,
                    'status': 'enabled',
                    'audit_status': random.choice(['pending', 'approved']),
                },
            )
            templates.append(t)

        now = timezone.now()
        work_orders = []
        for i in range(1, n + 1):
            dev = devices[i - 1]
            tpl = random.choice(templates)
            planned_start = now - timedelta(days=random.randint(0, 40))
            planned_end = planned_start + timedelta(hours=random.randint(2, 48))
            status = random.choice([WorkOrderStatus.NEW, WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.TO_ACCEPT, WorkOrderStatus.COMPLETED])
            actual_start = planned_start + timedelta(hours=random.randint(0, 3)) if status != WorkOrderStatus.NEW else None
            actual_end = planned_end + timedelta(hours=random.randint(-2, 5)) if status == WorkOrderStatus.COMPLETED else None
            wo, _ = WorkOrder.objects.get_or_create(
                code=f'WO{i:05d}',
                defaults={
                    'device': dev,
                    'work_order_type': random.choice([WorkOrderType.MAINTENANCE, WorkOrderType.INSPECTION, WorkOrderType.REPAIR]),
                    'status': status,
                    'process_template': tpl,
                    'planned_start_time': planned_start,
                    'planned_end_time': planned_end,
                    'actual_start_time': actual_start,
                    'actual_end_time': actual_end,
                    'created_by': admin_user,
                    'owner': dev.owner,
                },
            )
            work_orders.append(wo)

        for wo in work_orders:
            tpl = wo.process_template
            steps = tpl.standard_steps if tpl else []
            if not steps:
                steps = [{'name': '默认步骤1', 'desc': ''}, {'name': '默认步骤2', 'desc': ''}]
            step_items = steps[: random.randint(2, min(len(steps), 8))]
            for s in step_items:
                qc = random.choice(['pending', 'pass', 'fail'])
                op_time = random_dt(now - timedelta(days=30), now)
                OperationExecution.objects.create(
                    work_order=wo,
                    operation_content=s.get('name') or '工序',
                    executor=random.choice(workers),
                    actual_time=op_time,
                    operation_record={'note': '已按要求执行'},
                    qc_result=qc,
                )

        for _ in range(n):
            mat = random.choice(materials)
            qty = random.randint(1, 10)
            biz_type = random.choice([LedgerBizType.INBOUND, LedgerBizType.OUTBOUND, LedgerBizType.ADJUST])
            change = qty if biz_type != LedgerBizType.OUTBOUND else -qty
            if change < 0 and mat.current_stock + change < 0:
                change = -int(mat.current_stock)
            operated_at = random_dt(now - timedelta(days=60), now)
            MaterialLedger.objects.create(
                material=mat,
                biz_no=random.choice(work_orders).code,
                biz_type=biz_type,
                quantity_change=change,
                operator=random.choice(users),
                operated_at=operated_at,
            )
            mat.current_stock = mat.current_stock + change
            mat.save(update_fields=['current_stock', 'updated_at'])

        for _ in range(max(30, n // 6)):
            mat = random.choice(materials)
            if mat.current_stock <= 0:
                continue
            qty = random.randint(1, min(5, int(mat.current_stock)))
            handled_at = random_dt(now - timedelta(days=30), now)
            nc = NonconformingItem.objects.create(
                material=mat,
                quantity=qty,
                phenomenon=random.choice(['尺寸不合格', '外观破损', '性能异常']),
                handling_method=random.choice(['返工', '退货', '报废']),
                result='已完成处理',
                handled_at=handled_at,
            )
            MaterialLedger.objects.create(
                material=mat,
                biz_no=f'NC:{nc.id}',
                biz_type=LedgerBizType.SCRAP,
                quantity_change=-qty,
                operator=admin_user,
                operated_at=handled_at,
            )
            mat.current_stock = mat.current_stock - qty
            mat.save(update_fields=['current_stock', 'updated_at'])

        for _ in range(max(50, n // 4)):
            dev = random.choice(devices)
            FaultRecord.objects.create(
                device=dev,
                phenomenon=random.choice(['异响', '温度过高', '漏油', '报警停机']),
                cause_analysis=random.choice(['润滑不足', '部件磨损', '接线松动', '参数漂移']),
                measures=random.choice(['加油润滑', '更换部件', '紧固接线', '重新标定']),
                recorded_at=random_dt(now - timedelta(days=90), now),
                status=random.choice(['pending', 'processing', 'done', 'closed']),
            )

        alert_result = recompute_alerts()
        self.stdout.write(self.style.SUCCESS(f"seed ok, alerts: {alert_result}"))
