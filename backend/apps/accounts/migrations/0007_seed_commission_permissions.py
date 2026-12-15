"""佣金纠错闭环：新增「查看」与「金额异议反馈」两项权限的默认授权。"""
from django.db import migrations

LEVELS = {
    "commission.view": {"决策人": "read", "招商": "read", "财务": "full", "物业": "none", "系统管理员": "full"},
    "commission.feedback": {"决策人": "none", "招商": "full", "财务": "full", "物业": "none", "系统管理员": "full"},
}


def seed(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")
    for code, by_role in LEVELS.items():
        for role in Role.objects.filter(name__in=by_role):
            RolePermission.objects.update_or_create(
                role=role, code=code,
                defaults={"level": by_role[role.name], "need_2fa": False},
            )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_seed_master_permissions")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
