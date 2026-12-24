import secrets
import core.models
from django.db import migrations, models


def populate_qr_tokens(apps, schema_editor):
    RestaurantTable = apps.get_model('core', 'RestaurantTable')
    for table in RestaurantTable.objects.all():
        table.qr_token = secrets.token_urlsafe(16)
        table.save(update_fields=['qr_token'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_demoinquiry_restaurant_is_demo'),
    ]

    operations = [
        migrations.AddField(
            model_name='restauranttable',
            name='is_active',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='restauranttable',
            name='name',
            field=models.CharField(blank=True, default='', max_length=60),
        ),
        migrations.AddField(
            model_name='restauranttable',
            name='qr_token',
            field=models.CharField(max_length=48, null=True),
        ),
        migrations.RunPython(populate_qr_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='restauranttable',
            name='qr_token',
            field=models.CharField(default=core.models.generate_qr_token, max_length=48, unique=True),
        ),
        migrations.AlterUniqueTogether(
            name='restauranttable',
            unique_together={('restaurant', 'table_number')},
        ),
    ]
