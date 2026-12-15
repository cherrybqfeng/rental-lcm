"""四级单价：合同→让利→成本→实际。纯函数口径 + 各写入时机。"""
from datetime import date
from decimal import Decimal

from django.utils import timezone

from domain.unit_price import actual_unit_price, cost_unit_price, occupied_days, total_days

from apps.lcm.models import Agent, Commission, Contract, Exit


def test_pure_unit_price_functions():
    D = Decimal
    # 总天数 / 实际占用天数（含首尾）
    assert total_days(date(2026, 1, 1), date(2026, 12, 31)) == 365
    assert occupied_days(date(2026, 1, 1), date(2026, 3, 1)) == 60
    assert total_days(None, date(2026, 1, 1)) == 0

    # ③ 成本单价 = 让利单价 − 佣金/(面积×天数)
    # 让利 2.0，佣金 6000，面积 100，天数 365 → 2.0 − 6000/36500 = 1.8356
    assert cost_unit_price("2.0", 100, 365, 6000) == D("1.8356")
    assert cost_unit_price("2.0", 100, 365, 0) == D("2.0000")
    assert cost_unit_price("2.0", 0, 365, 0) == D(0)  # 分母为 0 兜底

    # ④ 实际单价 = (实收 − 佣金 + 违约金 − 扣款)/(面积×实际占用天数)
    # 实收 100000，佣金 6000，违约金 5000，扣款 1000，面积 100，天数 100 → 98000/10000 = 9.8
    assert actual_unit_price(rent_received=100000, commission_total=6000, penalty=5000,
                             deduct=1000, area=100, days=100) == D("9.8000")
    # 违约金为收入项（加），扣款为支出项（减）
    assert actual_unit_price(rent_received=100000, commission_total=0, penalty=0,
                             deduct=0, area=100, days=100) == D("10.0000")
    assert actual_unit_price(rent_received=100000, commission_total=0, penalty=0,
                             deduct=0, area=0, days=100) == D(0)


def test_contract_create_writes_first_three_prices(client_for, seed_units):
    admin = client_for("系统管理员", "up")
    units, t = seed_units
    r = admin.post("/api/v1/contracts", {"tenant_id": t.tenant_id,
                   "units": [{"unit_id": units[0].unit_id, "rent_area": 168}],
                   "sign_date": "2025-02-18", "effective_date": "2025-02-25", "prop_start_date": "2025-02-25",
                   "rent_start": "2025-03-01", "end_date": "2028-02-28",
                   "price_day": "2.5", "escalation_rate": "0.05", "pay_terms": "押三付三", "deposit_months": 3},
                   format="json")
    assert r.status_code == 201, r.content
    c = Contract.objects.get(contract_no=r.data["contract_no"])
    # 该用例未传合同面积 → 回退计租面积（168），系数=1
    # ① 合同单价 = price_day = 2.5；② 让利单价 = ner；③ 无佣金时 = ②；④ 未退租为空
    assert float(c.unit_price_contract) == 2.5
    assert c.unit_price_concession is not None and c.unit_price_concession > 0
    assert c.unit_price_cost == c.unit_price_concession
    assert c.unit_price_actual is None


def test_contract_area_as_price_denominator(client_for, seed_units):
    """合同面积≠计租面积时：四级单价分母统一用合同面积（①/②按面积系数换算，③④直接用合同面积）。"""
    D = Decimal
    admin = client_for("系统管理员", "up_area")
    units, t = seed_units
    r = admin.post("/api/v1/contracts", {"tenant_id": t.tenant_id,
                   "units": [{"unit_id": units[0].unit_id, "rent_area": 168}],
                   "contract_area": 150,  # 合同面积 150 ≠ 计租面积 168
                   "sign_date": "2025-02-18", "effective_date": "2025-02-25", "prop_start_date": "2025-02-25",
                   "rent_start": "2025-03-01", "end_date": "2028-02-28",
                   "price_day": "2.5", "escalation_rate": "0.05", "pay_terms": "押三付三", "deposit_months": 3},
                   format="json")
    assert r.status_code == 201, r.content
    c = Contract.objects.get(contract_no=r.data["contract_no"])
    factor = D(c.area) / D(c.contract_area)  # 168/150 = 1.12
    assert D(c.contract_area) == D("150") and D(c.area) == D("168")
    # ① 合同单价 = price_day × 系数；② 让利单价 = ner × 系数（ner 由引擎按计租面积算）
    assert c.unit_price_contract == (D("2.5") * factor).quantize(D("0.0001"))
    assert c.unit_price_concession == (D(c.ner) * factor).quantize(D("0.0001"))
    # ③ 无佣金 = ②
    assert c.unit_price_cost == c.unit_price_concession
    # 台账列表字段已随接口输出
    row = admin.get("/api/v1/contracts").data
    item = next(x for x in (row.get("items") or row) if x["contract_no"] == c.contract_no) if isinstance(row, dict) else next(x for x in row if x["contract_no"] == c.contract_no)
    assert item["unit_price_contract"] == float(c.unit_price_contract)  # 接口输出换算后的合同面积口径单价
    assert "unit_price_cost" in item and "unit_price_actual" in item


