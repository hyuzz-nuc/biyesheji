from django.contrib import admin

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
)

admin.site.register(DeviceCategory)
admin.site.register(Device)
admin.site.register(ProcessTemplate)
admin.site.register(WorkOrder)
admin.site.register(OperationExecution)
admin.site.register(Material)
admin.site.register(MaterialLedger)
admin.site.register(MaterialRequest)
admin.site.register(NonconformingItem)
admin.site.register(FaultRecord)
admin.site.register(Alert)
