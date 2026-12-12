"""数据字典管理：通用字典类型 + 字典项。"""
from django.db import models


class DictType(models.Model):
    """字典类型：如 unit_status、tenant_type、pay_terms、contract_lc 等。"""
    code = models.CharField(max_length=32, unique=True, help_text="内部编码，如 unit_status")
    name = models.CharField(max_length=64, help_text="显示名称，如 房号状态")
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "code"]

    def __str__(self):
        return f"{self.code} ({self.name})"


class DictItem(models.Model):
    """字典项：属于某个 DictType。"""
    type = models.ForeignKey(DictType, on_delete=models.CASCADE, related_name="items")
    code = models.CharField(max_length=64, help_text="值编码，如 在租")
    label = models.CharField(max_length=128, help_text="显示文本，如 在租")
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "code"]
        unique_together = [("type", "code")]

    def __str__(self):
        return f"{self.type.code}:{self.code}"
