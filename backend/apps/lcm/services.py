"""业务服务：序列化、编号生成、幂等、查找。视图只做校验/权限/编排，计算全在 domain/。"""
import functools
from datetime import date

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.response import Response

from apps.core.errors import ApiError, Conflict
from apps.core.models import IdempotencyRecord
from domain.money import D, q4
from domain import unit_price as up

from .models import Commission, Contract, Exit


def n(x):
    """金额/数值输出为 JSON number（DB 内部始终 Decimal，输出才转换）。"""
    return None if x is None else float(x)


def d(x):
    return x.isoformat() if x else None


def mask_account(tail):
    return f"**** **** {tail}" if tail else None


def get_contract(ident) -> Contract:
    qs = Contract.objects.select_related("tenant", "agent", "entity", "account", "tax_rate")
    c = qs.filter(contract_no=ident).first()
    if not c and str(ident).isdigit():
        c = qs.filter(pk=int(ident)).first()
    if not c:
        raise ApiError("NOT_FOUND", "合同不存在", 404)
    return c


def next_contract_no():
    """合同编号：优先回收已删除草稿的临时编号；否则顺延生成新临时编号。"""
    year = timezone.now().year
    prefix = f"{year}-"

    # 1. 回收池：已删除草稿的临时编号
    recycled = Contract.objects.filter(
        lc="draft",
        is_deleted=True,
        contract_no__startswith=prefix,
        contract_no__endswith="-temp",
    ).values_list("contract_no", flat=True)

    recycled_list = sorted(recycled)
    if recycled_list:
        return recycled_list[0]

    # 2. 占用集：所有未删除合同（含正式与未删除草稿临时）
    occupied = set(
        Contract.objects.filter(contract_no__startswith=prefix)
        .exclude(is_deleted=True, contract_no__endswith="-temp")
        .values_list("contract_no", flat=True)
    )

    # 3. 生成新编号
    cnt = 1
    while f"{prefix}{cnt:03d}" in occupied:
        cnt += 1
    return f"{prefix}{cnt:03d}-temp"


def next_no(model, field, prefix):
    year = timezone.now().year
    cnt = model.objects.filter(**{f"{field}__startswith": f"{prefix}{year}-"}).count() + 1
    return f"{prefix}{year}-{cnt:03d}"


def next_payable_no(agent=None, contract=None):
    """应付编号：PY-YYYYMM-XXXX，独立于单号；佣金与押金退款共用同一序列，带冲突回退。"""
    from .models import Commission, DepositRefund  # 局部导入避免循环依赖
    ym = timezone.now().strftime("%Y%m")
    prefix = f"PY-{ym}-"
    used = set(Commission.objects.filter(payable_no__startswith=prefix).values_list("payable_no", flat=True))
    used |= set(DepositRefund.objects.filter(payable_no__startswith=prefix).values_list("payable_no", flat=True))
    cnt = 1
    candidate = f"{prefix}{cnt:04d}"
    while candidate in used:
        cnt += 1
        candidate = f"{prefix}{cnt:04d}"
    return candidate


def next_refund_no():
    """押金退款单号：TK-YYYY-NNN。"""
    from .models import DepositRefund
    year = timezone.now().year
    prefix = f"TK-{year}-"
    used = set(DepositRefund.objects.filter(refund_no__startswith=prefix).values_list("refund_no", flat=True))
    cnt = 1
    candidate = f"{prefix}{cnt:03d}"
    while candidate in used:
        cnt += 1
        candidate = f"{prefix}{cnt:03d}"
    return candidate


def _commission_total(c: Contract) -> D:
    """佣金合计 = 中介费 + 招商服务费；红冲单为负数直接相加即抵减。"""
    return Commission.objects.filter(contract=c).aggregate(s=Sum("amount"))["s"] or D(0)


def _price_days(c: Contract) -> int:
    """四级单价统一天数口径：自「生效日」起至到期日（含首尾）；旧数据无生效日时退回起租日。"""
    return up.total_days(c.effective_date or c.rent_start, c.end_date)


def _price_area(c: Contract):
    """四级单价统一分母面积：合同面积（contract_area）优先；历史合同无合同面积时回退计租面积（area）。"""
    ca = getattr(c, "contract_area", None)
    return ca if ca is not None and ca > 0 else c.area


def _area_factor(c: Contract):
    """计租面积口径单价 → 合同面积口径单价 的换算系数 = 计租面积 / 合同面积。

    ①合同单价 price_day、②让利单价 ner 均由 rent_engine 按「计租面积」算出（元/计租㎡·天），
    乘该系数后转为元/合同㎡·天。无有效合同面积时系数=1（分母仍按计租面积，兼容历史数据）。
    """
    a = _price_area(c)
    if a and c.area and a > 0:
        return D(str(c.area)) / D(str(a))
    return D(1)


