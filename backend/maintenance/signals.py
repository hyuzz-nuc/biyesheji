from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Alert
from .serializers import AlertSerializer


@receiver(post_save, sender=Alert)
def broadcast_alert(sender, instance: Alert, created: bool, **kwargs):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    payload = {
        'event': 'created' if created else 'updated',
        'data': AlertSerializer(instance).data,
    }

    async_to_sync(channel_layer.group_send)(
        'alerts',
        {
            'type': 'alert.event',
            'payload': payload,
        },
    )

