"""中介费规则：从全局版本表迁移为每个中介独立配置，并删除全局规则表。"""
from decimal import Decimal

from django.db import migrations, models


def copy_global_rule(apps, schema_editor):
    Agent = apps.get_model("lcm", "Agent")
    GlobalRule = apps.get_model("lcm", "AgencyFeeRule")
    rule = (GlobalRule.objects.filter(effective_to__isnull=True).order_by("-version_no").first()
            or GlobalRule.objects.order_by("-version_no").first())
    if rule:
        Agent.objects.update(
            fee_months=rule.months,
            fee_renew_pct=rule.renew_pct,
            fee_gap_days=rule.gap_days,
        )


class Migration(migrations.Migration):
    dependencies = [("lcm", "0011_seed_pay_terms")]

    operations = [
        migrations.AddField(
            model_name="agent",
            name="fee_months",
            field=models.DecimalField(decimal_places=2, default=Decimal("1.50"), max_digits=4),
        ),
        migrations.AddField(
            model_name="agent",
            name="fee_renew_pct",
            field=models.DecimalField(decimal_places=2, default=Decimal("50.00"), max_digits=5),
        ),
        migrations.AddField(
            model_name="agent",
            name="fee_gap_days",
            field=models.PositiveSmallIntegerField(default=90),
        ),
        migrations.RunPython(copy_global_rule, migrations.RunPython.noop),
        migrations.DeleteModel(name="AgencyFeeRule"),
    ]
