from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('maintenance', '0005_materialrequest_device_nullable'),
    ]

    operations = [
        migrations.AddField(
            model_name='nonconformingitem',
            name='quantity',
            field=models.PositiveIntegerField(default=1),
        ),
    ]