def test_commission_recalc_cost_price(client_for, seed_units):
    admin = client_for("系统管理员", "up2")
    units, t = seed_units
    ag = Agent.objects.create(agent_id="A-UP-01", agent="UP代理", fee_months="2.00",
                              fee_renew_pct="50.00", fee_gap_days=180)
    t.source_channel, t.source_agent = "中介", ag
    t.save(update_fields=["source_channel", "source_agent"])
    r = admin.post("/api/v1/contracts", {"tenant_id": t.tenant_id,
                   "units": [{"unit_id": units[0].unit_id, "rent_area": 168}],
                   "contract_area": 150,
                   "sign_date": "2025-02-18", "effective_date": "2025-02-25", "prop_start_date": "2025-02-25",
                   "rent_start": "2025-03-01", "end_date": "2028-02-28",
                   "price_day": "2.5", "escalation_rate": "0.05", "pay_terms": "押三付三", "deposit_months": 3,
                   "agent_id": ag.agent_id}, format="json")
    assert r.status_code == 201, r.content
    no = r.data["contract_no"]
    c = Contract.objects.get(contract_no=no)
    before = c.unit_price_cost

    cm = admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json")
    assert cm.status_code == 201
    c.refresh_from_db()
    assert c.unit_price_cost < before  # 佣金摊入后成本单价下降
    from decimal import Decimal as D
    # ③分母天数自「生效日」起算，分母面积用「合同面积」
    days = (c.end_date - (c.effective_date or c.rent_start)).days + 1
    expected = (D(c.unit_price_concession) - D(Commission.objects.get(settle_no=cm.data["settle_no"]).amount) / (D(c.contract_area) * days)).quantize(D("0.0001"))
    assert c.unit_price_cost == expected


def test_actual_price_on_exit_close(client_for, seed_units):
    """退租完结：④实际单价 =（实收−佣金+违约金−扣款）/（合同面积×实际占用天数）入库。"""
    from tests.test_api import make_leasing
    from apps.lcm.models import Receivable

    admin = client_for("系统管理员", "up3")
    zs = client_for("招商", "up3zs")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    # 补录合同面积 150（≠ 计租面积 168），验证④分母用合同面积
    c0 = Contract.objects.get(contract_no=no)
    c0.contract_area = Decimal("150")
    c0.save(update_fields=["contract_area"])
    # 生成应收并核销，形成房租实收
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    bill = Receivable.objects.filter(void=False, cat="房租").order_by("seq").first()
    assert bill is not None
    wo = admin.post(f"/api/v1/receivables/{bill.bill_no}/write-off",
                    {"amount": float(bill.amount)}, format="json")
    assert wo.status_code == 200, wo.content
    rent_received = sum((r.received for r in Receivable.objects.filter(contract__contract_no=no, cat="房租", void=False)), Decimal(0))

    e = zs.post("/api/v1/exits", {"contract_id": no, "reason": "early",
                                  "planned_exit_date": "2026-12-31"}, format="json")
    assert e.status_code == 201
    eno = e.data["no"]
    # 费用测算：落违约金；验收日 → 实际退租日
    est = zs.post(f"/api/v1/exits/{eno}/settlement",
                  {"utilities": 0, "overdue_days": 0, "acceptance_date": "2026-06-01"}, format="json")
    assert est.status_code == 200
    # 押金结算：落扣款
    dep = zs.post(f"/api/v1/exits/{eno}/deposit-settlement",
                  {"acceptance_date": "2026-06-01",
                   "deduct_items": [{"item": "保洁", "amount": 1000, "basis": "IMG-1"}]}, format="json")
    assert dep.status_code == 200
    for s in range(1, 9):
        r = zs.post(f"/api/v1/exits/{eno}/steps/{s}/complete", {"note": ""}, format="json")
        assert r.status_code == 200, (s, r.content)
    close = zs.post(f"/api/v1/exits/{eno}/close", format="json")
    assert close.status_code == 200

    c = Contract.objects.get(contract_no=no)
    assert c.unit_price_actual is not None
    from decimal import Decimal as D
    from domain.unit_price import occupied_days
    # ④分母占用天数自「生效日」起算，分母面积用「合同面积」
    days = occupied_days(c.effective_date or c.rent_start, date(2026, 6, 1))
    penalty = c.monthly_rent * 3  # early
    expected = ((D(rent_received) - D(0) + penalty - D(1000)) / (D(c.contract_area) * days)).quantize(D("0.0001"))
    assert c.unit_price_actual == expected
    # 详情接口也输出④
    detail = admin.get(f"/api/v1/contracts/{no}").data
    assert detail["unit_price_actual"] == float(expected)
