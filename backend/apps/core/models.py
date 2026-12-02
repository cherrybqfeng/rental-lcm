from django.db import models


class AuditLog(models.Model):
    """只增不改的留痕表：多态引用 ref_type + ref_id，不建物理外键。"""

    ACTIONS = ["新建", "修改", "审批", "作废", "导出", "登录", "登出", "锁定", "解锁", "重置密码",
               "授权", "回收授权", "移交", "越权拒绝", "登录失败"]
    log_id = models.CharField(max_length=24, unique=True)  # AL-YYYY-NNNNN
    ref_type = models.CharField(max_length=24, db_index=True)
    ref_id = models.CharField(max_length=64, db_index=True)
    action = models.CharField(max_length=16)
    actor = models.CharField(max_length=64, blank=True)
    actor_role = models.CharField(max_length=16, blank=True)
    acted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    before_after = models.JSONField(null=True, blank=True)
    note = models.CharField(max_length=500, blank=True)
    basis_ref = models.CharField(max_length=64, blank=True)
    effective_from = models.DateField(null=True, blank=True)
    source = models.CharField(max_length=8, default="web")  # web / api / import / mp
    source_ip = models.GenericIPAddressField(null=True, blank=True)
    result = models.CharField(max_length=8, default="成功")

    class Meta:
        indexes = [models.Index(fields=["ref_type", "ref_id", "acted_at"])]
        ordering = ["-acted_at", "-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("audit_log 只增不改")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("audit_log 不可删除")


class IdempotencyRecord(models.Model):
    key = models.CharField(max_length=80)
    user_id = models.BigIntegerField()
    path = models.CharField(max_length=200)
    status_code = models.PositiveSmallIntegerField()
    response = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("key", "user_id", "path")]
