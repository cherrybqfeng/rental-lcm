from django.db import migrations, models


def fill_payable_no(apps, schema_editor):
    """历史佣金回填独立应付编号：按计提月份 PY-YYYYMM-NNNN 顺序生成。"""
    Commission = apps.get_model("lcm", "Commission")
    counters = {}
    for c in Commission.objects.order_by("id"):
        # 历史单优先用创建日的年月，无创建日回退到计提单号年份
        if c.created_at is not None:
            ym = c.created_at.strftime("%Y%m")
        else:
            digits = "".join(ch for ch in c.settle_no if ch.isdigit())[:6]
            ym = digits if len(digits) == 6 else "202601"
        prefix = f"PY-{ym}-"
        seq = counters.get(prefix, 0) + 1
        candidate = f"{prefix}{seq:04d}"
        while Commission.objects.filter(payable_no=candidate).exists():
            seq += 1
            candidate = f"{prefix}{seq:04d}"
        counters[prefix] = seq
        c.payable_no = candidate
        c.save(update_fields=["payable_no"])


class Migration(migrations.Migration):

    dependencies = [
        ("lcm", "0026_commission_amount_dispute"),
    ]

    operations = [
        migrations.AddField(
            model_name="commission",
            name="payable_no",
            field=models.CharField(blank=True, max_length=24, null=True, unique=True),
        ),
        migrations.RunPython(fill_payable_no, migrations.RunPython.noop),
    ]
