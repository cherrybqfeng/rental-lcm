from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("lcm", "0027_commission_payable_no"),
    ]

    operations = [
        migrations.CreateModel(
            name="DepositRefund",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("refund_no", models.CharField(max_length=24, unique=True)),
                ("payable_no", models.CharField(blank=True, max_length=24, null=True, unique=True)),
                ("tenant_name", models.CharField(blank=True, max_length=64)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("paid", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ("status", models.CharField(default="待核销", max_length=8)),
                ("apply_date", models.DateField(blank=True, null=True)),
                ("refund_due_date", models.DateField(blank=True, null=True)),
                ("settle_date", models.DateField(blank=True, null=True)),
                ("voucher", models.CharField(blank=True, max_length=40)),
                ("calc", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True, null=True, blank=True)),
                ("contract", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deposit_refunds", to="lcm.contract")),
                ("exit", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="deposit_refund", to="lcm.exit")),
            ],
        ),
        migrations.CreateModel(
            name="DepositRefundPayment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("paid_date", models.DateField()),
                ("voucher_no", models.CharField(blank=True, max_length=40)),
                ("remark", models.CharField(blank=True, max_length=300)),
                ("operator", models.CharField(blank=True, max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("refund", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="lcm.depositrefund")),
                ("reverses", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reversal", to="lcm.depositrefundpayment")),
            ],
        ),
        migrations.AddField(
            model_name="exit",
            name="supplement_bill_no",
            field=models.CharField(blank=True, max_length=24),
        ),
    ]
