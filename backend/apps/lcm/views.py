import logging
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import quote

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.db.models import Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import docstore
from apps.core.audit import audit
from apps.core.errors import ApiError, Conflict, Illegal, Invalid
from domain import commission_engine as ce
from domain import reminder_engine as rem
from domain import settlement_engine as se
from domain import state_machine as sm
from domain.money import D, q2, q4
from domain.plan_engine import (apply_free_mode, daily_rates, free_window, generate_plan, parse_pay_terms,
                                 periods_between, periods_with_zero_free, plan_total, span_days_to_months,
                                 spread_free_concession)
from domain.rent_engine import Concession, calc_quote

from . import changes as chg
from .billing import create_tax_bill, rent_bill_no, unique_bill_no
from .models import (Agent, BankAccount, Building, Change, Commission, CommissionPayment, Contract, ContractUnit, DepositRefund,
                     DepositRefundPayment, Document, Entity, Exit, FreeModeDict, PayTermsDict, Receipt, Receivable, Reminder,
                     ReminderRule, TaxRate, Tenant, TenantContact, Unit)
from .services import (contract_detail, contract_item, d, get_contract, idempotent, mask_account, n, next_no,
                       next_payable_no, next_refund_no, paginate, receivable_item, recalc_cost_price, recalc_unit_prices,
                       settle_actual_unit_price)

log = logging.getLogger(__name__)


def _date(v, field):
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        raise Invalid(f"{field} 日期格式须为 YYYY-MM-DD")


def _concessions(items):
    out = []
    for c in items or []:
        out.append(Concession(kind=c.get("kind", ""), months=int(c.get("months", 0) or 0),
                              per_sqm=D(str(c.get("per_sqm", 0) or 0)), pct=D(str(c.get("pct", 0) or 0))))
    return out


def _free_mode_code(value, default=""):
    """免租方式编码：仅接受启用中的字典编码（算法由字典绑定），否则忽略。"""
    code = str(value or "").strip()
    if not code:
        return default
    if FreeModeDict.objects.filter(code=code, is_active=True).exists():
        return code
    return default


def _free_algorithm(code):
    """由字典编码取内置算法；未配置 / 已停用时回退前段不付。"""
    row = FreeModeDict.objects.filter(code=code, is_active=True).first()
    return row.algorithm if row else "front_zero"


# ───────────────────────── 合同 ─────────────────────────
class ContractsView(APIView):
    perm_map = {"GET": "contract.view", "POST": "contract.create"}

    def get(self, request):
        q = request.query_params
        qs = Contract.objects.select_related("tenant", "tenant__source_agent", "agent").order_by("-id")
        qs = qs.filter(is_deleted=False)
        if q.get("status"):
            qs = qs.filter(lc=q["status"])
        if q.get("keyword"):
            qs = qs.filter(Q(contract_no__icontains=q["keyword"]) | Q(tenant__name__icontains=q["keyword"]))
        if q.get("expiring_within_days"):
            lim = timezone.localdate() + timedelta(days=int(q["expiring_within_days"]))
            qs = qs.filter(end_date__lte=lim, lc__in=["leasing", "amended"])
        resp = paginate(request, qs, contract_item)
        by_lc = {}
        for c in qs:
            by_lc[c.lc] = by_lc.get(c.lc, 0) + 1
        resp["summary"] = {"total": qs.count(), "area": n(sum((c.area for c in qs), D(0))), "by_lc": by_lc}
        return Response(resp)

    @idempotent
    @transaction.atomic
    def post(self, request):
        b = request.data
        is_draft = b.get("is_draft", False)
        tenant = Tenant.objects.filter(tenant_id=b.get("tenant_id")).first()
        if not tenant:
            raise Invalid("客户不存在")
        if tenant.blacklist_flag:
            raise Conflict("黑名单客户不得新建合同")
        if tenant.kyc_status in ("未查", "拒绝") and not is_draft:
            raise Conflict("客户准入未通过，不得新建合同")
        units_in = b.get("units") or []
        if not units_in and not is_draft:
            raise Invalid("至少选择一个房号")
        # Draft mode: skip strict date validation
        rent_start, end = _date(b.get("rent_start"), "rent_start"), _date(b.get("end_date"), "end_date")
        sign = _date(b.get("sign_date"), "sign_date")
        if not (rent_start and end and sign) and not is_draft:
            raise Invalid("rent_start / end_date / sign_date 必填")
        free_end = _date(b.get("free_end"), "free_end")
        free_start = _date(b.get("free_start"), "free_start")
        eff, deliv = _date(b.get("effective_date"), "effective_date"), _date(b.get("delivery_date"), "delivery_date")
        # 物业期间：起算日必填（前端默认带出生效日）；到期日缺省 = 租期到期日
        prop_start = _date(b.get("prop_start_date"), "prop_start_date")
        prop_end = _date(b.get("prop_end_date"), "prop_end_date") or end
        if not is_draft and not prop_start:
            raise Invalid("物业起算日必填（默认取生效日）", [{"field": "prop_start_date", "reason": "请填写物业起算日"}])
        # 日期链校验：签约≤生效≤交付；起租日=免租结束次日；到期日>起租日
        if not is_draft:
            errs = []
            if eff and sign > eff:
                errs.append({"field": "effective_date", "reason": "签约日须不晚于生效日"})
            if eff and deliv and eff > deliv:
                errs.append({"field": "delivery_date", "reason": "生效日须不晚于交付日"})
            if free_end and rent_start != free_end + timedelta(days=1):
                errs.append({"field": "rent_start", "reason": "起租日须 = 免租结束次日"})
            if end <= rent_start:
                errs.append({"field": "end_date", "reason": "到期日须晚于起租日"})
            if prop_start and prop_end and prop_start > prop_end:
                errs.append({"field": "prop_start_date", "reason": "物业起算日须不晚于物业到期日"})
            if errs:
                raise Invalid("日期链校验未通过", errs)
        # 房号：无在租冲突
        unit_rows, area = [], D(0)
        for u in units_in:
            unit = Unit.objects.select_for_update().filter(unit_id=u["unit_id"], is_deleted=False).first()
            if not unit:
                raise Invalid(f"房号不存在：{u['unit_id']}")
            if unit.unit_status in ("退租中", "在租"):
                raise Conflict(f"房号 {unit.unit_id} 当前为「{unit.unit_status}」，不可签约", "CONFLICT")
            a = D(str(u["rent_area"]))
            area += a
            unit_rows.append((unit, a))
        # 合同面积由用户手动录入（与房源拉入的计租面积相互独立）
        contract_area_in = b.get("contract_area")
        if contract_area_in in (None, ""):
            contract_area_d = None
        else:
            contract_area_d = D(str(contract_area_in))
            if contract_area_d < 0:
                raise Invalid("合同面积不得为负数")
        # 成交渠道：优先取客户「获客渠道」绑定的中介；显式传入须与绑定一致
        agent = None
        bound = tenant.source_agent
        if bound:
            if b.get("agent_id") and b["agent_id"] != bound.agent_id:
                raise Invalid("成交渠道须与客户获客渠道绑定的中介一致")
            if not bound.is_active:
                raise Invalid("客户获客中介已停用合作，不可用于新合同")
            agent = bound
        elif b.get("agent_id"):
            agent = Agent.objects.filter(agent_id=b["agent_id"], is_deleted=False).first()
            if not agent:
                raise Invalid("中介不存在或已删除")
            if not agent.is_active:
                raise Invalid("中介已停用合作，不可用于新合同")
        # 新建合同第 1 步：合作主体 / 收款账号 / 适用税率 / 是否开票
        entity = account = tax_rate = None
        if b.get("entity_id") not in (None, ""):
            entity = Entity.objects.filter(pk=b["entity_id"], is_valid=True).first()
            if not entity:
                raise Invalid("合作主体不存在或已停用")
        if b.get("account_id") not in (None, ""):
            account = BankAccount.objects.select_related("entity").filter(pk=b["account_id"], is_valid=True).first()
            if not account:
                raise Invalid("收款账号不存在或已停用")
            if not account.entity.is_valid:
                raise Invalid("收款账号所属合作主体已停用")
            if entity and account.entity_id != entity.id:
                raise Invalid("收款账号不属于当前合作主体")
            entity = entity or account.entity
        if entity and not account:
            account = BankAccount.objects.filter(entity=entity, is_valid=True, is_default=True).first()
        need_invoice = bool(b.get("need_invoice", True))  # 默认开票
        if not need_invoice:
            # 不开票：适用税率固定 0%，忽略所选税率字典，不生成税金账单
            tax_rate = None
            tax_point = D(0)
        elif b.get("tax_rate_id") not in (None, ""):
            tax_rate = TaxRate.objects.filter(pk=b["tax_rate_id"], is_valid=True).first()
            if not tax_rate:
                raise Invalid("适用税率不存在或已停用")
            tax_point = tax_rate.rate
        else:
            tax_rate = None
            tax_point = D(str(entity.tax_point or 0)) if entity else D(0)
        price = D(str(b.get("price_day") or 0))
        if not price and b.get("monthly_rent"):
            price = D(str(b["monthly_rent"])) * 12 / 365 / area
        esc = D(str(b.get("escalation_rate") or 0))
        escalation_base = str(b.get("escalation_base") or "上一年度租金")
        concessions = b.get("rent_concessions") or []
        # 物业计价：物业费（元/㎡/月）× 计算面积（㎡）；计算面积缺省取合同面积，兼容旧数据再退回计租面积
        prop_unit = b.get("prop_unit_price")
        prop_area_in = b.get("prop_area")
        if prop_area_in in (None, "") and prop_unit not in (None, ""):
            prop_area_in = contract_area_d if contract_area_d is not None else area
        prop_unit_d = D(str(prop_unit)) if prop_unit not in (None, "") else None
        prop_area_d = D(str(prop_area_in)) if prop_area_in not in (None, "") else None
        prop_month = q2(prop_unit_d * prop_area_d) if prop_unit_d is not None and prop_area_d is not None else None
        free_prop = any(isinstance(x, dict) and x.get("kind") == "物业减免" for x in concessions)
        if is_draft:
            quote = SimpleNamespace(monthly_rent=D(str(b.get("monthly_rent", 0))), ner=D(0),
                                    concession_rate=D(0), warn=None, yearly=[])
        else:
            # ④级单价统一天数口径：②的分母 D 自「生效日」起算（草稿无生效日时退回起租日）
            quote = calc_quote(
                area, price, eff or rent_start, end, esc, escalation_base=escalation_base,
                concessions=_concessions(concessions), prop_unit_price=prop_unit_d, prop_area=prop_area_d,
                prop_start=prop_start, prop_end=prop_end,
                free_start=free_start, free_end=free_end, free_prop=free_prop,
            )
        # 付款方式来自【基础数据】：押金月数以后端配置为唯一依据，前端仅展示计算结果
        pay_terms = str(b.get("pay_terms") or "押三付三")
        pt = PayTermsDict.objects.filter(code=pay_terms, is_active=True).first()
        if pt:
            pay_terms = pt.code
        elif PayTermsDict.objects.exists() and not is_draft:
            # 已配置但查无此项 / 已停用：视为非法付款方式（字典为空时放行，兼容未初始化环境）
            raise Invalid("付款方式不存在或已失效")
        deposit_months = D(str(pt.deposit_months if pt else b.get("deposit_months", 3)))
        if not 0 <= deposit_months <= 6:
            raise Invalid("deposit_months 范围 0–6")
        # 应收计划免租口径：租金 X 由第 4 步免租期日期自动折算；物业 X = 生效日 − 物业起算日（>0 生效）
        rent_free_days = (free_end - free_start).days + 1 if (free_start and free_end and free_end >= free_start) else 0
        prop_free_days = (eff - prop_start).days if (eff and prop_start and eff > prop_start) else 0
        rent_mode = _free_mode_code(b.get("rent_free_mode"))
        prop_mode = _free_mode_code(b.get("prop_free_mode"))
        c = Contract.objects.create(
            contract_no=next_no(Contract, "contract_no", ""), tenant=tenant, agent=agent, area=area,
            contract_area=contract_area_d,
            sign_date=sign, effective_date=eff, delivery_date=deliv, free_start=free_start, free_end=free_end,
            fit_out_from=_date(b.get("fit_out_from"), "fit_out_from"), fit_out_to=_date(b.get("fit_out_to"), "fit_out_to"),
            acceptance_date=_date(b.get("acceptance_date"), "acceptance_date"),
            prop_start_date=prop_start, prop_end_date=prop_end,
            rent_start=rent_start, end_date=end, price_day=price, monthly_rent=quote.monthly_rent,
            quarterly_rent=D(str(b["quarterly_rent"])) if b.get("quarterly_rent") not in (None, "") else None,
            escalation_rate=esc, escalation_base=escalation_base,
            prop_unit_price=prop_unit_d, prop_area=prop_area_d, prop_price_month=prop_month,
            deposit_months=deposit_months, deposit_amount=q2(quote.monthly_rent * deposit_months),
            pay_terms=pay_terms, rent_concessions=concessions, ner=quote.ner,
            concession_rate=quote.concession_rate, created_by=request.user.name, lc="draft",
            rent_free_mode=rent_mode, rent_free_clawback=b.get("rent_free_clawback", ""),
            rent_free_days=rent_free_days, prop_free_days=prop_free_days, prop_free_mode=prop_mode,
            entity=entity, entity_name=entity.legal_entity if entity else "",
            tax_rate=tax_rate, tax_point=tax_point, need_invoice=need_invoice,
            account=account, account_tail=account.bank_account[-4:] if account else str(b.get("account_tail", ""))[:4])
        for unit, a in unit_rows:
            ContractUnit.objects.create(contract=c, unit=unit, rent_area=a, is_primary=not c.units.exists(),
                                        start_date=rent_start)
        # 四级单价：创建即写①合同单价、②让利单价、③成本单价（此时无佣金，③=②）
        recalc_unit_prices(c, price_day=price, ner=quote.ner, save=False)
        c.save(update_fields=["unit_price_contract", "unit_price_concession", "unit_price_cost"])
        audit(request, "新建", "contract", c.contract_no, before_after={"lc": [None, "draft"]})
        body = contract_detail(c)
        body["warn"] = quote.warn
        return Response(body, status=201)


