from datetime import date
from decimal import Decimal as D

import pytest

from domain import commission_engine as ce
from domain import reminder_engine as re_
from domain import settlement_engine as se
from domain import state_machine as sm
from domain.rent_engine import Concession, calc_quote, lease_years


def anchor():
    # 验收锚点：500㎡、2.5 元/㎡/天、3 年、年递增 5%、免租 3 个月 + 装修补贴 150 元/㎡
    # 起租日选 2025-03-01（三个租赁年均不含 2 月 29 日 → 每年 365 天）
    return calc_quote(
        500, "2.5", date(2025, 3, 1), date(2028, 2, 28), escalation=D("0.05"),
        concessions=[Concession("免租", months=3), Concession("装修补贴", per_sqm=D("150"))],
    )


def test_rent_anchor():
    r = anchor()
    assert r.monthly_rent == D("38020.83")
    assert r.total_receivable == D("1438328.13")
    assert r.total_concession == D("189062.50")
    assert f"{r.ner:.2f}" == "2.28"
    assert f"{r.concession_rate * 100:.1f}" == "13.1"
    assert r.warn and "8%" in r.warn
    assert r.total_days == 1095


def test_leap_year_days():
    ys = lease_years(date(2027, 2, 1), date(2030, 1, 31))
    assert [y[2] for y in ys] == [365, 366, 365]  # 第 2 年含 2028-02-29


def test_free_rent_uses_escalated_rent():
    r = calc_quote(100, "2", date(2025, 3, 1), date(2028, 2, 28), escalation=D("0.05"),
                   concessions=[Concession("免租", months=15)])
    y1, y2 = D("2") * 100 * 365, D("2") * D("1.05") * 100 * 365
    assert r.total_concession == (y1 + y2 / 12 * 3).quantize(D("0.01"))


def test_property_and_free_period_are_included():
    """免租期按日期逐日折让，物业费独立于租金测算；物业减免只作用于免租期。"""
    common = dict(
        area=500, list_price="2.5", start=date(2025, 3, 1), end=date(2028, 2, 28),
        escalation=D("0.05"), prop_unit_price="5.5", prop_area=500,
        prop_start=date(2025, 3, 1), prop_end=date(2028, 2, 28),
        free_start=date(2025, 3, 1), free_end=date(2025, 4, 30),
    )
    r = calc_quote(**common, concessions=[Concession("物业减免")])
    assert r.monthly_rent == D("38020.83")
    assert r.prop_monthly == D("2750.00") and r.prop_days == 1095
    assert r.prop_receivable == D("100375.00")
    assert r.prop_concession == D("5591.67")  # 61 天 × 2750 / 30
    assert r.free_rent_days == 61 and r.free_rent_amount == D("76250.00")
    assert r.rent_concession == D("76250.00")  # 物业减免不计入租金折让
    assert r.total_receivable == D("1538703.13")
    assert r.total_concession == D("81841.67")
    assert r.net_total == D("1456861.46")

    # 默认口径：免租只免房租，不选「物业减免」则物业费不折让
    plain = calc_quote(**common, concessions=[])
    assert plain.prop_concession == D(0)
    assert plain.total_receivable == r.total_receivable

    # 免租期日期优先，忽略「免租 N 个月」标签，避免重复折让
    both = calc_quote(**common, concessions=[Concession("免租", months=3), Concession("物业减免")])
    assert both.rent_concession == D("76250.00")


def test_state_machine_forbids_shortcuts():
    sm.check("leasing", "vacating")
    sm.check("vacating", "leasing", prev_lc="leasing")  # 取消退租
    for bad in [("leasing", "terminated"), ("amended", "vacating"), ("draft", "leasing")]:
        with pytest.raises(sm.IllegalTransition):
            sm.check(*bad)


def test_commission_rules():
    rule = ce.AgencyRule()
    assert ce.agency_fee("38020.83", rule, True)["amount"] == D("57031.25")  # ×1.5
    assert ce.agency_fee("38020.83", rule, False)["months"] == D("0.75")
    assert ce.service_fee("2.28", 500, 45)["amount"] == D("51300.00")
    assert ce.reverse("57031.25", 6, 36) == D("-9505.21")
    with pytest.raises(ce.NeedManualConfirm):
        ce.is_first_sign(date(2020, 1, 1), date(2020, 6, 1))
    assert ce.is_first_sign(date(2020, 1, 1), date(2020, 3, 1)) is False
    assert ce.is_first_sign(None, date(2020, 3, 1)) is True


def test_settlement():
    r = se.settle(deposit="58842", penalty="58842", clawback="38020.83", utilities="4215.60")
    assert r["total_deduct"] == D("101078.43")
    assert r["balance"] == D("-42236.43") and r["direction"] == "应补缴"
    assert not se.can_close({1, 2, 3, 4, 5, 6, 7}, True)[0]
    assert se.can_close(set(range(1, 9)), True)[0]
    assert se.add_workdays(date(2026, 10, 30), 1) == date(2026, 11, 2)


def test_reminders():
    assert re_.due_today(date(2026, 7, 1), date(2026, 12, 28), [180]) == [180]
    assert [re_.dunning_level(n) for n in (0, 1, 15, 16, 30, 31)] == ["M0", "M1", "M1", "M2", "M2", "M3"]
    assert len(re_.RULES) == 12
