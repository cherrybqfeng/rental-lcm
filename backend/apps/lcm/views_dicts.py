"""数据字典管理接口。"""
from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Invalid
from .models import DictItem, DictType


# ───────────────────────── 字典类型 ─────────────────────────
class DictTypesView(APIView):
    perm_map = {"GET": "user.view", "POST": "admin.manage"}

    def get(self, request):
        items = list(DictType.objects.all().order_by("sort_order", "code").values(
            "id", "code", "name", "description", "is_active", "sort_order"
        ))
        return Response({"items": items})

    @transaction.atomic
    def post(self, request):
        b = request.data
        code = str(b.get("code", "")).strip()
        name = str(b.get("name", "")).strip()
        if not code or not name:
            raise Invalid("code 与 name 均必填")
        if DictType.objects.filter(code=code).exists():
            raise Invalid("该字典类型已存在")
        item = DictType.objects.create(
            code=code,
            name=name,
            description=str(b.get("description", "")).strip()[:200],
            is_active=bool(b.get("is_active", True)),
            sort_order=int(b.get("sort_order", 0)),
        )
        audit(request, "新建", "dict_type", item.code, note=f"字典类型 {item.name}")
        return Response({"id": item.id, "code": item.code, "name": item.name}, status=201)


class DictTypeDetailView(APIView):
    perm_map = {"PUT": "admin.manage", "DELETE": "admin.manage"}

    @transaction.atomic
    def put(self, request, pk):
        item = DictType.objects.filter(pk=pk).first()
        if not item:
            raise ApiError("NOT_FOUND", "字典类型不存在", 404)
        b = request.data
        if "code" in b and str(b["code"]).strip() != item.code:
            if DictType.objects.filter(code=str(b["code"]).strip()).exists():
                raise Invalid("该字典类型已存在")
            item.code = str(b["code"]).strip()
        if "name" in b:
            item.name = str(b["name"]).strip()
        if "description" in b:
            item.description = str(b["description"]).strip()[:200]
        if "is_active" in b:
            item.is_active = bool(b["is_active"])
        if "sort_order" in b:
            item.sort_order = int(b["sort_order"])
        item.save()
        audit(request, "修改", "dict_type", item.code, note=f"字典类型 {item.name}")
        return Response({"id": item.id, "code": item.code})

    @transaction.atomic
    def delete(self, request, pk):
        item = DictType.objects.filter(pk=pk).first()
        if not item:
            raise ApiError("NOT_FOUND", "字典类型不存在", 404)
        item.delete()
        audit(request, "删除", "dict_type", item.code, note=f"字典类型 {item.name}")
        return Response(status=204)


# ───────────────────────── 字典项 ─────────────────────────
class DictItemsView(APIView):
    perm_map = {"GET": "user.view", "POST": "admin.manage"}

    def get(self, request):
        type_code = request.query_params.get("type_code")
        qs = DictItem.objects.select_related("type")
        if type_code:
            qs = qs.filter(type__code=type_code)
        items = list(qs.order_by("type__sort_order", "type__code", "sort_order", "code").values(
            "id", "type_id", "type__code", "type__name", "code", "label", "description", "is_active", "sort_order",
            "deposit_months", "cycle_months"
        ))
        # Flatten type info and convert None to null
        for it in items:
            it["type_code"] = it.pop("type__code")
            it["type_name"] = it.pop("type__name")
        return Response({"items": items})

    @transaction.atomic
    def post(self, request):
        b = request.data
        type_code = str(b.get("type_code", "")).strip()
        code = str(b.get("code", "")).strip()
        label = str(b.get("label", "")).strip()
        if not type_code or not code or not label:
            raise Invalid("type_code、code、label 均必填")
        dtype = DictType.objects.filter(code=type_code).first()
        if not dtype:
            raise Invalid("字典类型不存在")
        if DictItem.objects.filter(type=dtype, code=code).exists():
            raise Invalid("该字典项已存在")
        item = DictItem.objects.create(
            type=dtype,
            code=code,
            label=label,
            description=str(b.get("description", "")).strip()[:200],
            is_active=bool(b.get("is_active", True)),
            sort_order=int(b.get("sort_order", 0)),
        )
        audit(request, "新建", "dict_item", f"{dtype.code}:{item.code}", note=f"{dtype.name} - {item.label}")
        return Response({"id": item.id, "code": item.code, "label": item.label}, status=201)


class DictItemDetailView(APIView):
    perm_map = {"PUT": "admin.manage", "DELETE": "admin.manage"}

    @transaction.atomic
    def put(self, request, pk):
        item = DictItem.objects.select_related("type").filter(pk=pk).first()
        if not item:
            raise ApiError("NOT_FOUND", "字典项不存在", 404)
        b = request.data
        if "code" in b and str(b["code"]).strip() != item.code:
            if DictItem.objects.filter(type=item.type, code=str(b["code"]).strip()).exists():
                raise Invalid("该字典项已存在")
            item.code = str(b["code"]).strip()
        if "label" in b:
            item.label = str(b["label"]).strip()
        if "description" in b:
            item.description = str(b["description"]).strip()[:200]
        if "is_active" in b:
            item.is_active = bool(b["is_active"])
        if "sort_order" in b:
            item.sort_order = int(b["sort_order"])
        if "deposit_months" in b:
            item.deposit_months = int(b["deposit_months"]) if b["deposit_months"] is not None else None
        if "cycle_months" in b:
            item.cycle_months = int(b["cycle_months"]) if b["cycle_months"] is not None else None
        item.save()
        audit(request, "修改", "dict_item", f"{item.type.code}:{item.code}", note=f"{item.type.name} - {item.label}")
        return Response({"id": item.id, "code": item.code})

    @transaction.atomic
    def delete(self, request, pk):
        item = DictItem.objects.select_related("type").filter(pk=pk).first()
        if not item:
            raise ApiError("NOT_FOUND", "字典项不存在", 404)
        key = f"{item.type.code}:{item.code}"
        item.delete()
        audit(request, "删除", "dict_item", key, note=f"{item.type.name} - {item.label}")
        return Response(status=204)
