"""中介合作状态与软删除：停用后不可被新合同选择，删除仅标记。"""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("lcm", "0012_agent_fee_rule")]

    operations = [
        migrations.AddField(
            model_name="agent",
            name="is_active",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="agent",
            name="is_deleted",
            field=models.BooleanField(default=False),
        ),
    ]
