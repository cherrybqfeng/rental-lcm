# Generated manually：合作主体 / 收款账号 / 税率字典的合同与账单快照
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("lcm", "0009_contract_soft_delete"),
    ]

    operations = [
        migrations.CreateModel(
            name="TaxRate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=16, unique=True)),
                ("label", models.CharField(max_length=32)),
                ("rate", models.DecimalField(decimal_places=4, max_digits=5)),
                ("description", models.CharField(blank=True, max_length=200)),
                ("is_valid", models.BooleanField(default=True)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["sort_order", "code"]},
        ),
        migrations.AddField(
            model_name="contract",
            name="entity",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="lcm.entity"),
        ),
        migrations.AddField(
            model_name="contract",
            name="entity_name",
            field=models.CharField(blank=True, max_length=128),
        ),
        migrations.AddField(
            model_name="contract",
            name="tax_rate",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="lcm.taxrate"),
        ),
        migrations.AddField(
            model_name="receivable",
            name="entity_name",
            field=models.CharField(blank=True, max_length=128),
        ),
        migrations.AddField(
            model_name="receivable",
            name="entity_credit_code",
            field=models.CharField(blank=True, max_length=18),
        ),
    ]
