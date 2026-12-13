from datetime import date
from decimal import Decimal as D

import pytest

from domain.plan_engine import (daily_rates, generate_plan, parse_pay_terms, periods_with_zero_free,
                                 plan_total, spread_free_concession)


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