def _concession_price(c: Contract):
    """②让利单价（合同面积口径）：优先取已入库字段，缺失时由 ner 换算。"""
    if c.unit_price_concession is not None:
        return D(str(c.unit_price_concession))
    return q4(D(str(c.ner or 0)) * _area_factor(c))


def recalc_unit_prices(c: Contract, price_day=None, ner=None, save=True):
    """合同创建/编辑：写①合同单价、②让利单价、③成本单价（佣金为 0 时③=②）。

    price_day / ner 传入本次计算值（rent_engine 按计租面积算出）；不传则取合同现有字段。
    四级单价分母口径统一为「合同面积」：①②乘面积换算系数，③④直接以合同面积为分母。
    ④由退租完结时写，此处不碰。天数自生效日起算，与 quote 同步。
    """
    factor = _area_factor(c)
    pd = price_day if price_day is not None else (c.price_day or 0)
    nr = ner if ner is not None else (c.ner or 0)
    c.unit_price_contract = q4(D(str(pd)) * factor)
    c.unit_price_concession = q4(D(str(nr)) * factor)
    c.unit_price_cost = up.cost_unit_price(c.unit_price_concession, _price_area(c), _price_days(c), _commission_total(c))
    if save:
        c.save(update_fields=["unit_price_contract", "unit_price_concession", "unit_price_cost"])
    return c


def recalc_cost_price(c: Contract):
    """佣金计提/红冲后：仅重算③成本单价（让利单价与佣金均按合同面积摊，天数自生效日起算）。"""
    c.unit_price_cost = up.cost_unit_price(_concession_price(c), _price_area(c), _price_days(c), _commission_total(c))
    c.save(update_fields=["unit_price_cost"])
    return c


def settle_actual_unit_price(c: Contract, e: Exit, rent_received=None, save=True):
    """退租完结：算④实际单价。

    分子 = 房租实收 − 佣金 + 违约金 − 退租扣款；分母 = 合同面积 × 实际占用天数（生效日→实际退租日）。
    rent_received 不传则从房租类未作废应收的已收合计取；扣款/违约金取自结算留痕。
    """
    st = e.settlement or {}
    if rent_received is None:
        rent_received = sum((r.received for r in c.receivables.filter(cat="房租", void=False)), D(0))
    penalty = D(str(st.get("penalty", 0) or 0)) + D(str(st.get("concession_clawback", 0) or 0))
    deduct = D(str(st.get("deposit_deduct", 0) or 0))
    actual_exit = e.actual_exit_date or c.vacate_date or date.today()
    days = up.occupied_days(c.effective_date or c.rent_start, actual_exit)
    c.unit_price_actual = up.actual_unit_price(
        rent_received=rent_received, commission_total=_commission_total(c),
        penalty=penalty, deduct=deduct, area=_price_area(c), days=days)
    if save:
        c.save(update_fields=["unit_price_actual"])
    return c


def contract_item(c: Contract):
    units = list(c.units.select_related("unit").all())
    return {
        "contract_id": c.id, "contract_no": c.contract_no, "tenant": c.tenant.name, "tenant_base": c.tenant.tenant_base or c.tenant.name,
        "unit_summary": "、".join(u.unit.unit_id for u in units[:3]), "area": n(c.area),
        "contract_area": n(c.contract_area),
        "monthly_rent": n(c.monthly_rent), "rent_start": d(c.rent_start), "end_date": d(c.end_date),
        "lc": c.lc, "concession_rate": n(c.concession_rate), "ner": n(c.ner),
        "unit_price_contract": n(c.unit_price_contract), "unit_price_concession": n(c.unit_price_concession),
        "unit_price_cost": n(c.unit_price_cost), "unit_price_actual": n(c.unit_price_actual),
        "agent_id": c.agent.agent_id if c.agent_id else None,
        "agent_name": c.agent.agent if c.agent_id else "",
        "source_agent_id": c.tenant.source_agent.agent_id if c.tenant.source_agent_id else None,
        "source_agent_name": c.tenant.source_agent.agent if c.tenant.source_agent_id else "",
        # 可计提：客户获客渠道绑定中介与合同成交渠道一致，且合同非草稿
        "commission_eligible": bool(c.agent_id and c.tenant.source_agent_id
                                    and c.agent_id == c.tenant.source_agent_id and c.lc != "draft"),
        "outstanding": n(sum((r.amount - r.received for r in c.receivables.filter(void=False)), 0)),
    }


