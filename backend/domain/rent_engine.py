"""租金引擎（纯函数，无状态）。

四步算法（见 架构与设计 7.3）：
  ① 按租赁年切分，逐年日租金递增并封顶，gross = 日租金 × 面积 × 天数
  ② ΣR = Σ gross
  ③ C  = 逐条折让（先免后折；免租按当期递增后租金计）
  ④ NER = (ΣR − C) / (面积 × 总天数)；让利率 = C / ΣR；月租金 = P0 × 面积 × 365 / 12

注：架构文档公式写 rate=(P0−NER)/P0，但其验收锚点（13.1%）对应 C/ΣR，
    本实现以验收锚点为准（C/ΣR）。
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from .money import D, q2, q4

REVIEW_THRESHOLD = D("0.08")  # 让利率 > 8% 提示复核（不阻断）


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_years(d: date, n: int) -> date:
    return add_months(d, 12 * n)


def lease_years(start: date, end: date):
    """按租赁年（周年）切分：返回 [(年起, 年止, 天数)]，末年可为残段。"""
    if end < start:
        raise ValueError("到期日必须不早于起租日")
    out, cur = [], start
    while cur <= end:
        nxt = add_years(cur, 1) - timedelta(days=1)
        ye = min(nxt, end)
        out.append((cur, ye, (ye - cur).days + 1))
        cur = ye + timedelta(days=1)
    return out


@dataclass
class Concession:
    kind: str  # 免租 / 装修补贴 / 年付折扣 / 物业减免 / 押金减半 / 递增冻结
    months: int = 0  # 免租月数
    per_sqm: Decimal = D(0)  # 装修补贴 元/㎡
    pct: Decimal = D(0)  # 年付折扣：0.03 表示 97 折（减 3%）


@dataclass
class QuoteResult:
    list_price: Decimal
    monthly_rent: Decimal
    total_receivable: Decimal       # 租金 + 物业费（不含税，折让前）
    total_concession: Decimal       # 租金折让 + 物业费减免
    ner: Decimal                    # 净有效租金单价：仅租金口径，物业费不计入
    concession_rate: Decimal
    warn: str | None
    total_days: int
    yearly: list = field(default_factory=list)
    concession_items: list = field(default_factory=list)
    # 分项明细（全部不含税）
    rent_receivable: Decimal = D(0)
    rent_concession: Decimal = D(0)
    free_rent_amount: Decimal = D(0)
    free_rent_days: int = 0
    prop_monthly: Decimal = D(0)
    prop_receivable: Decimal = D(0)
    prop_concession: Decimal = D(0)
    prop_days: int = 0
    net_total: Decimal = D(0)


def calc_quote(
    area,
    list_price,
    start: date,
    end: date,
    escalation: Decimal | None = None,
    escalation_cap: Decimal | None = None,
    escalation_base: str = "上一年度租金",
    concessions: list[Concession] | None = None,
    prop_unit_price=None,           # 物业单价（元/㎡/月）
    prop_area=None,                 # 物业计算面积（㎡），缺省同计租面积
    prop_start: date | None = None,
    prop_end: date | None = None,
    free_start: date | None = None,  # 免租期起（来自向导「租期」步骤）
    free_end: date | None = None,
    free_prop: bool = False,         # 选中「物业减免」：免租期内同时免物业费
) -> QuoteResult:
    S, P0 = D(str(area)), q4(list_price)
    esc = D(str(escalation)) if escalation else D(0)
    years = lease_years(start, end)
    total_days = sum(y[2] for y in years)

    # ①② 逐年租金
    daily, gross_by_year, daily_by_year, rows = P0, [], [], []
    freeze = any(c.kind == "递增冻结" for c in (concessions or []))
    for i, (ys, ye, days) in enumerate(years):
        if i > 0 and not freeze:
            if escalation_base == "首年租金":
                daily = P0 * (1 + esc * i)
            else:
                daily = daily * (1 + esc)
            if escalation_cap is not None:
                daily = min(daily, P0 * (1 + D(str(escalation_cap))))
        gross = D(daily) * S * days
        gross_by_year.append(gross)
        daily_by_year.append((ys, ye, daily))
        rows.append({"year": i + 1, "from": ys.isoformat(), "to": ye.isoformat(), "days": days,
                     "daily": q4(daily), "gross": q2(gross)})
    R = sum(gross_by_year, D(0))

    # ③ 折让：先免后折；免租按当期（递增后）租金，按月 = 当年租金 / 12
    # 免租日期区间优先于「免租 N 个月」标签，避免同一期间重复折让
    has_free_dates = bool(free_start and free_end and free_end >= free_start)
    C, items = D(0), []
    for c in concessions or []:
        amt = D(0)
        if c.kind == "免租":
            if has_free_dates:
                continue
            for m in range(c.months):
                y = min(m // 12, len(gross_by_year) - 1)
                amt += gross_by_year[y] / 12
        elif c.kind == "装修补贴":
            amt = D(str(c.per_sqm)) * S
        elif c.kind == "年付折扣":
            amt = (R - C) * D(str(c.pct))
        if amt:
            C += amt
            items.append({"kind": c.kind, "amount": q2(amt)})

    # 免租期（日期口径）逐日按所属租赁年的日单价折让
    free_rent, free_days = D(0), 0
    if has_free_dates:
        for ys, ye, rate_daily in daily_by_year:
            a, b = max(ys, free_start), min(ye, free_end)
            if a <= b:
                days = (b - a).days + 1
                free_days += days
                free_rent += D(rate_daily) * S * days
        if free_rent:
            C += free_rent
            items.append({"kind": "免租期", "days": free_days, "amount": q2(free_rent)})

    # ④ 物业费：单价（元/㎡/月）× 计算面积；期间缺省取物业期间，再缺省取租期
    PU, PA = D(str(prop_unit_price or 0)), D(str(prop_area if prop_area not in (None, "") else area))
    prop_monthly = q2(PU * PA) if PU > 0 and PA > 0 else D(0)
    ps, pe = prop_start or start, prop_end or end
    prop_days = max((pe - ps).days + 1, 0) if ps and pe and pe >= ps else 0
    prop_gross = q2(prop_monthly * D(prop_days) / D(30)) if prop_monthly and prop_days else D(0)

    # 「物业减免」：仅在免租期内免收物业费（默认免租不免物业费，选中该项才覆盖）
    free_prop = free_prop or any(c.kind == "物业减免" for c in (concessions or []))
    prop_free, prop_free_days = D(0), 0
    if free_prop and prop_monthly and prop_days and has_free_dates:
        a, b = max(ps, free_start), min(pe, free_end)
        if a <= b:
            prop_free_days = (b - a).days + 1
            prop_free = q2(prop_monthly * D(prop_free_days) / D(30))
            items.append({"kind": "物业减免", "days": prop_free_days, "amount": prop_free})
    prop_net = q2(prop_gross - prop_free)

    total_receivable = q2(R + prop_gross)
    total_concession = q2(C + prop_free)
    ner = q4((R - C) / (S * total_days)) if S and total_days else D(0)
    rate = q4(total_concession / total_receivable) if total_receivable else D(0)
    warn = f"让利率 {rate * 100:.1f}% ＞ 8% 需复核" if rate > REVIEW_THRESHOLD else None
    return QuoteResult(
        list_price=P0, monthly_rent=q2(P0 * S * 365 / 12), total_receivable=total_receivable,
        total_concession=total_concession, ner=ner, concession_rate=rate, warn=warn,
        total_days=total_days, yearly=rows, concession_items=items,
        rent_receivable=q2(R), rent_concession=q2(C), free_rent_amount=q2(free_rent),
        free_rent_days=free_days, prop_monthly=prop_monthly, prop_receivable=prop_gross,
        prop_concession=prop_free, prop_days=prop_days,
        net_total=q2(total_receivable - total_concession),
    )
