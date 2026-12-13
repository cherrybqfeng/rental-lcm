"""收款计划生成：按 pay_terms（押 X 付 Y）切期，逐期金额 = Σ 当期各租赁年日租金 × 面积 × 天数。

规则：计划从「生效日」起，覆盖免租期；免租期可选「金额为 0」或「折让摊到各期」；
      应付日 = 每期首月 5 日；金额合计须等于 plan_total。
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from .money import D, q2, q4
from .rent_engine import add_months, lease_years

_CN = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def parse_pay_terms(s: str) -> tuple[int, int]:
    """'押三付三' -> (3, 3)；'押二付一' -> (2, 1)；支持阿拉伯数字。返回 (押金月数, 付款周期月数)。"""
    m = re.fullmatch(r"押(\S)付(\S)", s.strip())
    if not m:
        raise ValueError(f"无法识别的付款方式：{s}")

    def num(c):
        return int(c) if c.isdigit() else _CN[c]

    dep, cyc = num(m.group(1)), num(m.group(2))
    if cyc <= 0:
        raise ValueError("付款周期须 > 0")
    return dep, cyc


def daily_rates(price, start: date, end: date, escalation=0, cap=None, base="上一年度租金"):
    """[(年起, 年止, 日租金)]，与租金引擎同口径。"""
    P0, esc, daily, out = q4(price), D(str(escalation or 0)), q4(price), []
    d = D(price) if not isinstance(price, Decimal) else price
    cur = d
    for i, (ys, ye, _) in enumerate(lease_years(start, end)):
        if i > 0:
            cur = P0 * (1 + esc * i) if base == "首年租金" else cur * (1 + esc)
            if cap is not None:
                cur = min(cur, P0 * (1 + D(str(cap))))
        out.append((ys, ye, cur))
    return out


def period_amount(area, rates, pf: date, pt: date) -> Decimal:
    total = D(0)
    for ys, ye, daily in rates:
        lo, hi = max(pf, ys), min(pt, ye)
        if lo <= hi:
            total += D(daily) * D(str(area)) * ((hi - lo).days + 1)
    return total


def generate_plan(area, price, rent_start: date, end_date: date, pay_terms: str,
                  escalation=0, cap=None, base="上一年度租金", start_date: date | None = None,
                  cycle_months: int | None = None, clamp_start: bool = True) -> list[dict]:
    """生成收款计划。默认从 rent_start 起；显式 start_date / cycle_months 覆盖默认值。
    clamp_start=False 时允许从早于 rent_start 的「生效日」起算（用于免租期处理模式）。
    """
    _, default_cycle = parse_pay_terms(pay_terms)
    cycle = cycle_months if cycle_months is not None else default_cycle
    start = start_date if start_date is not None else rent_start
    if clamp_start and start < rent_start:
        start = rent_start
    if start > end_date:
        return []
    rates = daily_rates(price, start, end_date, escalation, cap, base)
    return periods_between(area, rates, start, end_date, cycle)


def periods_between(area, rates, start: date, end_date: date, cycle: int, seq0: int = 1) -> list[dict]:
    """按给定日租金序列，从 start 起到 end_date 止，每 cycle 个月切一期。"""
    periods, cur, seq = [], start, seq0
    while cur <= end_date:
        nxt = add_months(cur, cycle) - timedelta(days=1)
        pt = min(nxt, end_date)
        periods.append({
            "seq": seq, "period_from": cur, "period_to": pt,
            "due_date": date(cur.year, cur.month, 5),
            "amount": q2(period_amount(area, rates, cur, pt)),
        })
        cur, seq = pt + timedelta(days=1), seq + 1
    return periods


def periods_with_zero_free(area, rates, start: date, end_date: date, cycle: int,
                           free_start: date | None, free_end: date | None, seq0: int = 1) -> list[dict]:
    """从 start 切期；免租期单独成期且金额为 0，期号顺延。"""
    base = periods_between(area, rates, start, end_date, cycle, seq0)
    if not (free_start and free_end and free_end >= free_start):
        return base
    out, seq = [], seq0
    for p in base:
        pieces = [(p["period_from"], p["period_to"])]
        split = []
        for a, b in pieces:
            if b < free_start or a > free_end:
                split.append((a, b))
            else:
                if a < free_start:
                    split.append((a, free_start - timedelta(days=1)))
                split.append((max(a, free_start), min(b, free_end)))
                if b > free_end:
                    split.append((free_end + timedelta(days=1), b))
        for a, b in split:
            if a > b:
                continue
            free_hit = free_start <= a <= free_end
            out.append({"seq": seq, "period_from": a, "period_to": b, "due_date": p["due_date"],
                        "amount": D(0) if free_hit else period_amount(area, rates, a, b)})
            seq += 1
    return [{**p, "amount": q2(p["amount"])} for p in out]


def spread_free_concession(periods: list[dict], free_amount: Decimal) -> list[dict]:
    """把免租折让按比例摊到各期，末期吸收四舍五入尾差。"""
    gross = plan_total(periods)
    if gross <= 0 or free_amount <= 0:
        return periods
    target = q2(gross - free_amount)
    factor = target / gross
    out, running = [], D(0)
    for i, p in enumerate(periods):
        amt = q2(target - running) if i == len(periods) - 1 else q2(D(p["amount"]) * factor)
        running += amt
        out.append({**p, "amount": amt})
    return out


def plan_total(periods) -> Decimal:
    return sum((p["amount"] for p in periods), D(0))
