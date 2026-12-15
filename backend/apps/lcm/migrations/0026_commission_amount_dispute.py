from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('lcm', '0025_four_level_unit_prices'),
    ]

    operations = [
        migrations.AddField(
            model_name='commission',
            name='amount_original',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
        ),
        migrations.AddField(
            model_name='commission',
            name='dispute_reason',
            field=models.CharField(blank=True, max_length=300),
        ),
        migrations.AddField(
            model_name='commission',
            name='dispute_by',
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name='commission',
            name='dispute_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='commission',
            name='amend_reason',
            field=models.CharField(blank=True, max_length=300),
        ),
        migrations.AddField(
            model_name='commission',
            name='amend_by',
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name='commission',
            name='amend_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
