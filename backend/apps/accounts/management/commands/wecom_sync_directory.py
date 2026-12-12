"""企微通讯录同步：python manage.py wecom_sync_directory [--dry-run] [--loop --hours 6]"""
import time

from django.core.management.base import BaseCommand

from apps.accounts import wecom_directory


class Command(BaseCommand):
    help = "sync wecom directory: bind / transfer / depart"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="只预览，不写库")
        parser.add_argument("--loop", action="store_true", help="常驻，每 --hours 小时同步一次")
        parser.add_argument("--hours", type=float, default=6)

    def handle(self, *args, **opts):
        while True:
            s = wecom_directory.sync_directory(dry_run=opts["dry_run"])
            self.stdout.write(
                f"{s['status']} enabled={s['enabled']} depts={s['departments']} "
                f"members={s['members']} linked={s['linked']} updated={s['updated']} "
                f"departed={s['departed']} unmatched={s['unmatched']}")
            if s.get("detail", {}).get("depart_skipped_reason"):
                self.stdout.write("离职停用跳过：" + s["detail"]["depart_skipped_reason"])
            if not opts["loop"]:
                return
            time.sleep(max(0.1, opts["hours"]) * 3600)