class ContractDetailView(APIView):
    perm_map = {"GET": "contract.view", "PATCH": "contract.create", "DELETE": "contract.create"}

    def get(self, request, cid):
        return Response(contract_detail(get_contract(cid)))

    @transaction.atomic
    def patch(self, request, cid):
        c = get_contract(cid)
        if c.lc not in ("draft", "pending_sign"):
            raise Conflict("仅草稿 / 待签约状态可直接编辑；其余须走变更单")
        before = {}
        allowed = {"remark", "pay_terms", "tenant_id", "area", "contract_area", "rent_start", "end_date",
                   "prop_start_date", "prop_end_date", "prop_unit_price", "prop_area", "quarterly_rent",
                   "monthly_rent", "price_day", "escalation_rate", "escalation_base", "deposit_months",
                   "agent_id", "tax_point", "need_invoice", "account_tail", "sign_mode",
                   "notice_address", "renew_notice_days", "risk_level"}
        for f in allowed:
            if f not in request.data:
                continue
            v = request.data[f]
            if f == "tenant_id":
                t = Tenant.objects.filter(tenant_id=v).first()
                if not t:
                    raise Invalid("客户不存在")
                before[f] = [c.tenant_id, t.tenant_id]
                c.tenant = t
            elif f == "area":
                before[f] = [float(c.area), float(v)]
                c.area = v
            elif f == "contract_area":
                if v not in (None, "") and D(str(v)) < 0:
                    raise Invalid("合同面积不得为负数")
                before[f] = [float(c.contract_area) if c.contract_area is not None else None,
                             float(v) if v not in (None, "") else None]
                c.contract_area = D(str(v)) if v not in (None, "") else None
            elif f == "rent_start":
                before[f] = [str(c.rent_start), v]
                c.rent_start = v
            elif f == "end_date":
                before[f] = [str(c.end_date), v]
                c.end_date = v
            elif f in ("prop_start_date", "prop_end_date"):
                before[f] = [str(getattr(c, f)) if getattr(c, f) else None, v]
                setattr(c, f, _date(v, f))
            elif f == "monthly_rent":
                before[f] = [float(c.monthly_rent), float(v)]
                c.monthly_rent = v
            elif f == "price_day":
                before[f] = [float(c.price_day) if c.price_day is not None else None, float(v) if v is not None else None]
                c.price_day = v
            elif f == "escalation_rate":
                before[f] = [float(c.escalation_rate), float(v)]
                c.escalation_rate = v
            elif f in ("prop_unit_price", "prop_area", "quarterly_rent"):
                before[f] = [float(getattr(c, f)) if getattr(c, f) is not None else None,
                             float(v) if v not in (None, "") else None]
                setattr(c, f, D(str(v)) if v not in (None, "") else None)
            elif f == "agent_id":
                a = Agent.objects.filter(agent_id=v).first() if v else None
                before[f] = [c.agent_id, a.agent_id if a else None]
                c.agent = a
            elif f == "tax_point":
                before[f] = [float(c.tax_point), float(v) / 100 if v is not None else None]
                c.tax_point = D(str(v)) / 100 if v is not None else None
            elif f == "need_invoice":
                before[f] = [c.need_invoice, bool(v)]
                c.need_invoice = bool(v)
            elif f == "account_tail":
                before[f] = [c.account_tail, str(v)[:4]]
                c.account_tail = str(v)[:4]
            elif f == "sign_mode":
                before[f] = [c.sign_mode, str(v)]
                c.sign_mode = str(v)
            elif f == "notice_address":
                before[f] = [c.notice_address, str(v)]
                c.notice_address = str(v)
            elif f == "renew_notice_days":
                before[f] = [c.renew_notice_days, int(v)]
                c.renew_notice_days = int(v)
            elif f == "risk_level":
                before[f] = [c.risk_level, str(v)]
                c.risk_level = str(v)
            else:
                before[f] = [str(getattr(c, f, "")), str(v)]
                setattr(c, f, v)
        # 成交渠道须与客户「获客渠道」绑定一致；换客户时同步带入新中介
        bound = c.tenant.source_agent
        if "tenant_id" in request.data and bound:
            if "agent_id" in request.data and request.data["agent_id"] != bound.agent_id:
                raise Invalid("成交渠道须与客户获客渠道绑定的中介一致")
            if c.agent_id != bound.agent_id:
                before.setdefault("agent_id", [c.agent_id, bound.agent_id])
                c.agent = bound
        if bound and c.agent_id and c.agent_id != bound.agent_id:
            raise Invalid("成交渠道须与客户获客渠道绑定的中介一致")
        if c.agent_id and not Agent.objects.filter(agent_id=c.agent_id, is_deleted=False).exists():
            raise Invalid("中介不存在或已删除")
        # 不开票：适用税率固定 0%（在字段循环之后统一处理，避免顺序影响）
        if not c.need_invoice and c.tax_point:
            before["tax_point"] = [float(c.tax_point), 0.0]
            c.tax_point = D(0)
            c.tax_rate = None
        if any(f in request.data for f in ("prop_unit_price", "prop_area", "area")):
            pp, pa = c.prop_unit_price or D(0), (c.prop_area if c.prop_area is not None else (c.contract_area if c.contract_area is not None else c.area))
            new_month = q2(pp * pa) if pp > 0 and pa else None
            if new_month != c.prop_price_month:
                before["prop_price_month"] = [float(c.prop_price_month) if c.prop_price_month is not None else None,
                                              float(new_month) if new_month is not None else None]
                c.prop_price_month = new_month
        # 四级单价：价格 / 分母面积（合同面积优先）/ 天数口径变动时同步①②③（佣金变动走佣金接口重算）
        if any(f in request.data for f in ("price_day", "monthly_rent", "quarterly_rent", "area", "contract_area",
                                            "effective_date", "rent_start", "end_date")):
            recalc_unit_prices(c, save=False)
            for f in ("unit_price_contract", "unit_price_concession", "unit_price_cost"):
                before[f] = [None, float(getattr(c, f))]
        c.save()
        audit(request, "修改", "contract", c.contract_no, before_after=before)
        return Response(contract_detail(c))

    @transaction.atomic
    def delete(self, request, cid):
        c = get_contract(cid)
        if c.lc != "draft":
            raise Conflict("仅草稿合同可删除")
        if c.is_deleted:
            raise Conflict("该草稿已删除")
        c.is_deleted = True
        c.deleted_at = timezone.localdate()
        c.save(update_fields=["is_deleted", "deleted_at"])
        audit(request, "删除", "contract", c.contract_no, note="删除草稿，临时编号已回收")
        return Response(status=204)


class TransitionView(APIView):
    perm_map = {"POST": "contract.create"}

    @transaction.atomic
    def post(self, request, cid):
        c = Contract.objects.select_for_update().get(pk=get_contract(cid).pk)
        to, note = request.data.get("to"), request.data.get("note", "")
        if to in ("vacating", "terminated"):
            raise Illegal("退租请通过退租单八步流程发起/完结，不可直接流转")
        try:
            sm.check(c.lc, to, c.prev_lc)
        except sm.IllegalTransition as e:
            raise Illegal(str(e))
        if to in ("signed", "leasing") and not c.documents.filter(signed_flag=True).exists():
            raise Conflict(f"主合同签署版缺失，不得进入 {to}")

        before = c.lc
        c.lc = to
        if to == "leasing":
            for cu in c.units.select_related("unit"):
                cu.unit.unit_status = "在租"
                cu.unit.save(update_fields=["unit_status"])
        c.save()
        audit(request, "修改", "contract", c.contract_no, before_after={"lc": [before, to]}, note=note)
        return Response(contract_detail(c))


