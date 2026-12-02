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
    total_receivable: Decimal
    total_concession: Decimal
    ner: Decimal
    concession_rate: Decimal
    warn: str | None
    total_days: int
    yearly: list = field(default_factory=list)
    concession_items: list = field(default_factory=list)


def calc_quote(
    area,
    list_price,
    start: date,
    end: date,
    escalation: Decimal | None = None,
    escalation_cap: Decimal | None = None,
    escalation_base: str = "上一年度租金",
    concessions: list[Concession] | None = None,
) -> QuoteResult:
    S, P0 = D(str(area)), q4(list_price)
    esc = D(str(escalation)) if escalation else D(0)
    years = lease_years(start, end)
    total_days = sum(y[2] for y in years)

    # ①② 逐年租金
    daily, gross_by_year, rows = P0, [], []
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
        rows.append({"year": i + 1, "from": ys.isoformat(), "to": ye.isoformat(), "days": days,
                     "daily": q4(daily), "gross": q2(gross)})
    R = sum(gross_by_year, D(0))

    # ③ 折让：先免后折；免租按当期（递增后）租金，按月 = 当年租金 / 12
    C, items = D(0), []
    for c in concessions or []:
        amt = D(0)
        if c.kind == "免租":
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

    ner = q4((R - C) / (S * total_days))
    rate = q4(C / R) if R else D(0)
    warn = f"让利率 {rate * 100:.1f}% ＞ 8% 需复核" if rate > REVIEW_THRESHOLD else None
    return QuoteResult(
        list_price=P0, monthly_rent=q2(P0 * S * 365 / 12), total_receivable=q2(R),
        total_concession=q2(C), ner=ner, concession_rate=rate, warn=warn,
        total_days=total_days, yearly=rows, concession_items=items,
    )
