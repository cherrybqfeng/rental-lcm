"""新增基础数据查看 / 维护权限，并写入五角色默认授权。"""
from django.db import migrations

LEVELS = {
    "master.manage": {"决策人": "read", "招商": "read", "财务": "read", "物业": "read", "系统管理员": "full"},
}
SENSITIVE = {"master.manage"}


def seed(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")
    for code, by_role in LEVELS.items():
        for role in Role.objects.filter(name__in=by_role):
            RolePermission.objects.update_or_create(
                role=role, code=code,
                defaults={"level": by_role[role.name], "need_2fa": code in SENSITIVE},
            )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_seed_agent_permissions")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
