"""变更单（补充协议）：创建校验、生效应用、收款计划逐期编辑。
原则：变更只新增、不覆盖历史；合同 = 首签 + 全部已生效变更；无补充协议编号不得生效；申请人不得审批自己的变更。
已核销（received > 0）的期次永不被改写——变更只影响未核销的未来期次，冲突则整笔变更拒绝。"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from apps.core.errors import Conflict, Invalid
from domain.money import D, q2, q4
from domain.plan_engine import (daily_rates, parse_pay_terms, period_amount, periods_between,
                                 periods_with_zero_free, plan_total)
from domain.rent_engine import add_months

from .billing import create_tax_bill, rent_bill_no, sync_tax_bill, void_tax_bills
from .constants import CATS
from .models import Change, Contract, ContractUnit, Receivable, Tenant

TYPES = ("租金", "租期", "付款", "用途", "面积", "主体")
ACTIVE_LC = ("leasing", "amended")


def _num(v, field, lo=None, hi=None) -> Decimal:
    try:
        x = D(str(v))
    except (InvalidOperation, ValueError):
        raise Invalid(f"{field} 须为数字") from None
    if lo is not None and x < lo:
        raise Invalid(f"{field} 不得小于 {lo}")
    if hi is not None and x > hi:
        raise Invalid(f"{field} 不得大于 {hi}")
    return x


def _date(v, field) -> date:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise Invalid(f"{field} 日期格式须为 YYYY-MM-DD") from None


def next_change_no() -> str:
    y = timezone.now().year
    return f"CH-{y}-{Change.objects.filter(no__startswith=f'CH-{y}-').count() + 1:03d}"


def build_before_after(c: Contract, type_: str, after: dict, effective_at: date | None) -> dict:
    """校验并生成「前后对照」；不合法抛 Invalid。"""
    if type_ not in TYPES:
        raise Invalid(f"变更类型须为：{'、'.join(TYPES)}")
    if c.lc not in ACTIVE_LC:
        raise Invalid("仅在租（含已变更）合同可发起变更；草稿 / 待签约请直接编辑，退租中请走退租流程")
    after = after or {}
    ba: dict = {}
    if type_ in ("租金", "付款", "面积") and effective_at is None:
        raise Invalid("该类变更须填写生效日", [{"field": "effective_at", "reason": "必填"}])
    # 租期口径已改为「生效日 ~ 到期日」（含免租期），变更生效日下限同步取生效日
    floor = c.effective_date or c.rent_start
    if effective_at and not (floor <= effective_at <= c.end_date):
        raise Invalid("生效日须在合同租期内", [{"field": "effective_at", "reason": f"{floor} ~ {c.end_date}"}])
    if type_ == "租金":
        rent = _num(after.get("monthly_rent"), "新月租金", D("0.01"))
        price = q4(rent * 12 / 365 / c.area)
        ba["monthly_rent"] = {"before": float(c.monthly_rent), "after": float(rent)}
        ba["price_day"] = {"before": float(c.price_day), "after": float(price)}
        if after.get("escalation_rate") not in (None, ""):
            esc = _num(after["escalation_rate"], "递增率", D(0), D(1))
            ba["escalation_rate"] = {"before": float(c.escalation_rate), "after": float(esc)}
    elif type_ == "租期":
        new_end = _date(after.get("end_date"), "新到期日")
        if new_end <= c.rent_start:
            raise Invalid("新到期日须晚于起租日")
        if new_end == c.end_date:
            raise Invalid("新到期日与现有到期日相同")
        if new_end < c.end_date:
            paid_after = Receivable.objects.filter(contract=c, void=False, received__gt=0, period_to__gt=new_end).exists()
            if paid_after:
                raise Conflict("新到期日之后（含跨越新到期日的期次）已有核销，不能缩短租期")
        ba["end_date"] = {"before": c.end_date.isoformat(), "after": new_end.isoformat()}
    elif type_ == "付款":
        terms = str(after.get("pay_terms") or "").strip()
        try:
            parse_pay_terms(terms)
        except ValueError as e:
            raise Invalid(str(e)) from None
        if terms == c.pay_terms:
            raise Invalid("新付款方式与现有相同")
        ba["pay_terms"] = {"before": c.pay_terms, "after": terms}
    elif type_ == "面积":
        area = _num(after.get("area"), "新面积", D("0.01"))
        if area == c.area:
            raise Invalid("新面积与现有相同")
        primary = _primary_unit(c)
        if primary is not None and primary.rent_area + (area - c.area) <= 0:
            raise Invalid("面积减少量超过主房号的计租面积，请先退租 / 拆分相关房号")
        ba["area"] = {"before": float(c.area), "after": float(area)}
        ba["monthly_rent"] = {"before": float(c.monthly_rent), "after": float(q2(c.price_day * area * 365 / 12))}
    elif type_ == "主体":
        t = Tenant.objects.filter(tenant_id=str(after.get("tenant_id") or "")).first()
        if not t:
            raise Invalid("请选择变更后的承租人", [{"field": "tenant_id", "reason": "不存在"}])
        if t.pk == c.tenant_id:
            raise Invalid("新承租人与现承租人相同")
        if t.blacklist_flag:
            raise Conflict("新承租人在黑名单中，不能作为合同主体")
        ba["tenant"] = {"before": c.tenant.name, "after": t.name}
        ba["tenant_id"] = {"before": c.tenant.tenant_id, "after": t.tenant_id}
    else:  # 用途 / 其他：仅记录说明，不改计费字段
        text = str(after.get("remark") or "").strip()
        if not text:
            raise Invalid("请填写变更后的备注 / 用途说明")
        ba["remark"] = {"before": c.remark, "after": text[:300]}
    return ba


def _primary_unit(c: Contract):
    us = list(c.units.filter(end_date__isnull=True).order_by("-is_primary", "id"))
    return us[0] if us else None


def _sum_plan(c: Contract):
    c.plan_total = plan_total([{"amount": r.amount} for r in c.receivables.filter(void=False)])
    c.save(update_fields=["plan_total"])


def _compose(area, old_rates, new_rates, eff: date, pf: date, pt: date, new_area=None) -> Decimal:
    """生效日前按旧日租金（旧面积）、生效日起按新日租金（新面积）。"""
    amt = D(0)
    if pf < eff:
        amt += period_amount(area, old_rates, pf, min(pt, eff - timedelta(days=1)))
    if pt >= eff:
        amt += period_amount(area if new_area is None else new_area, new_rates, max(pf, eff), pt)
    return q2(amt)


@transaction.atomic
def apply_change(ch: Change, actor: str) -> dict:
    """把一张已批准的变更落到合同与收款计划上（原子）。返回影响摘要。"""
    c = Contract.objects.select_for_update().get(pk=ch.contract_id)
    if c.lc not in ACTIVE_LC:
        raise Conflict(f"合同当前为「{c.lc}」，变更无法生效")
    ba, eff = ch.before_after, ch.effective_at
    bills = list(c.receivables.select_for_update().filter(void=False).order_by("seq"))
    rent_bills = [b for b in bills if b.cat == "房租"]
    summary: dict = {"repriced": 0, "voided": 0, "added": 0}
    _, cycle = parse_pay_terms(c.pay_terms)
    rate_start = c.effective_date or c.rent_start
    old_rates = daily_rates(c.price_day, rate_start, c.end_date, c.escalation_rate, c.escalation_cap, c.escalation_base)

    if ch.type == "租金":
        new_price = D(str(ba["price_day"]["after"]))
        esc = D(str(ba["escalation_rate"]["after"])) if "escalation_rate" in ba else c.escalation_rate
        new_rates = daily_rates(new_price, eff, c.end_date, esc, None, c.escalation_base)
        for b in rent_bills:
            if b.period_to < eff:
                continue
            if b.received > 0:
                summary.setdefault("skipped_paid", []).append(b.bill_no)  # 已核销期次不改
                continue
            b.amount = _compose(c.area, old_rates, new_rates, eff, b.period_from, b.period_to)
            b.save(update_fields=["amount"])
            sync_tax_bill(b)
            summary["repriced"] += 1
        c.monthly_rent, c.price_day, c.escalation_rate = D(str(ba["monthly_rent"]["after"])), new_price, esc
        c.ner = c.concession_rate = None  # 优惠口径随租金变化，须重新测算
    elif ch.type == "面积":
        new_area = D(str(ba["area"]["after"]))
        for b in rent_bills:
            if b.period_to < eff:
                continue
            if b.received > 0:
                summary.setdefault("skipped_paid", []).append(b.bill_no)
                continue
            b.amount = _compose(c.area, old_rates, old_rates, eff, b.period_from, b.period_to, new_area)
            b.save(update_fields=["amount"])
            sync_tax_bill(b)
            summary["repriced"] += 1
        pu = _primary_unit(c)
        if pu is not None:
            pu.rent_area = pu.rent_area + (new_area - c.area)
            if pu.rent_area <= 0:
                raise Conflict("面积减少量超过主房号的计租面积")
            pu.save(update_fields=["rent_area"])
        c.area, c.monthly_rent = new_area, D(str(ba["monthly_rent"]["after"]))
        c.ner = c.concession_rate = None
    elif ch.type == "主体":
        c.tenant = Tenant.objects.get(tenant_id=ba["tenant_id"]["after"])
    elif ch.type == "租期":
        new_end = date.fromisoformat(ba["end_date"]["after"])
        rates = daily_rates(c.price_day, rate_start, new_end, c.escalation_rate, c.escalation_cap, c.escalation_base)
        if new_end > c.end_date:
            last = max((b.period_to for b in rent_bills), default=c.rent_start - timedelta(days=1))
            if last < new_end:
                seq0 = (max((b.seq for b in bills), default=0)) + 1
                for p in periods_between(c.area, rates, last + timedelta(days=1), new_end, cycle, seq0):
                    rent = Receivable.objects.create(
                        bill_no=rent_bill_no(c.id, p["period_from"], p["seq"]), contract=c, seq=p["seq"],
                        period_from=p["period_from"], period_to=p["period_to"], due_date=p["due_date"],
                        amount=p["amount"], tax_point=c.tax_point, account_tail=c.account_tail,
                        entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
                    create_tax_bill(rent)
                    summary["added"] += 1
        else:
            for b in rent_bills:
                if b.period_from > new_end:
                    if b.received > 0:
                        raise Conflict(f"期次 {b.bill_no} 已有核销，不能缩短租期")
                    void_tax_bills(b)
                    b.void = True
                    b.save(update_fields=["void"])
                    summary["voided"] += 1
                elif b.period_to > new_end:
                    if b.received > 0:
                        raise Conflict(f"期次 {b.bill_no} 已有核销，不能截断")
                    b.period_to = new_end
                    b.amount = q2(period_amount(c.area, rates, b.period_from, new_end))
                    b.save(update_fields=["period_to", "amount"])
                    sync_tax_bill(b)
                    summary["repriced"] += 1
        c.end_date = new_end
    elif ch.type == "付款":
        terms = ba["pay_terms"]["after"]
        _, new_cycle = parse_pay_terms(terms)
        tail = [b for b in rent_bills if b.period_from >= eff]
        if any(b.received > 0 for b in tail):
            raise Conflict("生效日之后已有核销，无法重排付款方式")
        keep = [b for b in rent_bills if b.period_from < eff]
        for b in tail:
            void_tax_bills(b)
            b.void = True
            b.save(update_fields=["void"])
            summary["voided"] += 1
        start = (max((b.period_to for b in keep), default=c.rent_start - timedelta(days=1))) + timedelta(days=1)
        seq0 = (max((b.seq for b in bills), default=0)) + 1
        for p in periods_with_zero_free(c.area, old_rates, start, c.end_date, new_cycle,
                                        c.free_start, c.free_end, seq0):
            rent = Receivable.objects.create(
                bill_no=rent_bill_no(c.id, p["period_from"], p["seq"]), contract=c, seq=p["seq"],
                period_from=p["period_from"], period_to=p["period_to"], due_date=p["due_date"],
                amount=p["amount"], tax_point=c.tax_point, account_tail=c.account_tail,
                entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
            create_tax_bill(rent)
            summary["added"] += 1
        c.pay_terms = terms
    else:
        c.remark = ba["remark"]["after"]
    c.save()
    _sum_plan(c)
    ch.status = "effective"
    ch.save(update_fields=["status"])
    return summary


def apply_due_changes(today: date | None = None, actor: str = "系统") -> list[str]:
    """已批准且生效日已到的变更自动生效（由每日扫描调用，也可手动触发）。"""
    today = today or timezone.localdate()
    done = []
    for ch in Change.objects.filter(status="approved", effective_at__lte=today).order_by("id"):
        try:
            apply_change(ch, actor)
            done.append(ch.no)
        except Conflict:
            continue  # 冲突的留在 approved，待人工处理
    return done


def edit_bill(b: Receivable, body: dict) -> dict:
    """未核销期次的逐期编辑：应付日 / 金额 / 宽限天数 / 收款科目。返回前后值。
    scope='this' - 仅修改当前期次（默认）
    scope='subsequent' - 修改当前期次及后续所有帐期
    """
    if b.void:
        raise Conflict("该期已作废")
    if b.received > 0:
        raise Conflict("该期已有核销，已核销期次锁定，不可编辑")

    contract = b.contract
    scope = body.get("scope", "this")
    before, after = {}, {}
    cascade_count = 0
    cascade_errors = []

    # Get payment cycle from contract pay_terms (defaults to 1 month if not found)
    try:
        _, cycle = parse_pay_terms(contract.pay_terms or "押一付一")
    except ValueError:
        cycle = 1

    if "due_date" in body:
        nd = _date(body["due_date"], "应付日")
        before["due_date"], after["due_date"] = b.due_date.isoformat(), nd.isoformat()
        b.due_date = nd

        # Cascade: update subsequent bills' due dates based on cycle
        if scope == "subsequent":
            subsequent = Receivable.objects.filter(
                contract=contract, void=False, seq__gt=b.seq
            ).order_by("seq")
            cur = nd
            for r in subsequent:
                if r.received > 0:
                    # Skip bills that have been received
                    continue
                try:
                    cur = add_months(cur, cycle)
                    r.due_date = cur
                    r.save(update_fields=["due_date"])
                    if r.cat == "房租":
                        sync_tax_bill(r)
                    cascade_count += 1
                except Exception as e:
                    cascade_errors.append({"seq": r.seq, "bill_no": r.bill_no, "error": str(e)})

    if "amount" in body:
        amt = q2(_num(body["amount"], "应收金额", D("0.01")))
        before["amount"], after["amount"] = float(b.amount), float(amt)
        b.amount = amt

    if "cat" in body:
        cat = str(body["cat"] or "").strip()
        if cat not in CATS:
            raise Invalid(f"收款科目须为：{' / '.join(CATS)}")
        before["cat"], after["cat"] = b.cat, cat
        b.cat = cat

    if "grace_days" in body:
        g = int(_num(body["grace_days"], "宽限天数", D(0), D(60)))
        before["grace_days"], after["grace_days"] = b.grace_days, g
        b.grace_days = g

        # Cascade: update subsequent bills' grace_days if scope is subsequent
        if scope == "subsequent":
            try:
                updated = Receivable.objects.filter(
                    contract=contract, void=False, seq__gt=b.seq, received=0
                ).update(grace_days=g)
                # Only count grace_days updates if due_date wasn't already counted
                if "due_date" not in body:
                    cascade_count = updated
            except Exception as e:
                # If bulk update fails, try to record error for affected bills
                subsequent = Receivable.objects.filter(
                    contract=contract, void=False, seq__gt=b.seq, received=0
                )
                for r in subsequent:
                    cascade_errors.append({"seq": r.seq, "bill_no": r.bill_no, "error": str(e)})
            for r in Receivable.objects.filter(contract=contract, void=False, seq__gt=b.seq,
                                               received=0, cat="房租"):
                sync_tax_bill(r)

    if not after:
        raise Invalid("没有要修改的字段（应付日 / 金额 / 宽限天数 / 收款科目）")

    b.save()
    if b.cat == "房租":
        sync_tax_bill(b)
    elif "cat" in body and before.get("cat") == "房租":
        void_tax_bills(b)
    return {
        "before": before,
        "after": after,
        "scope": scope,
        "cascade_count": cascade_count,
        "cascade_errors": cascade_errors,
    }


def retry_cascade_edit(b: Receivable, failed_bills: list[dict]) -> dict:
    """重试级联更新失败的期次。"""
    contract = b.contract
    scope = "subsequent"
    cascade_count = 0
    still_failed = []

    # Get payment cycle
    try:
        _, cycle = parse_pay_terms(contract.pay_terms or "押一付一")
    except ValueError:
        cycle = 1

    # Build seq to bill mapping for quick lookup
    failed_seqs = {f["seq"] for f in failed_bills}

    # Get current bill's due_date as base
    cur = b.due_date

    # Process only the failed bills in order
    subsequent = Receivable.objects.filter(
        contract=contract, void=False, seq__in=failed_seqs
    ).order_by("seq")

    for r in subsequent:
        if r.received > 0:
            continue
        try:
            cur = add_months(cur, cycle)
            r.due_date = cur
            r.save(update_fields=["due_date"])
            if r.cat == "房租":
                sync_tax_bill(r)
            cascade_count += 1
        except Exception as e:
            still_failed.append({"seq": r.seq, "bill_no": r.bill_no, "error": str(e)})

    return {
        "scope": scope,
        "cascade_count": cascade_count,
        "cascade_errors": still_failed,
        "retry_count": len(failed_bills) - len(still_failed),
    }
