"""按保留期清理低价值留痕：只删「登录 / 登出 / 登录失败」，业务变更（新建/修改/审批/作废/导出/授权/移交/重置密码 等）永久保留。

用法：
  python manage.py prune_audit                 # 演示（dry-run），只报数量不删
  python manage.py prune_audit --apply         # 实际执行，删除阈值用环境变量 AUDIT_LOGIN_RETENTION_DAYS（默认 90）
  python manage.py prune_audit --days 30 --apply
  python manage.py prune_audit --days 0        # 关闭（永久保留）

设计要点：
- 默认 dry-run：不加 --apply 绝不删除
- 只删白名单动作，其余动作无论多老都不碰
- 删除动作本身写入留痕（actor=scheduler, ref=audit-login），保证「清理」这件事可追溯
"""
import os

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog

# 仅这些动作属于「高频低价值」；越权拒绝、锁定等安全信号一律保留
PRUNABLE_ACTIONS = ("登录", "登出", "登录失败")


class Command(BaseCommand):
    help = "按保留期清理登录类留痕（业务变更永久保留）；默认 dry-run"

    def add_arguments(self, p):
        p.add_argument("--days", type=int, default=None, help="保留天数；0 表示关闭清理")
        p.add_argument("--apply", action="store_true", help="实际删除（默认只统计）")
        p.add_argument("--batch", type=int, default=5000, help="分批删除的每批条数")

    def handle(self, *a, **o):
        days = o["days"]
        if days is None:
            try:
                days = int(os.environ.get("AUDIT_LOGIN_RETENTION_DAYS", "90") or 0)
            except ValueError:
                days = 90
        if days <= 0:
            self.stdout.write("保留期未启用（AUDIT_LOGIN_RETENTION_DAYS<=0），不做清理")
            return

        cutoff = timezone.now() - timezone.timedelta(days=days)
        qs = AuditLog.objects.filter(action__in=PRUNABLE_ACTIONS, acted_at__lt=cutoff)
        total = qs.count()
        if not o["apply"]:
            self.stdout.write(f"[dry-run] 阈值 {days} 天（早于 {cutoff:%F %T}），可清理 {total} 条登录类留痕")
            return
        if total == 0:
            self.stdout.write(f"阈值 {days} 天，无过期登录类留痕")
            return

        deleted = 0
        while True:
            ids = list(qs.values_list("id", flat=True)[:o["batch"]])
            if not ids:
                break
            d, _ = AuditLog.objects.filter(id__in=ids).delete()  # 非白名单动作不在 qs 内，不会被误删
            deleted += d
            if d == 0:
                break
        # 清理动作本身留痕，便于追溯「哪次清理删了多少」
        audit(None, "修改", "audit", "audit-login", actor="scheduler",
              before_after={"retention_days": days, "deleted": deleted, "cutoff": cutoff.strftime("%F %T")},
              note=f"按保留期清理登录类留痕 {deleted} 条（阈值 {days} 天），业务变更永久保留", source="scheduler")
        self.stdout.write(f"已清理 {deleted} 条登录类留痕（阈值 {days} 天）")
