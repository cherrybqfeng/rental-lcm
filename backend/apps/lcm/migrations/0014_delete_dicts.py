"""移除通用数据字典：付款方式已改为独立维护，字典类型与字典项不再使用。"""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("lcm", "0013_agent_management")]

    operations = [
        migrations.DeleteModel(name="DictItem"),
        migrations.DeleteModel(name="DictType"),
    ]
