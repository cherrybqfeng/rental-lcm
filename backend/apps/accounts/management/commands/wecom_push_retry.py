"""重投失败的企微提醒：python manage.py wecom_push_retry [--limit 50]"""
from django.core.management.base import BaseCommand

from apps.accounts import wecom_notify


class Command(BaseCommand):
    help = "retry failed wecom reminder pushes"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **opts):
        if not wecom_notify.enabled():
            self.stdout.write("企业微信推送未启用，未执行")
            return
        stats = wecom_notify.retry_failed(limit=opts["limit"])
        self.stdout.write(
            f"sent={stats['sent']} failed={stats['failed']} skipped={stats['skipped']}")
