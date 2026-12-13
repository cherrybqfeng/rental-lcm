"""佣金引擎：中介费 + 招商服务费，一单一费，独立出单（见 架构与设计 7.5）。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .money import D, q2


class NeedManualConfirm(Exception):
    """距上份合同结束 > 90 天：首签/续约须人工二选一并留痕。"""


@dataclass
class AgencyRule:
    months: Decimal = D("1.5")  # 中介机构独立配置的默认值
    renew_pct: Decimal = D("0.5")  # 续约 = 首签 50%
    gap_days: int = 90


def is_first_sign(prev_end: date | None, start: date, gap_days: int = 90, confirm: bool | None = None) -> bool:
    if prev_end is None:
        return True
    gap = (start - prev_end).days
    if gap > gap_days:
        if confirm is None:
            raise NeedManualConfirm(f"距上份合同结束 {gap} 天 > {gap_days} 天，须人工确认首签/续约")
        return confirm
    return False


def agency_fee(monthly_rent, rule: AgencyRule, first_sign: bool, months=None) -> dict:
    m = D(str(months)) if months is not None else (rule.months if first_sign else rule.months * rule.renew_pct)
    return {"fee_type": "中介费", "basis_type": "月租金", "basis": q2(monthly_rent), "months": m,
            "amount": q2(D(str(monthly_rent)) * m), "first_sign": first_sign}


def service_fee(ner, area, days: int) -> dict:
    """招商服务费 = NER × 面积 × 天数（单日租金已摊薄免租）。"""
    return {"fee_type": "招商服务费", "basis_type": "单价×面积", "basis": D(str(ner)), "days": days,
            "amount": q2(D(str(ner)) * D(str(area)) * days)}


def reverse(amount, unfulfilled_months: int, total_months: int) -> Decimal:
    """退租冲回：按未履约月数比例，生成负数红字单。"""
    if total_months <= 0:
        raise ValueError("total_months must be > 0")
    return -q2(D(str(amount)) * D(unfulfilled_months) / D(total_months))
