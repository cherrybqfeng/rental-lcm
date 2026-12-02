"""提醒引擎：每日 08:00 扫描，12 类关键日期（提前量可配置）。"""
from __future__ import annotations

from datetime import date, timedelta

# code -> (名称, 默认提前量[天], 渠道)
RULES = {
    "CONTRACT_EXPIRY": ("合同到期", [180, 90, 60, 30], ["站内", "小程序"]),
    "RENT_DUE": ("每期租金应付", [10], ["站内", "小程序"]),
    "OVERDUE": ("逾期催收", [1, 15, 30], ["站内", "小程序"]),
    "ESCALATION": ("租金递增生效", [30], ["站内"]),
    "FREE_END": ("免租期结束", [15], ["站内"]),
    "EXIT_RETURN": ("退租交还", [7], ["站内", "小程序"]),
    "DEPOSIT_REFUND": ("押金退还时限", [0], ["站内", "小程序"]),
    "FITOUT_END": ("装修期届满", [7], ["站内"]),
    "DEPOSIT_TOPUP": ("押金补足", [7], ["站内"]),
    "FILING_RENEW": ("备案续备", [30], ["站内"]),
    "INSURANCE_EXPIRY": ("保险到期", [30], ["站内"]),
    "PROP_PRICE_ADJ": ("物业调价", [60], ["站内"]),
}


def fire_dates(target: date, lead_days: list[int]) -> list[tuple[int, date]]:
    return [(n, target - timedelta(days=n)) for n in lead_days]


def due_today(today: date, target: date, lead_days: list[int]) -> list[int]:
    return [n for n, d in fire_dates(target, lead_days) if d == today]


def dunning_level(overdue_days: int) -> str:
    """M0 提醒 / M1 催告(1–15) / M2 约谈(16–30) / M3 法律(>30)。"""
    if overdue_days <= 0:
        return "M0"
    if overdue_days <= 15:
        return "M1"
    if overdue_days <= 30:
        return "M2"
    return "M3"
