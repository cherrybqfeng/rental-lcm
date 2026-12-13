"""基础数据：预置常用付款方式（押 X 付 Y）。"""
from django.db import migrations

PAY_TERMS = [
    ("押一付一", 1, 1, 1, "月付"),
    ("押一付三", 1, 3, 2, "季付"),
    ("押二付一", 2, 1, 3, "月付"),
    ("押二付三", 2, 3, 4, "季付"),
    ("押三付一", 3, 1, 5, "月付"),
    ("押三付三", 3, 3, 6, "季付·默认"),
]


def seed(apps, schema_editor):
    PayTermsDict = apps.get_model("lcm", "PayTermsDict")
    for code, deposit_months, cycle_months, sort_order, description in PAY_TERMS:
        PayTermsDict.objects.get_or_create(
            code=code,
            defaults={
                "deposit_months": deposit_months,
                "cycle_months": cycle_months,
                "sort_order": sort_order,
                "description": description,
                "is_active": True,
                "created_by": "系统预置",
            },
        )


class Migration(migrations.Migration):
    dependencies = [("lcm", "0010_master_data_billing")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
