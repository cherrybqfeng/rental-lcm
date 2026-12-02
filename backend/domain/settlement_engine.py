"""退租结算引擎（见 架构与设计 7.7）。抵扣顺序固化：费用 → 违约金 → 租金 → 损害赔偿。"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from .money import D, q2

OFFSET_ORDER = ["费用", "违约金", "租金", "损害赔偿"]
EXIT_STEPS = ["受理立案", "费用测算", "协商签署", "现场验收", "费用结清", "押金处理", "房屋交还", "归档释放"]


def add_workdays(d: date, n: int) -> date:
    cur = d
    while n > 0:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            n -= 1
    return cur


def settle(*, deposit, arrears=0, late_fee=0, penalty=0, clawback=0, occupation_fee=0, utilities=0,
           acceptance_date: date | None = None, refund_days: int = 15) -> dict:
    parts = {
        "arrears": q2(arrears) + q2(late_fee),
        "penalty": q2(penalty),
        "concession_clawback": q2(clawback),
        "occupation_fee": q2(occupation_fee),
        "utilities": q2(utilities),
    }
    total = sum(parts.values(), D(0))
    balance = q2(D(str(deposit)) - total)
    return {
        **parts, "total_deduct": total, "deposit": q2(deposit), "balance": balance,
        "direction": "应退" if balance > 0 else ("应补缴" if balance < 0 else "两清"),
        "offset_order": OFFSET_ORDER,
        "refund_due_date": add_workdays(acceptance_date, refund_days).isoformat() if acceptance_date else None,
    }


def occupation_fee(daily_rent, days: int, factor=D("1.5")) -> Decimal:
    return q2(D(str(daily_rent)) * D(str(factor)) * days)


def can_close(done_steps: set[int], deposit_settled: bool) -> tuple[bool, str]:
    missing = [i for i in range(1, 9) if i not in done_steps]
    if missing:
        return False, f"八步未全部完成，缺第 {missing} 步"
    if not deposit_settled:
        return False, "押金未结算，不得完结"
    return True, "ok"
