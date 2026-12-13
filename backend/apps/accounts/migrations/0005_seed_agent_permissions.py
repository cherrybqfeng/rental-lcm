"""把中介新增 / 编辑 / 删除 / 合作状态变更写入五角色权限矩阵。"""
from django.db import migrations

LEVELS = {
    "agent.add": {"决策人": "none", "招商": "full", "财务": "none", "物业": "none", "系统管理员": "full"},
    "agent.edit": {"决策人": "none", "招商": "full", "财务": "none", "物业": "none", "系统管理员": "full"},
    "agent.delete": {"决策人": "none", "招商": "none", "财务": "none", "物业": "none", "系统管理员": "full"},
    "agent.status": {"决策人": "none", "招商": "full", "财务": "none", "物业": "none", "系统管理员": "full"},
}
SENSITIVE = {"agent.delete"}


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
    dependencies = [("accounts", "0004_wecomdirectorysync_wecomdirectorymember")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