class PaymentPlanView(APIView):
    perm_map = {"GET": "contract.view", "POST": "plan.edit_unreconciled"}

    def get(self, request, cid):
        c = get_contract(cid)
        rows = c.receivables.filter(void=False).order_by("seq")
        return Response({"items": [receivable_item(r) for r in rows], "total": n(sum((r.amount for r in rows), D(0)))})

    @transaction.atomic
    def post(self, request, cid):
        c = get_contract(cid)
        if c.receivables.filter(received__gt=0, void=False).exists():
            raise Conflict("已有核销记录，不可整体重新生成；请逐期编辑未核销期次")
        c.receivables.filter(void=False).update(void=True)  # 旧计划作废不删
        # 免租期处理：旧的 free_mode=zero/spread 保留兼容；合同配置了【基础数据 · 免租处理方式】编码时，
        # 按字典绑定的算法（前段不付 / 后段不付 / 平摊）与合同快照的免租天数生效，租金与物业各自独立。
        legacy = request.data.get("free_mode")
        if legacy is not None and str(legacy) not in ("zero", "spread"):
            raise Invalid("free_mode 仅支持 zero / spread")
        start_date = _date(request.data.get("start_date"), "start_date") or c.effective_date or c.rent_start
        cycle_months = request.data.get("cycle_months")
        try:
            cycle_months = int(cycle_months) if cycle_months is not None else None
        except (TypeError, ValueError):
            cycle_months = None
        _, cycle_default = parse_pay_terms(c.pay_terms)
        cycle = cycle_months or cycle_default
        rates = daily_rates(c.price_day, start_date, c.end_date, c.escalation_rate,
                            c.escalation_cap, c.escalation_base)
        rent_code = str(request.data.get("rent_free_mode") or c.rent_free_mode or "")
        use_dict = legacy is None and rent_code in dict(FreeModeDict.ALGORITHMS) \
            and FreeModeDict.objects.filter(code=rent_code, is_active=True).exists()
        if use_dict:
            algorithm = _free_algorithm(rent_code)
            periods = apply_free_mode(c.area, rates, start_date, c.end_date, cycle, c.rent_free_days, algorithm)
        elif str(legacy or "zero") == "zero":
            periods = periods_with_zero_free(c.area, rates, start_date, c.end_date, cycle, c.free_start, c.free_end)
        else:
            periods = generate_plan(c.area, c.price_day, c.rent_start, c.end_date, c.pay_terms,
                                    c.escalation_rate, c.escalation_cap, c.escalation_base,
                                    start_date=start_date, cycle_months=cycle, clamp_start=False)
            quote = calc_quote(c.area, c.price_day, c.effective_date or c.rent_start, c.end_date,
                               c.escalation_rate, c.escalation_cap, c.escalation_base,
                               concessions=_concessions(c.rent_concessions),
                               free_start=c.free_start, free_end=c.free_end)
            free_amount = quote.free_rent_amount
            if not (c.free_start and c.free_end):
                free_amount = sum((D(str(i.get("amount", 0))) for i in quote.concession_items
                                   if i.get("kind") == "免租"), D(0))
            periods = spread_free_concession(periods, free_amount)
        rent_total = plan_total(periods)
        # 物业费期次：与租金独立，按物业起止日切期；免租方式取合同 prop_free_mode，X 取 prop_free_days
        prop_periods = []
        prop_total = D(0)
        if c.prop_price_month and D(str(c.prop_price_month)) > 0 and c.prop_start_date and c.prop_end_date \
                and c.prop_end_date >= c.prop_start_date:
            prop_daily = [(c.prop_start_date, c.prop_end_date, q4(D(str(c.prop_price_month)) / D(30)))]
            prop_code = str(request.data.get("prop_free_mode") or c.prop_free_mode or "")
            prop_algo = _free_algorithm(prop_code) if prop_code in dict(FreeModeDict.ALGORITHMS) else "front_zero"
            if prop_code in dict(FreeModeDict.ALGORITHMS) or c.prop_free_days > 0:
                prop_periods = apply_free_mode(1, prop_daily, c.prop_start_date, c.prop_end_date, cycle,
                                               c.prop_free_days, prop_algo)
            else:
                prop_periods = periods_between(1, prop_daily, c.prop_start_date, c.prop_end_date, cycle)
            prop_total = plan_total(prop_periods)
        # 每条房租按合同税率快照生成一条「税金」应收；主体金额仍为不含税价
        tax_total = D(0)
        # 押金按【基础数据 · 付款方式】计算的合同金额生成应收，进入应收台账；退租结算仍以账单为准
        deposit_amount = q2(D(str(c.deposit_amount or 0)))
        total = rent_total + tax_total + prop_total + (deposit_amount if deposit_amount > 0 else 0)
        if total <= 0:
            raise Invalid("收款计划合计须 > 0")
        for p in periods:
            rent = Receivable.objects.create(
                bill_no=rent_bill_no(c.id, p["period_from"], p["seq"]), contract=c, seq=p["seq"],
                period_from=p["period_from"], period_to=p["period_to"], due_date=p["due_date"],
                amount=p["amount"], tax_point=c.tax_point, account_tail=c.account_tail,
                entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
            tax = create_tax_bill(rent)
            if tax:
                tax_total += tax.amount
        for i, p in enumerate(prop_periods):
            Receivable.objects.create(
                bill_no=unique_bill_no(f"BL-P{c.id:04d}{i + 1:02d}"), contract=c, seq=len(periods) + i + 1,
                period_from=p["period_from"], period_to=p["period_to"], due_date=p["due_date"],
                cat="物业费", amount=p["amount"], tax_point=0, account_tail=c.account_tail,
                entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
        total = rent_total + tax_total + prop_total + (deposit_amount if deposit_amount > 0 else 0)
        if deposit_amount > 0:
            due = c.rent_start or c.sign_date
            ym = due.strftime("%Y%m")
            n_no = 1
            while Receivable.objects.filter(bill_no=f"BL-{ym}-D{c.id:03d}{n_no:02d}").exists():
                n_no += 1
            Receivable.objects.create(
                bill_no=f"BL-{ym}-D{c.id:03d}{n_no:02d}", contract=c, seq=len(periods) + len(prop_periods) + 1,
                period_from=due, period_to=due, due_date=due, cat="押金", amount=deposit_amount,
                tax_point=c.tax_point, account_tail=c.account_tail,
                entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
        c.plan_total = total
        c.save(update_fields=["plan_total"])
        audit(request, "新建", "contract", c.contract_no,
              note=f"生成收款计划 房租 {len(periods)} 期 / 物业 {len(prop_periods)} 期，合计 {total}"
                   f"（房租 {rent_total} · 物业 {prop_total} · 税金 {tax_total} · 押金 {deposit_amount}）")
        return Response({"items": [receivable_item(r) for r in c.receivables.filter(void=False).order_by("seq")],
                         "total": n(total)}, status=201)


class ContractUnitsView(APIView):
    perm_map = {"GET": "contract.view"}

    def get(self, request, cid):
        c = get_contract(cid)
        return Response({"items": [{"unit_id": u.unit.unit_id, "rent_area": n(u.rent_area), "is_primary": u.is_primary,
                                    "start_date": d(u.start_date), "end_date": d(u.end_date),
                                    "split_from": u.split_from, "unit_status": u.unit.unit_status}
                                   for u in c.units.select_related("unit")]})


class ContractReceiptsView(APIView):
    """合同的收款记录（核销流水，只读）。"""
    perm_map = {"GET": "contract.view"}

    def get(self, request, cid):
        c = get_contract(cid)
        rows = Receipt.objects.filter(receivable__contract=c).select_related("receivable").order_by("paid_date", "id")
        return Response({"items": [{"id": r.id, "is_reversal": r.reverses_id is not None, "reversed": hasattr(r, "reversal"),
                                    "bill_no": r.receivable.bill_no, "period_from": d(r.receivable.period_from),
                                    "period_to": d(r.receivable.period_to), "cat": r.receivable.cat, "amount": n(r.amount),
                                    "paid_date": d(r.paid_date), "voucher_no": r.voucher_no, "remark": r.remark,
                                    "reason": r.reason, "operator": r.operator} for r in rows],
                         "total": n(sum((r.amount for r in rows), D(0)))})


class QuoteCalcView(APIView):
    perm_map = {"POST": "contract.quote"}
    read_only_methods = ("POST",)  # 试算无副作用，只读权限即可

    def post(self, request):
        b = request.data
        for f in ("area", "list_price", "rent_start", "end_date"):
            if b.get(f) in (None, ""):
                raise Invalid(f"缺少必填字段 {f}")
        concessions = b.get("concessions") or []
        # 测算口径：租金应收从「生效日」起（缺省兼容旧调用取起租日），免租期在期内作为折让抵扣
        start = _date(b["effective_date"], "effective_date") if b.get("effective_date") else _date(b["rent_start"], "rent_start")
        r = calc_quote(
            b["area"], b["list_price"], start, _date(b["end_date"], "end_date"),
            D(str(b.get("escalation") or 0)), escalation_base=str(b.get("escalation_base") or "上一年度租金"),
            concessions=_concessions(concessions), prop_unit_price=b.get("prop_unit_price"),
            prop_area=b.get("prop_area"),
            prop_start=(_date(b["prop_start_date"], "prop_start_date") if b.get("prop_start_date")
                        else (_date(b["effective_date"], "effective_date") if b.get("effective_date") else None)),
            prop_end=_date(b["prop_end_date"], "prop_end_date") if b.get("prop_end_date") else None,
            free_start=_date(b["free_start"], "free_start") if b.get("free_start") else None,
            free_end=_date(b["free_end"], "free_end") if b.get("free_end") else None,
            free_prop=any(isinstance(x, dict) and x.get("kind") == "物业减免" for x in concessions),
        )
        # 应收计划免租口径：租金 X 从第 4 步免租日期折算，物业 X = 生效日 − 物业起算日；按日历月展示
        fs = _date(b["free_start"], "free_start") if b.get("free_start") else None
        fe = _date(b["free_end"], "free_end") if b.get("free_end") else None
        rent_days = (fe - fs).days + 1 if (fs and fe and fe >= fs) else 0
        prop_start_q = (_date(b["prop_start_date"], "prop_start_date") if b.get("prop_start_date") else
                        (_date(b["effective_date"], "effective_date") if b.get("effective_date") else None))
        prop_days = (start - prop_start_q).days if (prop_start_q and start > prop_start_q) else 0

        def span(days, base):
            if not base or days <= 0:
                return {"days": 0, "months": 0, "rest": 0}
            m, rest = span_days_to_months(base, days)
            return {"days": days, "months": m, "rest": rest}

        return Response({
            "rent_free_span": span(rent_days, fs or start),
            "prop_free_span": span(prop_days, prop_start_q),
            "list_price": n(r.list_price), "monthly_rent": n(r.monthly_rent),
            "total_receivable": n(r.total_receivable), "total_concession": n(r.total_concession),
            "ner": n(r.ner), "concession_rate": n(r.concession_rate), "warn": r.warn,
            "rent_receivable": n(r.rent_receivable), "rent_concession": n(r.rent_concession),
            "free_rent_amount": n(r.free_rent_amount), "free_rent_days": r.free_rent_days,
            "prop_monthly": n(r.prop_monthly), "prop_receivable": n(r.prop_receivable),
            "prop_concession": n(r.prop_concession), "prop_days": r.prop_days,
            "net_total": n(r.net_total),
            "concession_items": r.concession_items,
            "yearly": [{**y, "daily": n(y["daily"]), "gross": n(y["gross"])} for y in r.yearly],
        })


# ───────────────────────── 收款 ─────────────────────────
class ReceivablesView(APIView):
    perm_map = {"GET": "receivable.manage"}

    def get(self, request):
        q = request.query_params
        qs = Receivable.objects.select_related("contract__tenant").filter(void=False).order_by("due_date")
        if q.get("year"):
            qs = qs.filter(due_date__year=int(q["year"]))
        if q.get("cat"):
            qs = qs.filter(cat=q["cat"])
        if q.get("keyword"):
            qs = qs.filter(Q(contract__contract_no__icontains=q["keyword"]) | Q(contract__tenant__name__icontains=q["keyword"]))
        rows = list(qs)
        resp = paginate(request, rows, receivable_item)
        items = [receivable_item(r) for r in rows]
        resp["totals"] = {"receivable": n(sum((r.amount for r in rows), D(0))),
                          "received": n(sum((r.received for r in rows), D(0))),
                          "outstanding": n(sum((r.amount - r.received for r in rows), D(0)))}
        resp["aging"] = {lv: sum(1 for i in items if i["dunning_level"] == lv and i["outstanding"] > 0) for lv in ("M0", "M1", "M2", "M3")}
        return Response(resp)


class WriteOffView(APIView):
    perm_map = {"POST": "receivable.manage"}

    @idempotent
    @transaction.atomic
    def post(self, request, bill_no):
        r = Receivable.objects.select_for_update().filter(bill_no=bill_no, void=False).first()
        if not r:
            raise ApiError("NOT_FOUND", "账单不存在", 404)
        try:
            amt = q2(request.data.get("amount"))
        except Exception:
            raise Invalid("amount 须为数字")
        if amt <= 0:
            raise Invalid("核销金额须 > 0")
        if amt > r.amount - r.received:
            raise Invalid("核销金额超过未收余额", [{"field": "amount", "reason": "超额阻断"}])
        paid = _date(request.data.get("paid_date"), "paid_date") or timezone.localdate()
        before = n(r.received)
        r.received += amt
        r.paid_date = paid
        r.save(update_fields=["received", "paid_date"])
        Receipt.objects.create(receivable=r, amount=amt, paid_date=paid, remark=request.data.get("remark", ""),
                               voucher_no=request.data.get("voucher_no", ""), operator=request.user.name)
        audit(request, "修改", "bill", r.bill_no, before_after={"received": [before, n(r.received)]},
              note=request.data.get("remark", ""))
        return Response(receivable_item(r))


class ReceiptReverseView(APIView):
    """红冲：对一笔收款记录追加一条等额负数记录，原记录不改不删；须填原因，一笔只能冲一次。"""
    perm_map = {"POST": "receivable.manage"}

    @idempotent
    @transaction.atomic
    def post(self, request, rid):
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("红冲须填写原因", [{"field": "reason", "reason": "必填"}])
        orig = Receipt.objects.select_for_update().filter(pk=rid).first()
        if not orig:
            raise ApiError("NOT_FOUND", "收款记录不存在", 404)
        if orig.reverses_id is not None:
            raise ApiError("CONFLICT", "红冲记录本身不能再冲", 409)
        if Receipt.objects.filter(reverses=orig).exists():
            raise ApiError("CONFLICT", "该笔收款已红冲", 409)
        r = Receivable.objects.select_for_update().get(pk=orig.receivable_id)
        if r.void:
            raise ApiError("CONFLICT", "账单已作废，不能红冲", 409)
        before = n(r.received)
        r.received -= orig.amount
        if r.received < 0:
            raise ApiError("CONFLICT", "红冲后已收为负，请先核对账单", 409)
        left = Receipt.objects.filter(receivable=r, amount__gt=0, reversal__isnull=True).exclude(pk=orig.pk).order_by("-paid_date").first()
        r.paid_date = left.paid_date if left else None
        r.save(update_fields=["received", "paid_date"])
        neg = Receipt.objects.create(receivable=r, amount=-orig.amount, paid_date=timezone.localdate(), method=orig.method,
                                     voucher_no=orig.voucher_no, reason=reason[:300], remark=f"红冲 #{orig.pk}",
                                     operator=request.user.name, reverses=orig)
        audit(request, "修改", "bill", r.bill_no, before_after={"received": [before, n(r.received)]},
              note=f"红冲收款 #{orig.pk}：{reason}")
        return Response({"id": neg.id, "reversed_amount": n(orig.amount), **receivable_item(r)}, status=201)


# ───────────────────────── 客户 / 房源 ─────────────────────────
def tenant_item(t, full=False):
    return {"tenant_id": t.tenant_id, "name": t.name, "tenant_base": t.tenant_base, "tenant_type": t.tenant_type,
            "contact": t.contact, "phone": (t.phone[:3] + "****" + t.phone[-4:]) if t.phone and not full and len(t.phone) >= 7 else t.phone,
            "credit_code": (t.credit_code[:5] + "*" * 9 + t.credit_code[-4:]) if t.credit_code and len(t.credit_code) >= 9 else t.credit_code,
            "id_type": t.id_type, "id_no": t.id_no_masked, "legal_rep": t.legal_rep, "industry": t.industry,
            "credit_level": t.credit_level, "kyc_status": t.kyc_status, "blacklist_flag": t.blacklist_flag,
            "source_channel": t.source_channel,
            "source_agent_id": t.source_agent.agent_id if t.source_agent_id else None,
            "source_agent_name": t.source_agent.agent if t.source_agent_id else "",
            "first_sign_date": d(t.first_sign_date)}


def _tenant_source_agent(channel, agent_id):
    """获客渠道为「中介」时的绑定中介；其它渠道禁止绑定，避免成交渠道无处关联。"""
    if agent_id in (None, ""):
        return None
    if channel and channel != "中介":
        raise Invalid("获客渠道非「中介」时不可绑定中介")
    a = Agent.objects.filter(agent_id=agent_id, is_deleted=False).first()
    if not a:
        raise Invalid("获客中介不存在或已删除")
    if not a.is_active:
        raise Invalid("获客中介已停用合作，不可绑定新客户")
    return a


class TenantsView(APIView):
    perm_map = {"GET": "contract.view", "POST": "contract.create"}

    def get(self, request):
        qs = Tenant.objects.select_related("source_agent").all().order_by("id")
        q = request.query_params
        if q.get("keyword"):
            qs = qs.filter(name__icontains=q["keyword"])
        if q.get("credit_level"):
            qs = qs.filter(credit_level=q["credit_level"])
        def item(t):
            out = sum((r.amount - r.received for r in Receivable.objects.filter(contract__tenant=t, void=False)), D(0))
            return {**tenant_item(t), "contract_count": Contract.objects.filter(tenant=t).count(), "outstanding": n(out)}

        return Response(paginate(request, qs, item))

    @transaction.atomic
    def post(self, request):
        b = request.data
        if not b.get("name") or not b.get("tenant_type"):
            raise Invalid("name 与 tenant_type 必填")
        if b["tenant_type"] == "公司" and not b.get("credit_code"):
            raise Invalid("公司客户须填写统一社会信用代码")
        idno = b.get("id_no", "")
        if b["tenant_type"] == "个人" and not idno:
            raise Invalid("个人客户须填写证件号码")
        src = _tenant_source_agent(b.get("source_channel", ""), b.get("source_agent_id"))
        t = Tenant.objects.create(
            tenant_id=f"T-{Tenant.objects.count() + 1:05d}", name=b["name"], tenant_base=b["name"],
            tenant_type=b["tenant_type"], contact=b.get("contact", ""), phone=b.get("phone", ""),
            email=b.get("email", ""), credit_code=b.get("credit_code", ""), id_type=b.get("id_type", ""),
            id_no_masked=("*" * max(len(idno) - 4, 0) + idno[-4:]) if idno else "",  # 证件号只存脱敏值
            legal_rep=b.get("legal_rep", ""), industry=b.get("industry", ""), credit_level=b.get("credit_level", "B"),
            kyc_status=b.get("kyc_status", "未查"), blacklist_flag=bool(b.get("blacklist_flag", False)),
            source_channel="中介" if src else b.get("source_channel", ""), source_agent=src)
        audit(request, "新建", "tenant", t.tenant_id)
        return Response(tenant_item(t), status=201)


class TenantDetailView(APIView):
    perm_map = {"GET": "contract.view", "PATCH": "contract.create"}

    def get(self, request, tid):
        t = Tenant.objects.select_related("source_agent").filter(tenant_id=tid).first()
        if not t:
            raise ApiError("NOT_FOUND", "客户不存在", 404)
        body = tenant_item(t)
        body["contracts_count"] = t.contract_set.count()
        body["contacts"] = [{"name": c.name, "role": c.role, "phone": c.phone[:3] + "****" + c.phone[-4:], "is_default": c.is_default}
                            for c in t.contacts.filter(is_valid=True)]
        return Response(body)

    EDITABLE = ("contact", "phone", "email", "industry", "legal_rep", "credit_level", "kyc_status", "blacklist_flag")

    @transaction.atomic
    def patch(self, request, tid):
        t = Tenant.objects.select_for_update().filter(tenant_id=tid).first()
        if not t:
            raise ApiError("NOT_FOUND", "客户不存在", 404)
        b = request.data
        if "credit_level" in b and b["credit_level"] not in ("A", "B", "C"):
            raise Invalid("信用等级须为 A / B / C")
        if "kyc_status" in b and b["kyc_status"] not in ("未查", "通过", "有条件通过", "拒绝"):
            raise Invalid("准入结论非法")
        changes = {}
        for f in self.EDITABLE:
            if f in b and getattr(t, f) != b[f]:
                changes[f] = [getattr(t, f), b[f]]
                setattr(t, f, b[f])
        if "source_channel" in b or "source_agent_id" in b:
            old_agent_pk = t.source_agent_id
            channel = b.get("source_channel", t.source_channel)
            agent_id = b.get("source_agent_id", t.source_agent.agent_id if old_agent_pk else None)
            # 获客渠道切成非「中介」时自动解绑原中介，避免残留无效关联
            if "source_channel" in b and channel != "中介" and "source_agent_id" not in b:
                agent_id = None
            src = _tenant_source_agent(channel, agent_id)
            if src:
                channel = "中介"
            if channel != t.source_channel:
                changes["source_channel"] = [t.source_channel, channel]
                t.source_channel = channel
            src_pk = src.pk if src else None
            if src_pk != old_agent_pk:
                changes["source_agent_id"] = [old_agent_pk, src_pk]
                t.source_agent = src
        t.save()
        audit(request, "修改", "tenant", t.tenant_id, before_after=changes)
        return Response(tenant_item(t))


class UnitStatusView(APIView):
    """房源状态手工调整：仅 空置 / 锁定 / 整备中 之间切换；在租与退租中由合同流程驱动，不可手改。"""
    perm_map = {"PATCH": "unit.edit"}

    @transaction.atomic
    def patch(self, request, unit_id):
        u = Unit.objects.select_for_update().filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        to = request.data.get("unit_status")
        if to not in ("空置", "锁定", "整备中"):
            raise Invalid("unit_status 须为 空置 / 锁定 / 整备中")
        if u.unit_status in ("在租", "退租中"):
            raise Conflict(f"房源当前为「{u.unit_status}」，状态由合同 / 退租流程驱动，不可手改")
        before = u.unit_status
        u.unit_status = to
        u.save(update_fields=["unit_status"])
        audit(request, "修改", "unit", u.unit_id, before_after={"unit_status": [before, to]}, note=request.data.get("reason", ""))
        return Response({"unit_id": u.unit_id, "unit_status": u.unit_status})


class UnitsView(APIView):
    perm_map = {"GET": "unit.view", "POST": "unit.create", "DELETE": "unit.delete"}

    def get(self, request):
        qs = Unit.objects.filter(is_deleted=False).order_by("floor_num", "room")
        if request.query_params.get("unit_status"):
            qs = qs.filter(unit_status=request.query_params["unit_status"])
        # 当前合同（用于矩阵显示承租人）：取每个房号最近一条未终止合同
        cur = {}
        for cu in (ContractUnit.objects.filter(unit__is_deleted=False, contract__lc__in=["signed", "leasing", "amended", "expired", "vacating"])
                   .select_related("contract__tenant", "unit").order_by("id")):
            cur[cu.unit_id] = cu
        out = []
        for u in qs:
            cu = cur.get(u.id)
            c = cu.contract if cu else None
            out.append({"unit_id": u.unit_id, "block": u.block, "room": u.room, "floor_num": u.floor_num,
                        "rent_area": n(u.rent_area), "unit_status": u.unit_status, "split_of": u.split_of,
                        "tenant": c.tenant.name if c else None, "contract_no": c.contract_no if c else None,
                        "contract_lc": c.lc if c else None, "monthly_rent": n(c.monthly_rent) if c else None,
                        "rent_start": d(c.rent_start) if c else None, "end_date": d(c.end_date) if c else None})
        return Response(out)

    @transaction.atomic
    def post(self, request):
        b = request.data
        for f in ("unit_id", "building_id", "block", "room", "floor_num", "rent_area"):
            if not b.get(f):
                raise Invalid(f"缺少必填字段 {f}")
        if Unit.objects.filter(unit_id=b["unit_id"], is_deleted=False).exists():
            raise Conflict(f"房号 {b['unit_id']} 已存在")
        building = Building.objects.filter(building_id=b["building_id"]).first()
        if not building:
            raise Invalid(f"楼栋 {b['building_id']} 不存在")
        u = Unit.objects.create(
            unit_id=b["unit_id"],
            building=building,
            block=b["block"],
            room=b["room"],
            floor_num=int(b["floor_num"]),
            rent_area=D(str(b["rent_area"])),
            unit_status=b.get("unit_status", "空置"),
            list_price=D(str(b["list_price"])) if b.get("list_price") else None,
            actual_area=D(str(b["actual_area"])) if b.get("actual_area") else None,
        )
        audit(request, "新建", "unit", u.unit_id, before_after={"unit_id": [None, u.unit_id], "rent_area": [None, n(u.rent_area)]})
        return Response({"unit_id": u.unit_id, "block": u.block, "room": u.room, "floor_num": u.floor_num,
                        "rent_area": n(u.rent_area), "unit_status": u.unit_status}, status=201)

    @transaction.atomic
    def delete(self, request):
        unit_id = request.query_params.get("unit_id")
        if not unit_id:
            raise Invalid("缺少 unit_id")
        u = Unit.objects.filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        if u.unit_status in ("在租", "退租中"):
            raise Conflict(f"房源当前为「{u.unit_status}」，不可删除")
        if ContractUnit.objects.filter(unit=u, contract__lc__in=["signed", "leasing", "amended", "expired", "vacating"]).exists():
            raise Conflict("该房源存在未终止合同关联，不可删除")
        u.is_deleted = True
        u.save(update_fields=["is_deleted"])
        audit(request, "删除", "unit", u.unit_id)
        return Response({"unit_id": u.unit_id, "deleted": True})(out)


class UnitSplitView(APIView):
    perm_map = {"POST": "unit.split"}

    @transaction.atomic
    def post(self, request, unit_id):
        u = Unit.objects.select_for_update().filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        if u.unit_status != "空置":
            raise Conflict("在租 / 退租中的房间禁止拆分")
        parts = request.data.get("parts") or []
        if len(parts) < 2:
            raise Invalid("至少拆为 2 间")
        if sum(D(str(p["rent_area"])) for p in parts) != u.rent_area:
            raise Invalid("子房间面积合计须等于父房间面积")
        u.is_deleted = True  # 墓碑，不物理删除
        u.save(update_fields=["is_deleted"])
        kids = []
        for p in parts:
            k = Unit.objects.create(unit_id=f"{unit_id.rsplit('|', 1)[0]}|{p['room']}",
                                    building=u.building, block=u.block, room=p["room"], floor_num=u.floor_num,
                                    rent_area=D(str(p["rent_area"])), split_of=unit_id)
            kids.append(k.unit_id)
        audit(request, "修改", "unit", unit_id, before_after={"split_into": kids})
        return Response({"parent": unit_id, "children": kids}, status=201)


class UnitDetailView(APIView):
    perm_map = {"GET": "unit.manage", "PUT": "unit.manage", "DELETE": "unit.delete"}

    def get(self, request, unit_id):
        u = Unit.objects.filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        return Response({"unit_id": u.unit_id, "block": u.block, "room": u.room,
                         "floor_num": u.floor_num, "rent_area": n(u.rent_area),
                         "unit_status": u.unit_status, "split_of": u.split_of})

    @transaction.atomic
    def put(self, request, unit_id):
        u = Unit.objects.select_for_update().filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        if u.unit_status not in ("空置", "锁定", "整备中"):
            raise Conflict("仅空置 / 锁定 / 整备中房源可编辑")
        b = request.data
        before = {"block": u.block, "room": u.room, "floor_num": u.floor_num,
                  "rent_area": str(u.rent_area), "unit_status": u.unit_status}
        u.block = b.get("block", u.block)
        u.room = b.get("room", u.room)
        u.floor_num = b.get("floor_num", u.floor_num)
        u.rent_area = D(str(b.get("rent_area", u.rent_area)))
        u.unit_status = b.get("unit_status", u.unit_status)
        u.save(update_fields=["block", "room", "floor_num", "rent_area", "unit_status"])
        after = {"block": u.block, "room": u.room, "floor_num": u.floor_num,
                 "rent_area": str(u.rent_area), "unit_status": u.unit_status}
        audit(request, "修改", "unit", unit_id, before_after={"before": before, "after": after})
        return Response({"unit_id": u.unit_id, "block": u.block, "room": u.room,
                         "floor_num": u.floor_num, "rent_area": n(u.rent_area),
                         "unit_status": u.unit_status})

    @transaction.atomic
    def delete(self, request, unit_id):
        u = Unit.objects.select_for_update().filter(unit_id=unit_id, is_deleted=False).first()
        if not u:
            raise ApiError("NOT_FOUND", "房源不存在", 404)
        if u.unit_status in ("在租", "退租中"):
            raise Conflict("在租 / 退租中房源不可删除")
        u.is_deleted = True
        u.save(update_fields=["is_deleted"])
        audit(request, "删除", "unit", unit_id, before_after={"unit_status": u.unit_status})
        return Response(status=204)


def _resolve_building(name="3号楼"):
    """按名称取楼栋，不存在则创建（编号 B-NN 自增）。Unit.building 是外键，不能直接赋字符串。"""
    bld = Building.objects.filter(building_name=name).first()
    if bld:
        return bld
    seq = Building.objects.count() + 1
    while Building.objects.filter(building_id=f"B-{seq:02d}").exists():
        seq += 1
    return Building.objects.create(building_id=f"B-{seq:02d}", building_name=name)


class UnitAddView(APIView):
    perm_map = {"POST": "unit.add"}

    @transaction.atomic
    def post(self, request):
        b = request.data
        required = ["unit_id", "block", "floor_num", "room", "rent_area"]
        for f in required:
            if not b.get(f):
                raise Invalid(f"{f} 必填")
        if Unit.objects.filter(unit_id=b["unit_id"], is_deleted=False).exists():
            raise Conflict("房源编号已存在")
        u = Unit.objects.create(
            unit_id=b["unit_id"],
            building=_resolve_building(b.get("building_name") or "3号楼"),
            block=b["block"],
            room=b["room"],
            floor_num=b["floor_num"],
            rent_area=D(str(b["rent_area"])),
            unit_status=b.get("unit_status", "空置")
        )
        audit(request, "新建", "unit", u.unit_id)
        return Response({"unit_id": u.unit_id, "block": u.block, "room": u.room,
                         "floor_num": u.floor_num, "rent_area": n(u.rent_area),
                         "unit_status": u.unit_status}, status=201)


class UnitMergeView(APIView):
    perm_map = {"POST": "unit.merge"}

    @transaction.atomic
    def post(self, request):
        b = request.data
        new_unit_id = b.get("new_unit_id")
        new_rent_area = D(str(b.get("new_rent_area", 0)))
        source_units = b.get("source_units") or []
        if len(source_units) < 2:
            raise Invalid("至少选择 2 间房源合并")
        if Unit.objects.filter(unit_id=new_unit_id, is_deleted=False).exists():
            raise Conflict("新房号已存在")
        total_area = D(0)
        for uid in source_units:
            u = Unit.objects.select_for_update().filter(unit_id=uid, is_deleted=False).first()
            if not u:
                raise ApiError("NOT_FOUND", f"房源 {uid} 不存在", 404)
            if u.unit_status != "空置":
                raise Conflict(f"房源 {uid} 非空置，不能合并")
            total_area += u.rent_area
        if new_rent_area > 0 and new_rent_area != total_area:
            pass  # 允许手动调整面积
        else:
            new_rent_area = total_area
        # 取第一间作为基础
        first = Unit.objects.filter(unit_id=source_units[0], is_deleted=False).first()
        new_u = Unit.objects.create(
            unit_id=new_unit_id,
            building=first.building,
            block=first.block,
            room=new_unit_id.rsplit("-", 1)[-1],
            floor_num=first.floor_num,
            rent_area=new_rent_area,
            unit_status="空置"
        )
        # 标记源房源为已删除
        for uid in source_units:
            u = Unit.objects.filter(unit_id=uid, is_deleted=False).first()
            if u:
                u.is_deleted = True
                u.save(update_fields=["is_deleted"])
        audit(request, "新建", "unit", new_unit_id, before_after={"merged_from": source_units, "area": str(new_rent_area)})
        return Response({"new_unit_id": new_unit_id, "rent_area": n(new_rent_area),
                         "merged_from": source_units}, status=201)


# ───────────────────────── 佣金 ─────────────────────────
def _agent_item(a):
    return {"agent_id": a.agent_id, "agent": a.agent, "agent_type": a.agent_type,
            "agent_svc_days": {"first": a.svc_first, "renew": a.svc_renew}, "settle_cycle": a.settle_cycle,
            "is_exclusive": a.is_exclusive, "protection_days": a.protection_days,
            "is_active": a.is_active,
            "fee_rule": {"months": n(a.fee_months), "renew_pct": n(a.fee_renew_pct), "gap_days": a.fee_gap_days}}


def _fee_rule_values(body, agent=None):
    fr = body.get("fee_rule") or {}
    defaults = {"months": agent.fee_months if agent else D("1.5"),
                "renew_pct": agent.fee_renew_pct if agent else D("50"),
                "gap_days": agent.fee_gap_days if agent else 90}
    try:
        months = D(str(fr.get("months", defaults["months"])))
        renew_pct = D(str(fr.get("renew_pct", defaults["renew_pct"])))
        gap_days = int(fr.get("gap_days", defaults["gap_days"]))
    except (TypeError, ValueError):
        raise Invalid("中介费规则格式不正确")
    if months < 0 or renew_pct < 0 or gap_days < 0:
        raise Invalid("中介费规则不得为负数")
    return months, renew_pct, gap_days


def _comm_item(c):
    return {"settle_no": c.settle_no, "agent_id": c.agent.agent_id if c.agent else None, "contract_id": c.contract.contract_no,
            "fee_type": c.fee_type, "basis_type": c.basis_type, "basis": n(c.basis), "months": n(c.months),
            "days": c.days, "amount": n(c.amount), "paid": n(c.paid), "outstanding": n(c.amount - c.paid),
            "status": c.status, "first_sign": c.first_sign, "reverse_ref": c.reverse_ref or None,
            "amount_original": n(c.amount_original), "dispute_reason": c.dispute_reason or None,
            "dispute_by": c.dispute_by or None, "amend_reason": c.amend_reason or None,
            "amend_by": c.amend_by or None}


def payable_status(c):
    """应付台账展示口径；与佣金单内部状态一一映射，冲回单不再可核销。"""
    if c.reverse_ref:
        return "冲回"
    return {"待确认": "待确认", "待结算": "待核销", "部分": "部分核销", "结清": "已核销", "作废": "作废"}.get(c.status, c.status)


def _accrual_date(c):
    """计提日期：新单取创建日；历史单回退到结算日 / 合同起租日。"""
    return timezone.localdate(c.created_at) if c.created_at else (c.settle_date or c.contract.rent_start)


def _payable_item(c):
    remaining = max(c.amount - c.paid, D(0))
    return {
        "type": "佣金计提", "settle_no": c.settle_no, "payable_no": c.payable_no or c.settle_no, "bill_no": c.settle_no, "contract_id": c.contract.contract_no,
        "tenant": c.contract.tenant.name if hasattr(c.contract, "tenant") else "",
        "agent_id": c.agent.agent_id if c.agent else None,
        "agent_name": c.agent.agent if c.agent else "直客",
        "fee_type": c.fee_type, "accrual_date": d(_accrual_date(c)),
        "settle_date": d(c.settle_date), "voucher": c.voucher or "",
        "amount": n(c.amount), "paid": n(c.paid), "outstanding": n(remaining),
        "status": c.status, "payable_status": payable_status(c), "reverse_ref": c.reverse_ref or None,
    }


def _refund_payable_item(r):
    """押金退款单 → 应付台账统一结构（与佣金单同列）。"""
    remaining = max(r.amount - r.paid, D(0))
    status = "待核销" if r.paid == 0 else ("已核销" if r.paid >= r.amount else "部分核销")
    apply_date = r.apply_date or (timezone.localdate(r.created_at) if r.created_at else timezone.localdate())
    return {
        "type": "押金退还", "settle_no": r.refund_no, "payable_no": r.payable_no or r.refund_no, "bill_no": r.refund_no,
        "contract_id": r.contract.contract_no, "tenant": r.tenant_name,
        "agent_id": None, "agent_name": r.tenant_name or "承租人",
        "fee_type": "押金退还", "accrual_date": d(apply_date), "settle_date": d(r.settle_date), "voucher": r.voucher or "",
        "amount": n(r.amount), "paid": n(r.paid), "outstanding": n(remaining),
        "status": r.status, "payable_status": status, "reverse_ref": None, "refund": True,
    }


def _record_refund_payment(rf, amount, paid_date, voucher, remark, operator):
    """押金退款核销只追加流水，汇总值与状态同步回退款单；原记录不改不删。"""
    before = n(rf.paid)
    rf.paid = q2(rf.paid + amount)
    rf.status = "已核销" if rf.paid >= rf.amount else "部分核销"
    rf.settle_date = paid_date
    rf.voucher = voucher or ""
    rf.save(update_fields=["paid", "status", "settle_date", "voucher"])
    DepositRefundPayment.objects.create(refund=rf, amount=amount, paid_date=paid_date,
                                        voucher_no=voucher or "", remark=remark or "", operator=operator or "")
    return before


def _validate_write_off(amount_raw, paid, total, mode):
    """核销通用校验：金额>0 且不超未付；mode=full 须等额、partial 须小于余额。返回 (amt, remaining)。"""
    try:
        amt = q2(amount_raw)
    except Exception:
        raise Invalid("amount 须为数字")
    remaining = q2(total - paid)
    if amt <= 0 or amt > remaining:
        raise Invalid("核销金额须大于 0 且不得超过未付余额", [{"field": "amount", "reason": "超额阻断"}])
    if mode is not None:
        if mode not in ("full", "partial"):
            raise Invalid("mode 须为 full 或 partial", [{"field": "mode", "reason": "非法模式"}])
        if mode == "full" and amt != remaining:
            raise Invalid(f"全额核销金额须等于未核销余额（{n(remaining)}）", [{"field": "amount", "reason": "全额须覆盖余额"}])
        if mode == "partial" and amt >= remaining:
            raise Invalid(f"部分核销金额须小于未核销余额（{n(remaining)}）", [{"field": "amount", "reason": "部分须小于余额"}])
    return amt, remaining


def _record_commission_payment(cm, amount, paid_date, voucher, remark, operator):
    """佣金核销只追加流水，汇总值与状态同步回佣金单；原记录不改不删。"""
    before = n(cm.paid)
    cm.paid = q2(cm.paid + amount)
    cm.status = "结清" if cm.paid == cm.amount else "部分"
    cm.settle_date = paid_date
    cm.voucher = voucher or ""
    cm.save(update_fields=["paid", "status", "settle_date", "voucher"])
    CommissionPayment.objects.create(commission=cm, amount=amount, paid_date=paid_date,
                                     voucher_no=voucher or "", remark=remark or "", operator=operator or "")
    return before


def _get_agent(agent_id):
    a = Agent.objects.filter(agent_id=agent_id, is_deleted=False).first()
    if not a:
        raise ApiError("NOT_FOUND", "中介不存在或已删除", 404)
    return a


class AgentsView(APIView):
    perm_map = {"GET": "receivable.manage", "POST": "agent.add"}

    def get(self, request):
        return Response([_agent_item(a) for a in Agent.objects.filter(is_deleted=False)])

    @transaction.atomic
    def post(self, request):
        b = request.data
        if not b.get("agent") or not b.get("agent_type"):
            raise Invalid("agent 与 agent_type 必填")
        if Agent.objects.filter(agent=b["agent"], is_deleted=False).exists():
            raise Invalid("该中介名称已存在")
        svc = b.get("agent_svc_days", {})
        months, renew_pct, gap_days = _fee_rule_values(b)
        a = Agent.objects.create(agent_id=next_no(Agent, "agent_id", "A-"), agent=b["agent"], agent_type=b["agent_type"],
                                 svc_first=svc.get("first", 45), svc_renew=svc.get("renew", 20),
                                 settle_cycle=b.get("settle_cycle", "季结"), is_exclusive=b.get("is_exclusive", False),
                                 protection_days=b.get("protection_days", 180),
                                 fee_months=months, fee_renew_pct=renew_pct, fee_gap_days=gap_days)
        audit(request, "新建", "agent", a.agent_id, before_after={"after": _agent_item(a)})
        return Response(_agent_item(a), status=201)


class AgentDetailView(APIView):
    """中介基础信息编辑与软删除；有合同或计提单的中介只能停用不能删除。"""
    perm_map = {"PUT": "agent.edit", "DELETE": "agent.delete"}

    @transaction.atomic
    def put(self, request, agent_id):
        a = _get_agent(agent_id)
        b = request.data
        if not b.get("agent") or not b.get("agent_type"):
            raise Invalid("agent 与 agent_type 必填")
        if Agent.objects.filter(agent=b["agent"], is_deleted=False).exclude(pk=a.pk).exists():
            raise Invalid("该中介名称已存在")
        before = _agent_item(a)
        svc = b.get("agent_svc_days", {})
        try:
            a.agent, a.agent_type = b["agent"], b["agent_type"]
            a.settle_cycle = b.get("settle_cycle", a.settle_cycle)
            a.protection_days = int(b.get("protection_days", a.protection_days))
            a.svc_first = int(svc.get("first", a.svc_first))
            a.svc_renew = int(svc.get("renew", a.svc_renew))
        except (TypeError, ValueError):
            raise Invalid("中介资料格式不正确")
        a.is_exclusive = bool(b.get("is_exclusive", a.is_exclusive))
        a.save()
        audit(request, "编辑", "agent", a.agent_id, before_after={"before": before, "after": _agent_item(a)})
        return Response(_agent_item(a))

    @transaction.atomic
    def delete(self, request, agent_id):
        a = _get_agent(agent_id)
        if Contract.objects.filter(agent=a, is_deleted=False).exists() or Commission.objects.filter(agent=a).exists():
            raise Conflict("该中介已有合同或计提单，不可删除；请改用「停用合作」")
        before = _agent_item(a)
        a.is_deleted = True
        a.save(update_fields=["is_deleted"])
        audit(request, "删除", "agent", a.agent_id, before_after={"before": before}, note="软删除，业务记录不追溯")
        return Response(status=204)


class AgentStatusView(APIView):
    """中介合作状态变更：停用后不可被新合同选择，历史合同与计提单不追溯。"""
    perm_map = {"PUT": "agent.status"}

    @transaction.atomic
    def put(self, request, agent_id):
        a = _get_agent(agent_id)
        active = request.data.get("is_active")
        if not isinstance(active, bool):
            raise Invalid("is_active 须为布尔值")
        before = _agent_item(a)
        a.is_active = active
        a.save(update_fields=["is_active"])
        audit(request, "变更", "agent", a.agent_id,
              before_after={"before": {"is_active": before["is_active"]}, "after": {"is_active": active}},
              note="启用合作" if active else "停用合作")
        return Response(_agent_item(a))


class AgentFeeRuleView(APIView):
    """单个中介的规则：中介费 + 招商服务费首签 / 续签天数，历史计提单不追溯。"""
    perm_map = {"PUT": "agent.edit"}

    @transaction.atomic
    def put(self, request, agent_id):
        a = _get_agent(agent_id)
        b = request.data
        old = _agent_item(a)
        before = {"fee_rule": old["fee_rule"], "agent_svc_days": old["agent_svc_days"]}
        months, renew_pct, gap_days = _fee_rule_values(b, a)
        svc = b.get("agent_svc_days", {})
        try:
            svc_first, svc_renew = int(svc.get("first", a.svc_first)), int(svc.get("renew", a.svc_renew))
        except (TypeError, ValueError):
            raise Invalid("招商服务费天数格式不正确")
        if svc_first < 0 or svc_renew < 0:
            raise Invalid("招商服务费天数不得为负数")
        a.fee_months, a.fee_renew_pct, a.fee_gap_days = months, renew_pct, gap_days
        a.svc_first, a.svc_renew = svc_first, svc_renew
        a.save(update_fields=["fee_months", "fee_renew_pct", "fee_gap_days", "svc_first", "svc_renew"])
        after = _agent_item(a)
        audit(request, "编辑", "agent_fee_rule", a.agent_id,
              before_after={"before": before,
                            "after": {"fee_rule": after["fee_rule"], "agent_svc_days": after["agent_svc_days"]}})
        return Response({**after["fee_rule"], "agent_svc_days": after["agent_svc_days"]})


class CommissionsView(APIView):
    perm_map = {"GET": "commission.view", "POST": "receivable.manage"}

    def get(self, request):
        qs = Commission.objects.select_related("agent", "contract").order_by("-id")
        for f in ("status", "fee_type"):
            if request.query_params.get(f):
                qs = qs.filter(**{f: request.query_params[f]})
        return Response(paginate(request, qs, _comm_item))

    @transaction.atomic
    def post(self, request):
        b = request.data
        c = get_contract(b.get("contract_id"))
        fee = b.get("fee_type")
        if fee not in ("中介费", "招商服务费"):
            raise Invalid("fee_type 须为 中介费 / 招商服务费")
        # 只允许计提「客户获客渠道绑定中介 = 合同成交渠道」的合同
        if not c.agent or not c.tenant.source_agent_id or c.agent_id != c.tenant.source_agent_id:
            raise Invalid("该合同未关联获客中介，不可计提佣金")
        if Commission.objects.filter(contract=c, fee_type=fee, reverse_ref="").exists():
            raise Conflict("该合同该费用已计提（一单一费）")
        # 规则取合同所属中介的独立配置；历史计提单金额不随规则变更追溯
        r = ce.AgencyRule(c.agent.fee_months, c.agent.fee_renew_pct / 100, c.agent.fee_gap_days)
        prev = Contract.objects.filter(tenant=c.tenant, end_date__lt=c.rent_start).exclude(pk=c.pk).order_by("-end_date").first()
        try:
            first = ce.is_first_sign(prev.end_date if prev else None, c.rent_start,
                                     gap_days=r.gap_days, confirm=b.get("first_sign_confirm"))
        except ce.NeedManualConfirm as e:
            raise Conflict(str(e), "NEED_MANUAL_CONFIRM")
        if fee == "中介费":
            x = ce.agency_fee(c.monthly_rent, r, first, b.get("months"))
        else:
            days = b.get("days") or (c.agent.svc_first if first else c.agent.svc_renew)
            x = ce.service_fee(c.ner or 0, c.area, int(days))
        cm = Commission.objects.create(
            settle_no=f"CS{timezone.now().year}{Commission.objects.count() + 1:05d}", payable_no=next_payable_no(),
            agent=c.agent, contract=c,
            fee_type=fee, basis_type=x["basis_type"], basis=x["basis"], months=x.get("months"), days=x.get("days"),
            amount=x["amount"], first_sign=first)
        recalc_cost_price(c)  # 佣金变动 → 重算③成本单价
        audit(request, "新建", "commission", cm.settle_no, before_after={"amount": n(cm.amount)})
        return Response(_comm_item(cm), status=201)


class CommissionActionView(APIView):
    perm_map = {"POST": "receivable.manage"}

    @transaction.atomic
    def post(self, request, settle_no, action):
        cm = Commission.objects.select_for_update().filter(settle_no=settle_no).first()
        if not cm:
            raise ApiError("NOT_FOUND", "计提单不存在", 404)
        b = request.data
        if action == "confirm":
            if cm.status != "待确认":
                raise Illegal("仅待确认状态可确认")
            cm.status = "待结算"
        elif action == "revoke":
            # 撤销确认：待结算 → 待确认；一旦应付台账已有核销（含红冲流水），不可撤回
            if cm.status != "待结算":
                raise Illegal("仅已确认（待结算）状态可撤销")
            if cm.paid != 0 or CommissionPayment.objects.filter(commission=cm).exists():
                raise Illegal("应付台账已核销，不可撤销")
            cm.status = "待确认"
        elif action == "amend":
            # 财务更正金额：须先有招商的金额异议反馈；状态仍为「待确认」，留痕前后值 + 原因 + 操作人
            if cm.status != "待确认":
                raise Illegal("仅待确认状态可更正金额")
            if cm.paid != 0 or CommissionPayment.objects.filter(commission=cm).exists():
                raise Illegal("已核销不可更正金额")
            if not cm.dispute_reason:
                raise Illegal("须先有招商反馈的金额异议，方可更正")
            reason = (b.get("reason") or "").strip()
            if not reason:
                raise Invalid("请填写更正原因")
            amt = q2(b.get("amount"))
            if amt <= 0:
                raise Invalid("更正金额须大于 0")
            before = n(cm.amount)
            if cm.amount_original is None:
                cm.amount_original = cm.amount
            cm.amount = amt
            cm.amend_reason, cm.amend_by, cm.amend_at = reason, request.user.name, timezone.now()
            cm.save()
            recalc_cost_price(cm.contract)  # 佣金金额变动 → 重算③成本单价
            audit(request, "修改", "commission", cm.settle_no,
                  before_after={"amount": before, "amount_new": n(amt), "reason": reason}, note="amend")
            return Response(_comm_item(cm))
        elif action == "settle":
            if cm.status not in ("待结算", "部分"):
                raise Illegal("须先人工确认计提")
            amt = q2(b.get("amount"))
            if amt <= 0 or cm.paid + amt > cm.amount:
                raise Invalid("结算金额非法或超过应付")
            _record_commission_payment(cm, amt, timezone.localdate(), b.get("voucher", ""), "", request.user.name)
        elif action == "reverse":
            exit_ = Exit.objects.filter(no=b.get("exit_id")).first()
            if not exit_:
                raise Invalid("exit_id 无效")
            total = max((exit_.contract.end_date.year - exit_.contract.rent_start.year) * 12 +
                        exit_.contract.end_date.month - exit_.contract.rent_start.month + 1, 1)
            neg = ce.reverse(cm.amount, int(b.get("unfulfilled_months", 0)), total)  # 红字冲回，原单不删
            Commission.objects.create(settle_no=cm.settle_no + "-R", payable_no=next_payable_no(),
                                      agent=cm.agent, contract=cm.contract,
                                      fee_type=cm.fee_type, basis_type=cm.basis_type, basis=cm.basis, amount=neg,
                                      status="待结算", reverse_ref=exit_.no, first_sign=cm.first_sign)
            recalc_cost_price(cm.contract)  # 红冲为负数佣金 → 重算③成本单价
            audit(request, "新建", "commission", cm.settle_no + "-R", before_after={"amount": n(neg)})
            return Response({"reversed_amount": n(neg)}, status=201)
        else:
            raise ApiError("NOT_FOUND", "未知操作", 404)
        cm.save()
        audit(request, "修改", "commission", cm.settle_no, note=action)
        return Response(_comm_item(cm))


class CommissionFeedbackView(APIView):
    """招商反馈佣金金额错误：仅待确认、未核销可反馈；状态不变，记录原因 + 操作人 + 留痕。"""
    perm_map = {"POST": "commission.feedback"}

    @transaction.atomic
    def post(self, request, settle_no):
        cm = Commission.objects.select_for_update().filter(settle_no=settle_no).first()
        if not cm:
            raise ApiError("NOT_FOUND", "计提单不存在", 404)
        if cm.status != "待确认":
            raise Illegal("仅待确认状态可反馈金额错误")
        if cm.paid != 0 or CommissionPayment.objects.filter(commission=cm).exists():
            raise Illegal("已核销不可反馈金额错误")
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("请填写金额异议原因")
        if cm.amount_original is None:
            cm.amount_original = cm.amount
        cm.dispute_reason, cm.dispute_by, cm.dispute_at = reason, request.user.name, timezone.now()
        cm.save()
        audit(request, "修改", "commission", cm.settle_no,
              before_after={"dispute_reason": reason}, note="feedback")
        return Response(_comm_item(cm))


class PayablesView(APIView):
    """应付台账：佣金计提单 + 押金退款单，一单一账，核销在该台账完成。"""
    perm_map = {"GET": "receivable.manage"}

    def get(self, request):
        q = request.query_params
        # 两类单据：(kind, obj)，统一筛选后由分派 mapper 序列化
        rows = [("commission", c) for c in Commission.objects.select_related("agent", "contract__tenant").order_by("id")]
        rows += [("refund", r) for r in DepositRefund.objects.select_related("contract__tenant").order_by("id")]
        filtered = []
        for kind, obj in rows:
            if kind == "commission":
                if q.get("agent_id") and (not obj.agent or obj.agent.agent_id != q["agent_id"]):
                    continue
                date_val, stat = _accrual_date(obj), payable_status(obj)
                search = (f"{obj.settle_no}{obj.payable_no or ''}{obj.contract.contract_no}{obj.contract.tenant.name}"
                          f"{obj.agent.agent if obj.agent else ''}{obj.agent.agent_id if obj.agent else ''}")
            else:
                date_val = obj.apply_date or (timezone.localdate(obj.created_at) if obj.created_at else None)
                stat = "待核销" if obj.paid == 0 else ("已核销" if obj.paid >= obj.amount else "部分核销")
                search = f"{obj.refund_no}{obj.payable_no or ''}{obj.contract.contract_no}{obj.tenant_name}"
            if q.get("fee_type") and not (kind == "refund" and q["fee_type"] == "押金退还") \
                    and not (kind == "commission" and obj.fee_type == q["fee_type"]):
                continue
            if q.get("year") and not (date_val and date_val.year == int(q["year"])):
                continue
            if q.get("month") and not (date_val and date_val.month == int(q["month"])):
                continue
            if q.get("status") and stat != q["status"]:
                continue
            kw = q.get("keyword", "").strip()
            if kw and kw not in search:
                continue
            filtered.append((kind, obj))

        def mapper(item):
            kind, obj = item
            return _refund_payable_item(obj) if kind == "refund" else _payable_item(obj)

        resp = paginate(request, filtered, mapper)
        resp["totals"] = {
            "payable": n(sum((o.amount for _, o in filtered), D(0))),
            "paid": n(sum((o.paid for _, o in filtered), D(0))),
            "outstanding": n(sum((max(o.amount - o.paid, D(0)) for _, o in filtered), D(0))),
        }
        return Response(resp)


class PayableWriteOffView(APIView):
    """应付台账核销：佣金计提单（须先确认）与押金退款单均可核销，超额阻断，流水只增不改。"""
    perm_map = {"POST": "receivable.manage"}

    @idempotent
    @transaction.atomic
    def post(self, request, settle_no):
        paid_date = _date(request.data.get("paid_date"), "paid_date") or timezone.localdate()
        voucher = request.data.get("voucher", "")
        remark = request.data.get("remark", "")
        mode = request.data.get("mode")
        mode_label = {"full": "全额核销", "partial": "部分核销"}.get(mode, "核销")

        # 押金退款单：单号 TK- 前缀
        rf = DepositRefund.objects.select_for_update().filter(refund_no=settle_no).first()
        if rf:
            if rf.amount <= 0 or rf.status == "已核销":
                raise Illegal("退款单已结清或金额无效，不可再核销")
            amt, _ = _validate_write_off(request.data.get("amount"), rf.paid, rf.amount, mode)
            before = _record_refund_payment(rf, amt, paid_date, voucher, remark, request.user.name)
            audit(request, "修改", "deposit_refund", rf.refund_no, before_after={"paid": [before, n(rf.paid)]},
                  note=f"退款{mode_label} {n(amt)}；{remark}"[:500])
            return Response(_refund_payable_item(rf))

        # 佣金计提单
        cm = Commission.objects.select_for_update().filter(settle_no=settle_no).first()
        if not cm:
            raise ApiError("NOT_FOUND", "应付单不存在", 404)
        if cm.reverse_ref or cm.amount <= 0:
            raise Invalid("冲回单不可核销")
        if cm.status not in ("待结算", "部分"):
            raise Illegal("计提单须先人工确认，且未结清 / 未作废才可核销")
        amt, _ = _validate_write_off(request.data.get("amount"), cm.paid, cm.amount, mode)
        before = _record_commission_payment(cm, amt, paid_date, voucher, remark, request.user.name)
        audit(request, "修改", "payable", cm.settle_no, before_after={"paid": [before, n(cm.paid)]},
              note=f"应付{mode_label} {n(amt)}；{remark}"[:500])
        return Response(_payable_item(cm))


class PayablePaymentReverseView(APIView):
    """应付核销红冲：追加等额负数流水，原核销不改不删；一笔只能冲一次。"""
    perm_map = {"POST": "receivable.manage"}

    @idempotent
    @transaction.atomic
    def post(self, request, pk):
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("红冲须填写原因", [{"field": "reason", "reason": "必填"}])
        is_refund = request.data.get("type") == "refund" or request.query_params.get("type") == "refund"

        if is_refund:
            orig = DepositRefundPayment.objects.select_for_update().filter(pk=pk).first()
            if not orig:
                raise ApiError("NOT_FOUND", "退款流水不存在", 404)
            if orig.reverses_id is not None or DepositRefundPayment.objects.filter(reverses=orig).exists():
                raise Conflict("该笔核销已红冲或本身为红冲记录", 409)
            rf = DepositRefund.objects.select_for_update().get(pk=orig.refund_id)
            before = n(rf.paid)
            rf.paid = q2(rf.paid - orig.amount)
            if rf.paid < 0:
                raise Conflict("红冲后已核销为负，请先核对台账", 409)
            rf.status = "待核销" if rf.paid == 0 else "部分核销"
            left = DepositRefundPayment.objects.filter(refund=rf, amount__gt=0, reversal__isnull=True) \
                .exclude(pk=orig.pk).order_by("-paid_date").first()
            rf.settle_date = left.paid_date if left else None
            rf.save(update_fields=["paid", "status", "settle_date"])
            neg = DepositRefundPayment.objects.create(refund=rf, amount=-orig.amount, paid_date=timezone.localdate(),
                                                      voucher_no=orig.voucher_no,
                                                      remark=f"红冲 #{orig.pk}：{reason}"[:300],
                                                      operator=request.user.name, reverses=orig)
            audit(request, "修改", "deposit_refund", rf.refund_no, before_after={"paid": [before, n(rf.paid)]},
                  note=f"红冲退款核销 #{orig.pk}：{reason}"[:500])
            return Response({"id": neg.id, "reversed_amount": n(orig.amount), **_refund_payable_item(rf)}, status=201)

        orig = CommissionPayment.objects.select_for_update().filter(pk=pk).first()
        if not orig:
            raise ApiError("NOT_FOUND", "核销流水不存在", 404)
        if orig.reverses_id is not None or CommissionPayment.objects.filter(reverses=orig).exists():
            raise Conflict("该笔核销已红冲或本身为红冲记录", 409)
        cm = Commission.objects.select_for_update().get(pk=orig.commission_id)
        before = n(cm.paid)
        cm.paid = q2(cm.paid - orig.amount)
        if cm.paid < 0:
            raise Conflict("红冲后已核销为负，请先核对台账", 409)
        cm.status = "待结算" if cm.paid == 0 else ("结清" if cm.paid == cm.amount else "部分")
        left = CommissionPayment.objects.filter(commission=cm, amount__gt=0, reversal__isnull=True) \
            .exclude(pk=orig.pk).order_by("-paid_date").first()
        cm.settle_date = left.paid_date if left else None
        cm.save(update_fields=["paid", "status", "settle_date"])
        neg = CommissionPayment.objects.create(commission=cm, amount=-orig.amount, paid_date=timezone.localdate(),
                                               voucher_no=orig.voucher_no,
                                               remark=f"红冲 #{orig.pk}：{reason}"[:300],
                                               operator=request.user.name, reverses=orig)
        audit(request, "修改", "payable", cm.settle_no, before_after={"paid": [before, n(cm.paid)]},
              note=f"红冲核销 #{orig.pk}：{reason}"[:500])
        return Response({"id": neg.id, "reversed_amount": n(orig.amount), **_payable_item(cm)}, status=201)


# ───────────────────────── 退租 ─────────────────────────
def _json_safe(res):
    """结算结果转 JSON 安全字典：Decimal→字符串，其余原样。"""
    return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in res.items()}


def _deposit_final_settle(e, deduct_total):
    """押金结算落账：押金 − 各项扣款 − 本次押金扣项 → 最终余额。

    复用费用测算保存的 settlement.calc；若未测算则按合同欠费 + 提前退租违约金现场计算。
    返回完整结算结果（含 final_balance）。
    """
    c = e.contract
    calc = (e.settlement or {}).get("calc") or {}
    if calc:
        unpaid = D(str(calc.get("arrears", 0) or 0))
        penalty = D(str(calc.get("penalty", 0) or 0))
        clawback = D(str(calc.get("concession_clawback", 0) or 0))
        occ = D(str(calc.get("occupation_fee", 0) or 0))
        utilities = D(str(calc.get("utilities", 0) or 0))
    else:
        unpaid = sum((r.amount - r.received for r in c.receivables.filter(void=False, due_date__lte=timezone.localdate())), D(0))
        penalty = c.monthly_rent * 3 if e.reason == "early" else D(0)
        clawback = D(str((e.settlement or {}).get("concession_clawback", 0) or 0))
        occ = utilities = D(0)
    res = se.settle(deposit=c.deposit_amount, arrears=unpaid, penalty=penalty, clawback=clawback,
                    occupation_fee=occ, utilities=utilities, acceptance_date=e.acceptance_date)
    final = q2(D(str(res["balance"])) - q2(deduct_total))
    res = {**res, "deposit_deduct": q2(deduct_total), "final_balance": final,
           "direction": "应退" if final > 0 else ("应补缴" if final < 0 else "两清")}
    return res


def _ensure_refund_bill(e, res, operator):
    """按最终结算落实单据（幂等，一退租单最多一次）：
    - 应退（final_balance>0）→ 押金退款单，进应付台账；
    - 应补缴（final_balance<0）→ 应收补缴账单，进应收台账。
    """
    c = e.contract
    final = D(str(res["final_balance"]))
    created = {"refund_no": None, "supplement_bill_no": None}
    existing_refund = DepositRefund.objects.filter(exit=e).first()
    if existing_refund:
        created["refund_no"] = existing_refund.refund_no  # 幂等：回填已有单号
    if e.supplement_bill_no:
        created["supplement_bill_no"] = e.supplement_bill_no  # 幂等：回填已有补缴单号
    if final > 0 and not existing_refund:
        rf = DepositRefund.objects.create(
            refund_no=next_refund_no(), payable_no=next_payable_no(), exit=e, contract=c,
            tenant_name=c.tenant.name, amount=final, apply_date=e.acceptance_date,
            refund_due_date=_date(res.get("refund_due_date"), "refund_due_date"), calc=_json_safe(res))
        created["refund_no"] = rf.refund_no
        audit(None, "新建", "deposit_refund", rf.refund_no,
              note=f"押金结算自动生成退款单，应退 {n(final)}（来源退租单 {e.no}）", actor=operator)
    elif final < 0 and not e.supplement_bill_no:
        amt = -final
        due = e.acceptance_date or timezone.localdate()
        ym = due.strftime("%Y%m")
        n_no = 1
        while Receivable.objects.filter(bill_no=f"BL-{ym}-S{c.id:03d}{n_no:02d}").exists():
            n_no += 1
        bill_no = f"BL-{ym}-S{c.id:03d}{n_no:02d}"
        Receivable.objects.create(
            bill_no=bill_no, contract=c, seq=999, period_from=due, period_to=due, due_date=due,
            cat="押金", amount=amt, tax_point=c.tax_point, account_tail=c.account_tail,
            entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
        e.supplement_bill_no = bill_no
        e.save(update_fields=["supplement_bill_no"])
        created["supplement_bill_no"] = bill_no
        audit(None, "新建", "receivable", bill_no,
              note=f"押金结算自动生成补缴账单，应补 {n(amt)}（来源退租单 {e.no}）", actor=operator)
    return created


def _exit_item(e):
    rf = DepositRefund.objects.filter(exit=e).first()
    return {"no": e.no, "contract_id": e.contract.contract_no, "reason": e.reason, "status": e.status, "step": e.step,
            "done": e.done_steps, "prev_lc": e.prev_lc or None, "planned_exit_date": d(e.planned_exit_date),
            "actual_exit_date": d(e.actual_exit_date), "settlement": e.settlement, "legal_stage": e.legal_stage or None,
            "refund_no": rf.refund_no if rf else None, "refund_amount": n(rf.amount) if rf else None,
            "refund_status": ("待核销" if rf.paid == 0 else ("已核销" if rf.paid >= rf.amount else "部分核销")) if rf else None,
            "supplement_bill_no": e.supplement_bill_no or None,
            "closed_at": e.closed_at.isoformat() if e.closed_at else None, "steps": se.EXIT_STEPS}


class ExitsView(APIView):
    perm_map = {"GET": "exit.manage", "POST": "exit.manage"}

    def get(self, request):
        qs = Exit.objects.select_related("contract").order_by("-id")
        for f in ("status", "reason"):
            if request.query_params.get(f):
                qs = qs.filter(**{f: request.query_params[f]})
        return Response(paginate(request, qs, _exit_item))

    @transaction.atomic
    def post(self, request):
        b = request.data
        c = Contract.objects.select_for_update().get(pk=get_contract(b.get("contract_id")).pk)
        reason = b.get("reason")
        if reason not in ("expiry", "early", "breach"):
            raise Invalid("reason 须为 expiry / early / breach")
        need = {"expiry": "expired", "early": "leasing", "breach": "leasing"}[reason]
        if c.lc != need:
            zh = {"leasing": "在租", "expired": "已到期", "vacating": "退租中", "terminated": "已终止", "draft": "草稿",
                  "pending_sign": "待签约", "signed": "已签约", "amended": "在租（已变更）"}
            rz = {"expiry": "到期退租", "early": "提前退租", "breach": "违约清退"}
            raise Illegal(f"{rz[reason]}须从「{zh[need]}」状态的合同发起，当前为「{zh.get(c.lc, c.lc)}」")
        if c.exits.filter(status="active").exists():
            raise Conflict("该合同已有进行中的退租单")
        e = Exit.objects.create(no=next_no(Exit, "no", "TZ-"), contract=c, reason=reason, prev_lc=c.lc,
                                planned_exit_date=_date(b.get("planned_exit_date"), "planned_exit_date"),
                                apply_date=timezone.localdate(), done_steps=[], step=1)
        c.prev_lc, c.lc = c.lc, "vacating"
        c.save(update_fields=["prev_lc", "lc"])
        for cu in c.units.select_related("unit"):  # 退租中：房源仍占用，禁止预订/拆分
            cu.unit.unit_status = "退租中"
            cu.unit.save(update_fields=["unit_status"])
        audit(request, "新建", "exit", e.no, before_after={"lc": [c.prev_lc, "vacating"]})
        return Response(_exit_item(e), status=201)


def _exit(no):
    e = Exit.objects.select_related("contract").select_for_update().filter(no=no).first()
    if not e:
        raise ApiError("NOT_FOUND", "退租单不存在", 404)
    return e


class ExitDetailView(APIView):
    perm_map = {"GET": "exit.manage"}

    def get(self, request, no):
        e = Exit.objects.select_related("contract").filter(no=no).first()
        if not e:
            raise ApiError("NOT_FOUND", "退租单不存在", 404)
        return Response(_exit_item(e))


class ExitStepView(APIView):
    perm_map = {"POST": "exit.manage"}

    @transaction.atomic
    def post(self, request, no, step):
        e = _exit(no)
        if e.status != "active":
            raise Illegal("退租单已结束")
        if not 1 <= step <= 8:
            raise Invalid("step 须为 1–8")
        if step in e.done_steps:
            raise Conflict("该步已完成（已完成步骤只读，回退须审批）")
        if step != len(e.done_steps) + 1:
            raise Illegal(f"八步不可跳过：当前应办理第 {len(e.done_steps) + 1} 步")
        if step == 6 and not e.deposit_settled:
            raise Conflict("押金未结算，不得进入押金处理完成")
        if step == 6 and e.litigation:
            raise Conflict("涉诉期间押金处置冻结")
        e.done_steps = e.done_steps + [step]
        e.step = min(step + 1, 8)
        e.save()
        audit(request, "修改", "exit", e.no, before_after={"step_done": step}, note=request.data.get("note", ""))
        return Response(_exit_item(e))


class ExitSettlementView(APIView):
    perm_map = {"POST": "exit.manage"}
    read_only_methods = ("POST",)

    @transaction.atomic
    def post(self, request, no):
        e = Exit.objects.select_for_update().select_related("contract").filter(no=no).first()
        if not e:
            raise ApiError("NOT_FOUND", "退租单不存在", 404)
        b, c = request.data, e.contract
        unpaid = sum((r.amount - r.received for r in c.receivables.filter(void=False, due_date__lte=timezone.localdate())), D(0))
        penalty = clawback = D(0)
        if e.reason == "early":
            penalty = c.monthly_rent * 3  # 提前退租：3 个月租金违约金
            if c.rent_free_clawback in ("全额追回", "按比例"):
                clawback = D(str(b.get("clawback", 0)))
        occ = se.occupation_fee(c.price_day * c.area, int(b.get("overdue_days", 0))) if int(b.get("overdue_days", 0)) else D(0)
        res = se.settle(deposit=c.deposit_amount, arrears=unpaid, penalty=penalty, clawback=clawback,
                        occupation_fee=occ, utilities=D(str(b.get("utilities", 0))),
                        acceptance_date=_date(b.get("acceptance_date"), "acceptance_date"))
        # 结算留痕：完整结果存 settlement.calc（供押金结算落账生成退款/补缴单），
        # 同时保留违约金/追回供④实际单价在完结时回算。
        e.settlement = {**(e.settlement or {}), "penalty": str(q2(penalty)),
                        "concession_clawback": str(q2(clawback)), "calc": _json_safe(res)}
        if res.get("refund_due_date") and b.get("acceptance_date"):
            e.actual_exit_date = _date(b.get("acceptance_date"), "acceptance_date")
        e.save(update_fields=["settlement", "actual_exit_date"])
        return Response({k: (n(v) if isinstance(v, Decimal) else v) for k, v in res.items()})


class ExitDepositView(APIView):
    perm_map = {"POST": "exit.manage"}

    @transaction.atomic
    def post(self, request, no):
        e = _exit(no)
        if not request.data.get("acceptance_date"):
            raise Invalid("acceptance_date 必填")
        items = request.data.get("deduct_items", [])
        if any(not i.get("basis") for i in items):
            raise Invalid("押金扣项须逐项有依据（账单号 / 照片）")
        e.acceptance_date = _date(request.data["acceptance_date"], "acceptance_date")
        e.deposit_settled = True
        if not e.actual_exit_date:
            e.actual_exit_date = e.acceptance_date
        deduct_total = sum((D(str(i.get("amount", 0) or 0)) for i in items), D(0))
        # 最终结算（押金 − 各项扣款 − 本次扣项），落账生成退款/补缴单（幂等）
        res = _deposit_final_settle(e, deduct_total)
        e.settlement = {**(e.settlement or {}), "deposit_deduct": str(q2(deduct_total)), "final": _json_safe(res)}
        e.save()
        created = _ensure_refund_bill(e, res, request.user.name)
        detail = "；".join(f"{i.get('item', '?')} {i.get('amount', '?')}（依据 {i['basis']}）" for i in items)
        extra = ""
        if created["refund_no"]:
            extra = f"；自动生成退款单 {created['refund_no']}（应退 {n(res['final_balance'])}）"
        elif created["supplement_bill_no"]:
            extra = f"；自动生成补缴账单 {created['supplement_bill_no']}（应补 {n(-res['final_balance'])}）"
        audit(request, "修改", "exit", e.no, note="押金结算" + (f"，扣项：{detail}" if detail else "，无扣项") + extra)
        out = _exit_item(e)
        out["final_settlement"] = {k: (n(v) if isinstance(v, Decimal) else v) for k, v in res.items()}
        out.update(created)
        return Response(out)


class ExitCloseView(APIView):
    perm_map = {"POST": "exit.manage"}

    @transaction.atomic
    def post(self, request, no):
        e = _exit(no)
        ok, why = se.can_close(set(e.done_steps), e.deposit_settled)
        if not ok:
            raise Conflict(why)
        c = e.contract
        try:
            sm.check(c.lc, "terminated")
        except sm.IllegalTransition as ex:
            raise Illegal(str(ex))
        c.lc, c.vacate_date = "terminated", timezone.localdate()
        if not e.actual_exit_date:
            e.actual_exit_date = e.acceptance_date or c.vacate_date
        settle_actual_unit_price(c, e, save=False)  # ④ 实际单价：实收−佣金+违约金−扣款 /（合同面积×实际占用天数）
        c.save(update_fields=["lc", "vacate_date", "unit_price_actual"])
        for cu in c.units.select_related("unit"):  # 完结确认后才释放房间（闸门三）
            cu.unit.unit_status = "空置"
            cu.unit.save(update_fields=["unit_status"])
            cu.end_date = timezone.localdate()
            cu.save(update_fields=["end_date"])
        e.status, e.closed_at = "done", timezone.now()
        e.save()
        audit(request, "修改", "exit", e.no, before_after={"lc": ["vacating", "terminated"]}, note="退租完结，房源释放")
        return Response(_exit_item(e))


class ExitCancelView(APIView):
    perm_map = {"POST": "exit.manage"}

    @transaction.atomic
    def post(self, request, no):
        e = _exit(no)
        if e.status != "active":
            raise Illegal("仅进行中的退租单可取消")
        if not request.data.get("reason"):
            raise Invalid("取消退租须填写原因")
        c = e.contract
        sm.check("vacating", e.prev_lc, e.prev_lc)
        c.lc, c.prev_lc = e.prev_lc, ""
        c.save(update_fields=["lc", "prev_lc"])
        for cu in c.units.select_related("unit"):
            cu.unit.unit_status = "在租"
            cu.unit.save(update_fields=["unit_status"])
        e.status = "cancel"
        e.save()
        audit(request, "修改", "exit", e.no, note="取消退租：" + request.data["reason"])
        return Response(_exit_item(e))


# ───────────────────────── 提醒 ─────────────────────────
def _ensure_rules():
    if not ReminderRule.objects.exists():
        for code, (name, lead, ch) in rem.RULES.items():
            ReminderRule.objects.create(code=code, name=name, lead_days=lead, channels=ch + ["企微"],
                                        roles=["招商", "财务"] if "OVERDUE" in code or "RENT" in code else ["招商"])


class ReminderRulesView(APIView):
    perm_map = {"GET": "contract.view"}

    def get(self, request):
        _ensure_rules()
        return Response([{"code": r.code, "name": r.name, "lead_days": r.lead_days, "channels": r.channels,
                          "roles": r.roles, "enabled": r.enabled} for r in ReminderRule.objects.order_by("id")])


class ReminderRuleEditView(APIView):
    perm_map = {"PUT": "reminder.rule_manage"}

    @transaction.atomic
    def put(self, request, code):
        _ensure_rules()
        r = ReminderRule.objects.filter(code=code).first()
        if not r:
            raise ApiError("NOT_FOUND", "规则不存在", 404)
        before = {"lead_days": r.lead_days, "channels": r.channels, "enabled": r.enabled}
        for f in ("lead_days", "channels", "roles", "enabled"):
            if f in request.data:
                setattr(r, f, request.data[f])
        r.save()
        audit(request, "修改", "reminder_rule", code, before_after=before)  # 规则变更即时生效并留痕
        return Response({"code": r.code, "lead_days": r.lead_days, "channels": r.channels, "enabled": r.enabled})


class RemindersView(APIView):
    mp_allowed = True

    def get(self, request):
        qs = Reminder.objects.order_by("-fire_date", "-id")
        if request.query_params.get("read") in ("true", "false"):
            qs = qs.filter(read=request.query_params["read"] == "true")
        resp = paginate(request, qs, lambda x: {"id": x.id, "category": x.category, "title": x.title,
                                                "ref_type": x.ref_type, "ref_id": x.ref_id, "read": x.read,
                                                "fire_date": d(x.fire_date)})
        resp["unread"] = Reminder.objects.filter(read=False).count()
        return Response(resp)


class ReminderReadView(APIView):
    mp_allowed = True  # 小程序仅有的两个标记写接口之一

    def post(self, request, rid):
        Reminder.objects.filter(pk=rid).update(read=True)
        return Response(status=204)


class ReminderReadAllView(APIView):
    mp_allowed = True  # 小程序仅有的两个标记写接口之二

    def post(self, request):
        Reminder.objects.filter(read=False).update(read=True)
        return Response(status=204)


def run_scan(today=None):
    """每日 08:00 扫描：命中规则 → 生成消息；同规则/对象/日期已存在则跳过（已读不重复推送）。"""
    _ensure_rules()
    today = today or timezone.localdate()
    created = 0
    new_ids = []
    rules = {r.code: r for r in ReminderRule.objects.filter(enabled=True)}

    def emit(code, cat, ref_type, ref_id, title):
        nonlocal created
        obj, new = Reminder.objects.get_or_create(rule_code=code, ref_type=ref_type, ref_id=ref_id, fire_date=today,
                                                  defaults={"category": cat, "title": title})
        if new:
            created += 1
            new_ids.append(obj.id)

    if r := rules.get("CONTRACT_EXPIRY"):
        for c in Contract.objects.filter(lc__in=["leasing", "amended"]).select_related("tenant"):
            for n_ in rem.due_today(today, c.end_date, r.lead_days):
                emit("CONTRACT_EXPIRY", "到期", "contract", c.contract_no, f"{c.tenant.name} 合同 {c.contract_no} 到期 T−{n_}")
    if r := rules.get("RENT_DUE"):
        for b in Receivable.objects.filter(void=False).select_related("contract__tenant"):
            if b.received < b.amount:
                for n_ in rem.due_today(today, b.due_date, r.lead_days):
                    emit("RENT_DUE", "应付", "bill", b.bill_no, f"{b.contract.tenant.name} 第{b.seq}期租金应付 T−{n_}")
    if r := rules.get("OVERDUE"):
        for b in Receivable.objects.filter(void=False, due_date__lt=today).select_related("contract__tenant"):
            if b.received < b.amount:
                od = (today - b.due_date).days - b.grace_days
                # 补跑：错过精确节点日（停机 / 新导入 / 迟核销）也要提醒——取已到达的最高节点，每个节点只发一次
                reached = [m for m in r.lead_days if m <= od]
                if reached:
                    key = f"{b.bill_no}#{max(reached)}"
                    if not Reminder.objects.filter(rule_code="OVERDUE", ref_type="bill", ref_id=key).exists():
                        emit("OVERDUE", "逾期", "bill", key, f"{b.contract.tenant.name} 逾期 {od} 日 → {rem.dunning_level(od)}")
    chg.apply_due_changes(today)  # 已批准且生效日已到的变更自动生效
    if new_ids:
        try:
            from apps.accounts import wecom_notify  # 延迟导入，避免与 accounts 形成模块环
            stats = wecom_notify.push(new_ids)
            if stats.get("sent") or stats.get("failed"):
                log.info("企微提醒推送: sent=%s failed=%s", stats["sent"], stats["failed"])
        except Exception:  # 推送故障不影响站内提醒与变更生效
            log.exception("企业微信提醒推送失败")
    return created


class ReminderScanView(APIView):
    perm_map = {"POST": "reminder.rule_manage"}

    def post(self, request):
        return Response({"created": run_scan()})


# ───────────────────────── 文档（Mongo） ─────────────────────────
class DocumentsView(APIView):
    perm_map = {"GET": "contract.view", "POST": "contract.create"}
    MAX = 15 * 1024 * 1024

    ALLOWED_MIME = ("application/pdf", "image/png", "image/jpeg")

    def get(self, request, cid):
        c = get_contract(cid)
        return Response({"items": [{"doc_id": x.doc_id, "name": x.name, "doc_type": x.doc_type, "version": x.version,
                                    "signed_flag": x.signed_flag, "size": x.size, "sha256": x.file_hash,
                                    "cloud_path": x.cloud_path,
                                    "upload_at": timezone.localtime(x.upload_at).strftime("%Y-%m-%d")} for x in c.documents.all()]})

    @transaction.atomic
    def post(self, request, cid):
        """本地文档库上传：multipart file 写入 MongoDB，MySQL 只存元数据与 SHA-256。"""
        c = get_contract(cid)
        signed = str(request.data.get("signed_flag", "")).lower() == "true"
        if signed and c.documents.filter(signed_flag=True).exists():
            raise Conflict("签署版唯一，不可覆盖")

        f = request.FILES.get("file")
        if not f:
            raise Invalid("缺少文件")
        if f.size > self.MAX:
            raise Invalid("文件超过 15MB 上限")
        if f.content_type not in self.ALLOWED_MIME:
            raise Invalid("仅支持 PDF / PNG / JPG")
        stored = docstore.put(f.read(), f.name, f.content_type)
        doc = Document.objects.create(
            doc_id=f"D-{c.contract_no}-{c.documents.count() + 1:02d}", contract=c, name=f.name,
            doc_type=request.data.get("doc_type", "主合同"), mime=f.content_type, size=stored["size"],
            signed_flag=signed, file_hash=stored["sha256"], mongo_ref=stored["ref"], upload_by=request.user.name)
        audit(request, "新建", "document", doc.doc_id, before_after={"sha256": doc.file_hash})
        return Response({"doc_id": doc.doc_id, "sha256": doc.file_hash}, status=201)


class DocumentFileView(APIView):
    """下载本地文档库中的合同附件；历史云端文件不提供下载。"""
    perm_map = {"GET": "contract.view"}

    def get(self, request, cid, doc_id):
        c = get_contract(cid)
        doc = c.documents.filter(doc_id=doc_id).first()
        if not doc:
            raise Invalid("附件不存在")
        if doc.cloud_path or doc.mongo_ref == "cloud":
            raise Invalid("该附件为历史云端文件，本地不可下载")
        stored = docstore.get(doc.mongo_ref)
        if not stored:
            raise Invalid("附件内容丢失")
        res = HttpResponse(stored["data"], content_type=doc.mime or stored.get("mime") or "application/octet-stream")
        res["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(doc.name, safe='')}"
        return res


# ───────────────────────── 导出 / 小程序 ─────────────────────────
class LedgerExportView(APIView):
    perm_map = {"GET": "receivable.manage"}
    throttle_scope = "export"

    def get(self, request):
        import io

        import openpyxl
        from django.http import HttpResponse

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["账单号", "合同号", "承租人", "合作主体", "统一社会信用代码", "收款账号", "税率（开票信息）",
                   "起", "止", "应付日", "应收（不含税）", "已收（不含税）", "未收（不含税）"])
        qs = Receivable.objects.filter(void=False).select_related("contract__tenant")
        if request.query_params.get("year"):
            qs = qs.filter(due_date__year=int(request.query_params["year"]))
        if request.query_params.get("entity_name"):
            qs = qs.filter(entity_name=request.query_params["entity_name"])
        if request.query_params.get("account_tail"):
            qs = qs.filter(account_tail=request.query_params["account_tail"])
        if request.query_params.get("cat"):
            qs = qs.filter(cat=request.query_params["cat"])
        for r in qs.order_by("due_date", "bill_no"):
            ws.append([r.bill_no, r.contract.contract_no, r.contract.tenant.name,
                       r.entity_name, r.entity_credit_code,
                       mask_account(r.account_tail),
                       f"{float(r.tax_point * 100):.2f}%",
                       str(r.period_from), str(r.period_to),
                       str(r.due_date), float(r.amount), float(r.received), float(r.amount - r.received)])
        audit(request, "导出", "ledger", request.query_params.get("year", "all"), note=f"导出 {qs.count()} 行")
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="ledger.xlsx"'
        return resp


class MpHomeView(APIView):
    perm_map = {"GET": "contract.view"}
    mp_allowed = True

    def get(self, request):
        cs = Contract.objects.filter(lc__in=["leasing", "amended"])
        month = timezone.localdate().replace(day=1)
        rec = Receivable.objects.filter(void=False, due_date__gte=month, due_date__lt=(month + timedelta(days=32)).replace(day=1))
        return Response({
            "todos": [{"id": r.id, "category": r.category, "title": r.title} for r in Reminder.objects.filter(read=False)[:5]],
            "summary": {"active_contracts": cs.count(), "leased_area": n(sum((c.area for c in cs), D(0))),
                        "month_amount": n(sum((r.amount for r in rec), D(0))),
                        "month_outstanding": n(sum((r.amount - r.received for r in rec), D(0)))}})


class MpContractsView(APIView):
    perm_map = {"GET": "contract.view"}
    mp_allowed = True

    def get(self, request):
        qs = Contract.objects.select_related("tenant", "tenant__source_agent", "agent").order_by("-id")
        if request.query_params.get("keyword"):
            qs = qs.filter(Q(contract_no__icontains=request.query_params["keyword"]) | Q(tenant__name__icontains=request.query_params["keyword"]))
        # 小程序仅需列表字段；不输出让利率 / NER（商业敏感：优惠明细只对内部角色的 Web 端开放）
        def m(c):
            x = contract_item(c)
            x.pop("ner", None)
            x.pop("concession_rate", None)
            return x
        return Response(paginate(request, qs, m))


class MpContractDetailView(APIView):
    perm_map = {"GET": "contract.view"}
    mp_allowed = True

    def get(self, request, cid):
        c = get_contract(cid)
        item = contract_item(c)
        item.pop("ner", None)
        item.pop("concession_rate", None)
        recs = [{k: v for k, v in receivable_item(r).items() if k in
                 ("bill_no", "period_from", "period_to", "due_date", "amount", "received", "outstanding", "bill_status", "overdue_days")}
                for r in c.receivables.filter(void=False).order_by("seq")]
        return Response({"contract": item, "records": recs})


# ───────────────────────── 审批（P1：系统管理员代审批） ─────────────────────────
class ApprovalsView(APIView):
    perm_map = {"POST": "approval.execute", "GET": "contract.view"}

    def get(self, request):
        from apps.core.models import AuditLog

        qs = AuditLog.objects.filter(action="审批")
        if request.query_params.get("ref_id"):
            qs = qs.filter(ref_id=request.query_params["ref_id"])
        return Response(paginate(request, qs, lambda a: {"log_id": a.log_id, "ref_type": a.ref_type, "ref_id": a.ref_id,
                                                         "action": a.note, "actor": a.actor,
                                                         "acted_at": timezone.localtime(a.acted_at).strftime("%Y-%m-%d %H:%M")}))

    @transaction.atomic
    def post(self, request):
        b = request.data
        if b.get("action") not in ("approve", "reject"):
            raise Invalid("action 须为 approve / reject")
        if b.get("ref_type") != "change":
            raise Invalid("当前仅支持对变更单审批")
        ch = Change.objects.select_for_update().filter(no=b.get("ref_id")).first()
        if not ch:
            raise ApiError("NOT_FOUND", "变更单不存在", 404)
        if ch.created_by == request.user.name:
            raise ApiError("FORBIDDEN", "申请人不得审批自己的变更", 403)  # 职责分离
        if ch.status != "draft":
            raise Illegal(f"变更单当前为「{ch.status}」，仅草稿可审批")
        summary = None
        if b["action"] == "approve":
            if not ch.doc_ref:
                raise Conflict("缺补充协议编号，变更不得生效")
            ch.status, ch.approved_by = "approved", request.user.name
            ch.save()
            if ch.effective_at is None or ch.effective_at <= timezone.localdate():
                summary = chg.apply_change(ch, request.user.name)  # 失败（冲突）会回滚整个审批
        else:
            ch.status = "rejected"
            ch.save()
        audit(request, "审批", "change", ch.no, note=b["action"], basis_ref=ch.doc_ref,
              before_after=ch.before_after if ch.status == "effective" else None)
        return Response({"no": ch.no, "status": ch.status, "summary": summary})


# ───────────────────────── 免租处理方式（基础数据） ─────────────────────────
class FreeModesView(APIView):
    """免租处理方式字典：算法内置并按 code 绑定，管理员只维护名称 / 说明 / 排序 / 启停。"""
    perm_map = {"GET": "master.manage", "PUT": "master.manage"}

    def get(self, request):
        return Response({"items": [{
            "id": x.id, "code": x.code, "label": x.label, "algorithm": x.algorithm,
            "description": x.description, "is_active": x.is_active, "sort_order": x.sort_order,
        } for x in FreeModeDict.objects.all().order_by("sort_order", "code")]})

    @transaction.atomic
    def put(self, request):
        b = request.data
        item = FreeModeDict.objects.filter(pk=int(b.get("id") or 0)).first()
        if not item:
            raise ApiError("NOT_FOUND", "免租处理方式不存在", 404)
        before = {"label": item.label, "description": item.description,
                  "is_active": item.is_active, "sort_order": item.sort_order}
        if "label" in b:
            label = str(b["label"]).strip()
            if not label:
                raise Invalid("名称不可为空")
            item.label = label[:32]
        if "description" in b:
            item.description = str(b["description"]).strip()[:200]
        if "is_active" in b:
            item.is_active = bool(b["is_active"])
        if "sort_order" in b:
            item.sort_order = _bound_int(b["sort_order"], "排序", 0, 999, item.sort_order)
        item.save()
        audit(request, "修改", "free_mode", item.code, before_after={"before": before, "after": {
            "label": item.label, "description": item.description,
            "is_active": item.is_active, "sort_order": item.sort_order}},
            note=b.get("reason") or f"免租处理方式 {item.code} 已更新（算法 {item.algorithm} 内置不可改）")
        return Response({"id": item.id, "code": item.code, "label": item.label, "algorithm": item.algorithm,
                         "description": item.description, "is_active": item.is_active, "sort_order": item.sort_order})


# ───────────────────────── 付款方式（基础数据） ─────────────────────────
def _bound_int(value, field, lo, hi, default):
    try:
        n = int(value if value is not None else default)
    except (TypeError, ValueError):
        raise Invalid(f"{field} 须为整数") from None
    if not lo <= n <= hi:
        raise Invalid(f"{field} 范围 {lo}–{hi}")
    return n


def _pay_terms_code(code, deposit_months, cycle_months):
    """编码须与押付月数一致，否则收款计划切期与押金计算会错位。"""
    code = str(code or "").strip()
    try:
        parsed = parse_pay_terms(code)
    except (ValueError, KeyError):
        raise Invalid("付款方式编码须为「押一付一」格式，如押三付三") from None
    if parsed != (deposit_months, cycle_months):
        raise Invalid("编码与押金月数 / 付款周期月数不一致")
    return code


class PayTermsDictView(APIView):
    """付款方式：基础数据维护；新增 / 编辑 / 停用，前端不提供删除。"""
    perm_map = {"GET": "master.manage", "POST": "master.manage", "PUT": "master.manage", "DELETE": "master.manage"}

    def get(self, request):
        items = list(PayTermsDict.objects.all().order_by("sort_order", "code").values(
            "id", "code", "deposit_months", "cycle_months", "description", "is_active", "sort_order"
        ))
        return Response({"items": items})

    @transaction.atomic
    def post(self, request):
        b = request.data
        dep = _bound_int(b.get("deposit_months"), "押金月数", 0, 6, 1)
        cyc = _bound_int(b.get("cycle_months"), "付款周期月数", 1, 12, 1)
        code = _pay_terms_code(b.get("code"), dep, cyc)
        if PayTermsDict.objects.filter(code=code).exists():
            raise Invalid("该付款方式已存在")
        item = PayTermsDict.objects.create(
            code=code, deposit_months=dep, cycle_months=cyc,
            description=str(b.get("description", "")).strip()[:100],
            is_active=bool(b.get("is_active", True)),
            sort_order=_bound_int(b.get("sort_order"), "排序", 0, 999, 0),
            created_by=request.user.name,
        )
        audit(request, "新建", "pay_terms", code,
              before_after={"after": {"code": code, "deposit_months": dep, "cycle_months": cyc, "is_active": item.is_active}},
              note=b.get("reason") or f"付款方式 {code}：押{dep}付{cyc}")
        return Response({"id": item.id, "code": item.code}, status=201)

    @transaction.atomic
    def put(self, request):
        b = request.data
        item = PayTermsDict.objects.filter(pk=int(b.get("id") or 0)).first()
        if not item:
            raise ApiError("NOT_FOUND", "付款方式不存在", 404)
        before = {"code": item.code, "deposit_months": item.deposit_months, "cycle_months": item.cycle_months, "is_active": item.is_active}
        dep = _bound_int(b.get("deposit_months", item.deposit_months), "押金月数", 0, 6, item.deposit_months)
        cyc = _bound_int(b.get("cycle_months", item.cycle_months), "付款周期月数", 1, 12, item.cycle_months)
        code = _pay_terms_code(b.get("code", item.code), dep, cyc)
        if code != item.code and PayTermsDict.objects.filter(code=code).exists():
            raise Invalid("该付款方式已存在")
        item.code, item.deposit_months, item.cycle_months = code, dep, cyc
        if "description" in b:
            item.description = str(b["description"]).strip()[:100]
        if "is_active" in b:
            item.is_active = bool(b["is_active"])
        if "sort_order" in b:
            item.sort_order = _bound_int(b["sort_order"], "排序", 0, 999, item.sort_order)
        item.save()
        audit(request, "修改", "pay_terms", code,
              before_after={"before": before, "after": {"code": code, "deposit_months": dep, "cycle_months": cyc, "is_active": item.is_active}},
              note=b.get("reason") or f"付款方式 {code} 已更新")
        return Response({"id": item.id, "code": item.code})

    @transaction.atomic
    def delete(self, request):
        item = PayTermsDict.objects.filter(pk=int(request.data.get("id") or 0)).first()
        if not item:
            raise ApiError("NOT_FOUND", "付款方式不存在", 404)
        code = item.code
        item.delete()
        audit(request, "删除", "pay_terms", code, note=f"付款方式 {code} 已删除")
        return Response(status=204)
