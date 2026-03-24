from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('maintenance', '0004_materialrequest'),
    ]

    operations = [
        migrations.AlterField(
            model_name='materialrequest',
            name='device',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='material_requests',
                to='maintenance.device',
            ),
        ),
    ]
