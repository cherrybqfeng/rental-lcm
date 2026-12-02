"""每日 08:00（Asia/Shanghai）提醒扫描。  --loop：常驻，睡到下一个 08:00 再扫。"""
import logging
import time
from datetime import datetime, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.lcm.views import run_scan

log = logging.getLogger(__name__)


def seconds_until_8am():
    now = timezone.localtime()
    nxt = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


class Command(BaseCommand):
    help = "run daily reminder scan"

    def add_arguments(self, p):
        p.add_argument("--loop", action="store_true")

    def handle(self, *a, **o):
        while True:
            if o["loop"]:
                time.sleep(seconds_until_8am())
            try:
                n = run_scan()
                self.stdout.write(f"{datetime.now():%F %T} reminders created={n}")
            except Exception:  # 失败不退出常驻进程；/healthz 与告警另行覆盖
                log.exception("reminder scan failed")
                if not o["loop"]:
                    raise
            if not o["loop"]:
                return
