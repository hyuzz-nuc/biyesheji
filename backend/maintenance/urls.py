from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AlertViewSet,
    AnalyticsView,
    DeviceCategoryViewSet,
    DeviceViewSet,
    FaultRecordViewSet,
    MaterialLedgerViewSet,
    MaterialRequestViewSet,
    MaterialViewSet,
    NonconformingItemViewSet,
    OperationExecutionViewSet,
    ProcessTemplateViewSet,
    UserViewSet,
    WorkOrderViewSet,
)

router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')
router.register(r'device-categories', DeviceCategoryViewSet, basename='device-category')
router.register(r'devices', DeviceViewSet, basename='device')
router.register(r'process-templates', ProcessTemplateViewSet, basename='process-template')
router.register(r'work-orders', WorkOrderViewSet, basename='work-order')
router.register(r'operation-executions', OperationExecutionViewSet, basename='operation-execution')
router.register(r'materials', MaterialViewSet, basename='material')
router.register(r'material-ledgers', MaterialLedgerViewSet, basename='material-ledger')
router.register(r'material-requests', MaterialRequestViewSet, basename='material-request')
router.register(r'nonconforming-items', NonconformingItemViewSet, basename='nonconforming-item')
router.register(r'fault-records', FaultRecordViewSet, basename='fault-record')
router.register(r'alerts', AlertViewSet, basename='alert')

urlpatterns = [
    path('', include(router.urls)),
    path('analytics/', AnalyticsView.as_view(), name='analytics'),
]
