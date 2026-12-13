"""基础数据维护：合作主体 / 收款账号 / 税率字典。

统一口径：可新增 / 编辑 / 停用（is_valid），前端不提供删除，后端亦不注册 DELETE。
账号全文只存 BankAccount.bank_account，对外一律只回末 4 位（mask_account）。
所有写操作写入审计留痕。
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Invalid
from domain.money import D

from .models import BankAccount, Entity, TaxRate
from .services import contract_detail, get_contract, mask_account, n


def _rate(v, field="税率"):
    """接口以百分数传入（6 表示 6%），库内存小数 0.06。"""
    try:
        r = Decimal(str(v))
    except (InvalidOperation, TypeError, ValueError):
        raise Invalid(f"{field}须为数字")
    if not 0 <= r <= 100:
        raise Invalid(f"{field}须在 0–100 之间")
    return (r / 100).quantize(Decimal("0.0001"))


def _pct(v):
    return n((v * 100).quantize(Decimal("0.01")) if v is not None else 0)


def _entity_item(e):
    return {"id": e.id, "credit_code": e.credit_code, "legal_entity": e.legal_entity,
            "tax_point": _pct(e.tax_point), "is_valid": e.is_valid}


def _account_item(a):
    return {"id": a.id, "account_id": a.account_id, "entity_id": a.entity_id,
            "entity_name": a.entity.legal_entity, "bank": a.bank, "account_name": a.account_name,
            "account_tail": a.bank_account[-4:], "account_no": mask_account(a.bank_account[-4:]),
            "is_default": a.is_default, "is_valid": a.is_valid}


def _tax_rate_item(t):
    return {"id": t.id, "code": t.code, "label": t.label, "rate": _pct(t.rate),
            "description": t.description, "is_valid": t.is_valid, "sort_order": t.sort_order}


# ───────────────────────── 合同结算主体 / 账号 / 税率 ─────────────────────────
class ContractBillingView(APIView):
    """在合同明细上绑定合作主体 / 收款账号 / 税率，均须为启用中的基础数据。

    写入前值快照：entity_name / credit_code / account_tail / tax_point，
    后续基础数据改名、停用或税率调整均不追溯历史合同与账单。
    """
    perm_map = {"PATCH": "receivable.manage"}

    @transaction.atomic
    def patch(self, request, cid):
        c = get_contract(cid)
        b = request.data
        before = {}
        if "entity_id" in b:
            e = Entity.objects.filter(pk=b["entity_id"]).first() if b["entity_id"] not in (None, "") else None
            if e and not e.is_valid:
                raise Invalid("该合作主体已停用，不可用于合同")
            before["entity_id"] = c.entity_id
            c.entity = e
            c.entity_name = e.legal_entity if e else ""
        if "account_id" in b:
            a = BankAccount.objects.select_related("entity").filter(pk=b["account_id"]).first() if b["account_id"] not in (None, "") else None
            if a and not a.is_valid:
                raise Invalid("该收款账号已停用，不可用于合同")
            if a and c.entity_id and a.entity_id != c.entity_id:
                raise Invalid("收款账号不属于当前合作主体")
            before["account_id"] = c.account_id
            c.account = a
            c.account_tail = a.bank_account[-4:] if a else ""
        if "tax_rate_id" in b:
            t = TaxRate.objects.filter(pk=b["tax_rate_id"]).first() if b["tax_rate_id"] not in (None, "") else None
            if t and not t.is_valid:
                raise Invalid("该税率已停用，不可用于合同")
            before["tax_point"] = float(c.tax_point)
            c.tax_rate = t
            c.tax_point = t.rate if t else D(0)
        if "need_invoice" in b:
            before["need_invoice"] = c.need_invoice
            c.need_invoice = bool(b["need_invoice"])
        # 不开票时适用税率固定 0%，与新建口径一致（税率按选择的走仅对开票生效）
        if not c.need_invoice and c.tax_point:
            before.setdefault("tax_point", float(c.tax_point))
            c.tax_point = D(0)
        if not before:
            raise Invalid("没有要修改的字段（合作主体 / 收款账号 / 税率 / 是否开票）")
        c.save()
        after = {"entity_id": c.entity_id, "entity_name": c.entity_name,
                 "account_id": c.account_id, "account_tail": c.account_tail,
                 "tax_rate_id": c.tax_rate_id, "tax_point": float(c.tax_point)}
        audit(request, "修改", "contract", c.contract_no, before_after={"before": before, "after": after},
              note="合同结算主体 / 账号 / 税率：" + str(b.get("reason") or "明细维护"))
        return Response(contract_detail(c))


# ───────────────────────── 合作主体 ─────────────────────────
class EntitiesView(APIView):
    perm_map = {"GET": "master.manage", "POST": "master.manage"}

    def get(self, request):
        qs = Entity.objects.all().order_by("legal_entity")
        return Response({"items": [_entity_item(e) for e in qs]})

    @transaction.atomic
    def post(self, request):
        b = request.data
        code = str(b.get("credit_code") or "").strip()
        name = str(b.get("legal_entity") or "").strip()
        if not code or not name:
            raise Invalid("统一社会信用代码与主体名称均必填")
        if Entity.objects.filter(credit_code=code).exists():
            raise Invalid("该统一社会信用代码已存在")
        e = Entity.objects.create(credit_code=code, legal_entity=name, tax_point=_rate(b.get("tax_point", 0), "默认税率"),
                                  is_valid=bool(b.get("is_valid", True)))
        audit(request, "新建", "entity", e.credit_code, before_after={"after": _entity_item(e)}, note=f"合作主体 {name}")
        return Response(_entity_item(e), status=201)


class EntityDetailView(APIView):
    perm_map = {"PUT": "master.manage"}

    @transaction.atomic
    def put(self, request, pk):
        e = Entity.objects.filter(pk=pk).first()
        if not e:
            raise ApiError("NOT_FOUND", "合作主体不存在", 404)
        b = request.data
        before = _entity_item(e)
        if "legal_entity" in b and str(b["legal_entity"]).strip():
            e.legal_entity = str(b["legal_entity"]).strip()
        if "tax_point" in b:
            e.tax_point = _rate(b["tax_point"], "默认税率")
        if "is_valid" in b:
            e.is_valid = bool(b["is_valid"])
        e.save()
        after = _entity_item(e)
        audit(request, "修改", "entity", e.credit_code, before_after={"before": before, "after": after},
              note=f"合作主体 {e.legal_entity}" + ("（停用）" if not e.is_valid else ""))
        return Response(after)


# ───────────────────────── 收款账号 ─────────────────────────
class BankAccountsView(APIView):
    perm_map = {"GET": "master.manage", "POST": "master.manage"}

    def get(self, request):
        qs = BankAccount.objects.select_related("entity").all().order_by("entity__legal_entity", "account_id")
        return Response({"items": [_account_item(a) for a in qs]})

    @transaction.atomic
    def post(self, request):
        b = request.data
        entity = Entity.objects.filter(pk=b.get("entity_id"), is_valid=True).first()
        if not entity:
            raise Invalid("合作主体不存在或已停用")
        full = str(b.get("bank_account") or "").strip()
        bank = str(b.get("bank") or "").strip()
        name = str(b.get("account_name") or "").strip()
        if not full or not bank or not name:
            raise Invalid("账号、开户行、账户名称均必填")
        if name != entity.legal_entity:
            raise Invalid("账户名称须与合作主体名称一致，禁止个人账户")
        if BankAccount.objects.filter(bank_account=full).exists():
            raise Invalid("该收款账号已存在")
        last = BankAccount.objects.order_by("-id").values_list("account_id", flat=True).first()
        seq = int(last[2:]) + 1 if last and str(last).startswith("BA") and str(last)[2:].isdigit() else 1
        aid = f"BA{seq:04d}"
        while BankAccount.objects.filter(account_id=aid).exists():
            seq += 1
            aid = f"BA{seq:04d}"
        a = BankAccount.objects.create(account_id=aid, entity=entity, bank_account=full, bank=bank,
                                       account_name=name, is_default=bool(b.get("is_default", False)),
                                       is_valid=bool(b.get("is_valid", True)))
        audit(request, "新建", "bank_account", a.account_id, before_after={"after": _account_item(a)}, note=f"收款账号 {bank} {mask_account(a.bank_account[-4:])}")
        return Response(_account_item(a), status=201)


class BankAccountDetailView(APIView):
    perm_map = {"PUT": "master.manage"}

    @transaction.atomic
    def put(self, request, pk):
        a = BankAccount.objects.select_related("entity").filter(pk=pk).first()
        if not a:
            raise ApiError("NOT_FOUND", "收款账号不存在", 404)
        b = request.data
        before = _account_item(a)
        name_changed = False
        if "entity_id" in b:
            entity = Entity.objects.filter(pk=b["entity_id"], is_valid=True).first()
            if not entity:
                raise Invalid("合作主体不存在或已停用")
            if entity.id != a.entity_id:
                name_changed = True
            a.entity = entity
        for f in ("bank", "account_name"):
            if f in b and str(b[f]).strip():
                if f == "account_name" and str(b[f]).strip() != a.account_name:
                    name_changed = True
                setattr(a, f, str(b[f]).strip())
        if "bank_account" in b and str(b["bank_account"]).strip():
            full = str(b["bank_account"]).strip()
            if BankAccount.objects.filter(bank_account=full).exclude(pk=pk).exists():
                raise Invalid("该收款账号已存在")
            a.bank_account = full
        if name_changed and a.account_name != a.entity.legal_entity:
            raise Invalid("账户名称须与合作主体名称一致，禁止个人账户")
        if "is_default" in b:
            a.is_default = bool(b["is_default"])
        if "is_valid" in b:
            a.is_valid = bool(b["is_valid"])
        a.save()
        after = _account_item(a)
        audit(request, "修改", "bank_account", a.account_id, before_after={"before": before, "after": after},
              note=f"收款账号 {a.bank} {mask_account(a.bank_account[-4:])}" + ("（停用）" if not a.is_valid else ""))
        return Response(after)


# ───────────────────────── 税率字典 ─────────────────────────
class TaxRatesView(APIView):
    perm_map = {"GET": "master.manage", "POST": "master.manage"}

    def get(self, request):
        return Response({"items": [_tax_rate_item(t) for t in TaxRate.objects.all()]})

    @transaction.atomic
    def post(self, request):
        b = request.data
        code = str(b.get("code") or "").strip()
        label = str(b.get("label") or "").strip()
        if not code or not label:
            raise Invalid("编码与名称均必填")
        if TaxRate.objects.filter(code=code).exists():
            raise Invalid("该税率编码已存在")
        t = TaxRate.objects.create(code=code, label=label, rate=_rate(b.get("rate", 0)),
                                   description=str(b.get("description") or "")[:200],
                                   is_valid=bool(b.get("is_valid", True)), sort_order=int(b.get("sort_order", 0)))
        audit(request, "新建", "tax_rate", t.code, before_after={"after": _tax_rate_item(t)}, note=f"税率 {t.label}")
        return Response(_tax_rate_item(t), status=201)


class TaxRateDetailView(APIView):
    perm_map = {"PUT": "master.manage"}

    @transaction.atomic
    def put(self, request, pk):
        t = TaxRate.objects.filter(pk=pk).first()
        if not t:
            raise ApiError("NOT_FOUND", "税率不存在", 404)
        b = request.data
        before = _tax_rate_item(t)
        if "code" in b and str(b["code"]).strip() and str(b["code"]).strip() != t.code:
            if TaxRate.objects.filter(code=str(b["code"]).strip()).exists():
                raise Invalid("该税率编码已存在")
            t.code = str(b["code"]).strip()
        if "label" in b and str(b["label"]).strip():
            t.label = str(b["label"]).strip()
        if "rate" in b:
            t.rate = _rate(b["rate"])
        if "description" in b:
            t.description = str(b["description"] or "")[:200]
        if "sort_order" in b:
            t.sort_order = int(b["sort_order"])
        if "is_valid" in b:
            t.is_valid = bool(b["is_valid"])
        t.save()
        after = _tax_rate_item(t)
        audit(request, "修改", "tax_rate", t.code, before_after={"before": before, "after": after},
              note=f"税率 {t.label}" + ("（停用）" if not t.is_valid else ""))
        return Response(after)
