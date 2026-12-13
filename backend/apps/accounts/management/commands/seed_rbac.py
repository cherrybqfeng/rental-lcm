"""初始化五角色与权限矩阵；可选创建首个系统管理员（口令从环境变量读取，首次登录强制改密）。

  python manage.py seed_rbac
  ADMIN_USERNAME=admin ADMIN_INITIAL_PASSWORD=*** python manage.py seed_rbac --admin
"""
import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, RolePermission, User
from apps.accounts.rbac import MATRIX, ROLES, SENSITIVE, SYSTEM_ROLE

DESC = {"决策人": "查看全局 · 审批执行（不录单据）", "招商": "合同 / 客户 / 报价 / 退租发起 / 房源新建",
        "财务": "收款 / 对账 / 佣金 / 收款计划", "物业": "房源 / 矩阵 / 现场验收 / 房源编辑与拆分",
        "系统管理员": "全部 + 账号 / 角色 / 基础数据 / 备份"}


class Command(BaseCommand):
    help = "seed roles and permission matrix"

    def add_arguments(self, p):
        p.add_argument("--admin", action="store_true", help="创建首个系统管理员")

    def handle(self, *a, **o):
        for name in ROLES:
            role, _ = Role.objects.get_or_create(name=name, defaults={"is_system": name == SYSTEM_ROLE,
                                                                      "description": DESC[name]})
            for code, (_, levels) in MATRIX.items():
                RolePermission.objects.update_or_create(
                    role=role, code=code,
                    defaults={"level": levels[ROLES.index(name)], "need_2fa": code in SENSITIVE})
        self.stdout.write(f"roles={Role.objects.count()} perms={RolePermission.objects.count()}")
        if o["admin"]:
            user, pw = os.environ.get("ADMIN_USERNAME"), os.environ.get("ADMIN_INITIAL_PASSWORD")
            if not user or not pw:
                raise CommandError("需设置 ADMIN_USERNAME 与 ADMIN_INITIAL_PASSWORD 环境变量")
            if not User.objects.filter(username=user).exists():
                role = Role.objects.get(name=SYSTEM_ROLE)
                u = User.objects.create_user(user, password=pw, name="系统管理员", main_role=role,
                                             status="启用", must_change_password=True)
                u.roles.add(role)
                self.stdout.write(f"admin user created: {user}（首次登录须改密）")
