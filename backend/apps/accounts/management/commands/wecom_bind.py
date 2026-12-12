"""把企业微信 userid 绑定到已存在的本地账号。

  python manage.py wecom_bind <企微userid> <本地username> [--corp-id CORP_ID]
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User, WecomIdentity


class Command(BaseCommand):
    help = "绑定企业微信 userid 与本地账号"

    def add_arguments(self, parser):
        parser.add_argument("userid")
        parser.add_argument("username")
        parser.add_argument("--corp-id", dest="corp_id", default=None)

    def handle(self, *args, **opts):
        corp = opts["corp_id"] or settings.WECOM_CORP_ID
        if not corp:
            raise CommandError("需配置 WECOM_CORP_ID 或传 --corp-id")
        try:
            user = User.objects.get(username=opts["username"])
        except User.DoesNotExist:
            raise CommandError(f"本地账号不存在：{opts['username']}")
        ident, created = WecomIdentity.objects.update_or_create(
            corp_id=corp, userid=opts["userid"],
            defaults={"user": user, "bound_by": "admin"})
        verb = "新建绑定" if created else "更新绑定"
        self.stdout.write(f"{verb}: {corp}/{opts['userid']} → {user.username}（{user.name}）")
