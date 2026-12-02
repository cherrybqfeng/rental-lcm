from datetime import date
from decimal import Decimal as D

import pytest

from domain.plan_engine import generate_plan, parse_pay_terms, plan_total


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
