from datetime import date
from decimal import Decimal as D

import pytest

from domain.plan_engine import (apply_free_mode, daily_rates, free_window, generate_plan, parse_pay_terms,
                                 periods_with_zero_free, plan_total, span_days_to_months, spread_free_concession)


def test_parse_pay_terms():
    assert parse_pay_terms("押三付三") == (3, 3)
    assert parse_pay_terms("押二付一") == (2, 1)
    with pytest.raises(ValueError):
        parse_pay_terms("随便")


def test_plan_quarterly_no_escalation():
    # 168㎡ × 2.5 元/㎡/天，季度 = 91 天附近；12 期覆盖 3 年
    p = generate_plan(168, "2.5", date(2025, 3, 1), date(2028, 2, 28), "押三付三")
    assert len(p) == 12
    assert p[0]["period_from"] == date(2025, 3, 1)  # 首期 period_from = 起租日
    assert p[0]["due_date"] == date(2025, 3, 5)
    assert p[-1]["period_to"] == date(2028, 2, 28)
    # 总额 = 3 年 × 365 天 × 168 × 2.5
    assert plan_total(p) == D("168") * D("2.5") * 1095


def test_plan_total_matches_quote_with_escalation():
    from domain.rent_engine import calc_quote

    p = generate_plan(500, "2.5", date(2025, 3, 1), date(2028, 2, 28), "押三付三", escalation=D("0.05"))
    q = calc_quote(500, "2.5", date(2025, 3, 1), date(2028, 2, 28), escalation=D("0.05"))
    assert abs(plan_total(p) - q.total_receivable) <= D("0.12")  # 12 期四舍五入尾差


def test_plan_periods_contiguous():
    p = generate_plan(100, "2", date(2026, 1, 15), date(2027, 1, 14), "押二付一")
    assert len(p) == 12
    for a, b in zip(p, p[1:]):
        assert (b["period_from"] - a["period_to"]).days == 1


def test_free_period_zero_and_spread_modes():
    from domain.rent_engine import calc_quote

    start, end = date(2025, 2, 25), date(2028, 2, 28)
    fs, fe = date(2025, 2, 26), date(2025, 2, 28)
    q = calc_quote(168, "2.5", start, end, free_start=fs, free_end=fe)
    target = q.rent_receivable - q.free_rent_amount

    rates = daily_rates("2.5", start, end)
    zero = periods_with_zero_free(168, rates, start, end, 3, fs, fe)
    free_rows = [p for p in zero if p["amount"] == 0]
    assert free_rows[0]["period_from"] == fs and free_rows[0]["period_to"] == fe
    assert abs(plan_total(zero) - target) <= D("0.12")

    base = generate_plan(168, "2.5", start, end, "押三付三", start_date=start, clamp_start=False)
    spread = spread_free_concession(base, q.free_rent_amount)
    assert all(p["amount"] > 0 for p in spread)
    assert abs(plan_total(spread) - target) <= D("0.12")


def test_free_mode_front_back_spread_three_algorithms():
    """三种免租方式：前段置零、后段置零、平摊；让利总额一致。"""
    start, end = date(2027, 1, 1), date(2028, 12, 31)
    rates = daily_rates("2", start, end)
    gross = plan_total(apply_free_mode(100, rates, start, end, 3, 0, "front_zero"))

    front = apply_free_mode(100, rates, start, end, 3, 90, "front_zero")
    assert front[0]["amount"] == 0  # 前 90 天正好覆盖首期
    assert front[1]["amount"] > 0

    back = apply_free_mode(100, rates, start, end, 3, 90, "back_zero")
    assert back[-1]["amount"] == 0  # 最后 90 天覆盖末期
    assert back[-2]["amount"] > 0
    assert back[0]["amount"] > 0

    spread = apply_free_mode(100, rates, start, end, 3, 90, "spread")
    assert all(p["amount"] > 0 for p in spread)
    # 三种方式的让利额一致（前/后置零按整期，平摊按天数，允许一个期次差额）
    assert abs((gross - plan_total(front)) - (gross - plan_total(spread))) <= D("20000")


def test_free_window_and_calendar_month_span():
    start, end = date(2027, 1, 1), date(2027, 12, 31)
    assert free_window(start, end, 30, "front_zero") == (start, date(2027, 1, 30))
    assert free_window(start, end, 30, "back_zero") == (date(2027, 12, 2), end)
    assert free_window(start, end, 30, "spread") == (None, None)
    # 按日历月折算：1/1 起 90 天 = 3 个日历月；95 天 = 3 月 + 5 天
    assert span_days_to_months(date(2027, 1, 1), 90) == (3, 0)
    assert span_days_to_months(date(2027, 1, 1), 95) == (3, 5)
