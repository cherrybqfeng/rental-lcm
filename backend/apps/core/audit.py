"""留痕：所有写操作 / 登录 / 越权 / 导出统一走这里。"""
from django.db import transaction
from django.utils import timezone

from .models import AuditLog


def _client_ip(request):
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    return (xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")) or None


def audit(request, action, ref_type, ref_id, before_after=None, note="", basis_ref="", result="成功",
          actor=None, source="web"):
    user = getattr(request, "user", None)
    authed = bool(user and getattr(user, "is_authenticated", False))
    with transaction.atomic():
        year = timezone.now().year
        # 取当年最大序号 +1，而非 count()+1：留痕会被按保留期清理，用 count 会在删除后撞号（log_id 唯一约束）
        prefix = f"AL-{year}-"
        last = (AuditLog.objects.filter(log_id__startswith=prefix)
                .order_by("-log_id").values_list("log_id", flat=True).first())
        n = int(last.rsplit("-", 1)[1]) + 1 if last else 1
        return AuditLog.objects.create(
            log_id=f"AL-{year}-{n:05d}", ref_type=ref_type, ref_id=str(ref_id), action=action,
            actor=actor or (user.name if authed else ""),
            actor_role=(user.main_role_name if authed else ""),
            before_after=before_after, note=note[:500], basis_ref=basis_ref, result=result,
            source=getattr(request, "audit_source", source), source_ip=_client_ip(request),
        )