def contract_detail(c: Contract):
    base = contract_item(c)
    base.update({
        "tenant_id": c.tenant.tenant_id, "source_channel": c.tenant.source_channel,
        "agent_id": c.agent.agent_id if c.agent else None,
        "agent_name": c.agent.agent if c.agent else "",
        "sign_date": d(c.sign_date), "effective_date": d(c.effective_date), "delivery_date": d(c.delivery_date),
        "acceptance_date": d(c.acceptance_date), "fit_out_from": d(c.fit_out_from), "fit_out_to": d(c.fit_out_to),
        "free_start": d(c.free_start), "free_end": d(c.free_end), "start_date": d(c.free_start or c.rent_start),
        "vacate_date": d(c.vacate_date), "prev_lc": c.prev_lc or None,
        "prop_start_date": d(c.prop_start_date), "prop_end_date": d(c.prop_end_date),
        "price_day": n(c.price_day), "quarterly_rent": n(c.quarterly_rent),
        "prop_unit_price": n(c.prop_unit_price), "prop_area": n(c.prop_area),
        "prop_price_month": n(c.prop_price_month),
        "escalation": n(c.escalation_rate), "escalation_base": c.escalation_base,
        "deposit_months": n(c.deposit_months), "deposit_amount": n(c.deposit_amount), "pay_terms": c.pay_terms,
        "rent_free_mode": c.rent_free_mode, "rent_free_clawback": c.rent_free_clawback,
        "rent_free_days": c.rent_free_days, "prop_free_days": c.prop_free_days, "prop_free_mode": c.prop_free_mode,
        "amount_basis": "不含税", "tax_point": n(c.tax_point), "account_no": mask_account(c.account_tail),
        "entity_id": c.entity_id, "entity_name": c.entity_name or (c.entity.legal_entity if c.entity_id else ""),
        "entity_credit_code": c.entity.credit_code if c.entity_id else "",
        "entity_default_tax_point": n(c.entity.tax_point * 100) if c.entity_id else None,
        "account_id": c.account_id,
        "account_tail": c.account_tail,
        "account_bank": c.account.bank if c.account_id else "",
        "tax_rate_id": c.tax_rate_id,
        "tax_rate_label": c.tax_rate.label if c.tax_rate_id else "",
        "need_invoice": c.need_invoice,
        "sign_mode": c.sign_mode, "sign_status": c.sign_status, "contract_type": c.contract_type,
        "template_version": c.template_version, "notice_address": c.notice_address,
        "renew_notice_days": c.renew_notice_days, "risk_level": c.risk_level,
        "rent_concessions": c.rent_concessions, "remark": c.remark,
        "receivable": n(sum((r.amount for r in c.receivables.filter(void=False)), 0)),
        "received": n(sum((r.received for r in c.receivables.filter(void=False)), 0)),
    })
    return base


def receivable_item(r):
    overdue = max((timezone.localdate() - r.due_date).days - r.grace_days, 0) if r.amount - r.received > 0 else 0
    from domain.reminder_engine import dunning_level

    if r.received >= r.amount:
        st = "paid"
    elif overdue > 0:
        st = "overdue"
    elif r.received > 0:
        st = "partial"
    else:
        st = "pending"
    return {"bill_no": r.bill_no, "contract_id": r.contract.contract_no, "tenant": r.contract.tenant.name,
            "period_from": d(r.period_from), "period_to": d(r.period_to), "due_date": d(r.due_date),
            "grace_days": r.grace_days, "cat": r.cat, "amount": n(r.amount), "received": n(r.received),
            "outstanding": n(r.amount - r.received), "paid_date": d(r.paid_date), "tax_point": n(r.tax_point),
            "amount_basis": "不含税",
            "account_id": mask_account(r.account_tail), "bill_status": st, "dunning_level": dunning_level(overdue),
            "entity_name": r.entity_name, "entity_credit_code": r.entity_credit_code,
            "invoice_no": r.invoice_no, "overdue_days": overdue}


def paginate(request, qs_or_list, mapper):
    q = request.query_params
    page, size = max(int(q.get("page", 1)), 1), min(max(int(q.get("page_size", 20)), 1), 200)
    items = list(qs_or_list)
    total = len(items)
    return {"items": [mapper(x) for x in items[(page - 1) * size: page * size]], "total": total,
            "page": page, "page_size": size}


def idempotent(fn):
    """写接口支持 Idempotency-Key：同 key + 同用户 + 同路径，重复提交返回首次结果。"""

    @functools.wraps(fn)
    def wrapper(self, request, *a, **kw):
        key = request.META.get("HTTP_IDEMPOTENCY_KEY")
        if not key:
            return fn(self, request, *a, **kw)
        with transaction.atomic():
            rec = IdempotencyRecord.objects.select_for_update().filter(
                key=key, user_id=request.user.id, path=request.path).first()
            if rec:
                return Response(rec.response, status=rec.status_code)
            resp = fn(self, request, *a, **kw)
            if 200 <= resp.status_code < 300:
                IdempotencyRecord.objects.create(key=key, user_id=request.user.id, path=request.path,
                                                 status_code=resp.status_code, response=resp.data)
            return resp

    return wrapper
