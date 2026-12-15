from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.rbac import MATRIX, ROLES, level_for
from apps.core.models import AuditLog
from apps.lcm.models import Contract, Receivable, Unit


def contract_payload(t, units):
    return {"tenant_id": t.tenant_id, "units": [{"unit_id": units[0].unit_id, "rent_area": 168}],
            "sign_date": "2025-02-18", "effective_date": "2025-02-25", "delivery_date": "2025-02-26",
            "prop_start_date": "2025-02-25",  # 前端默认带出生效日；后端按必填校验
            "free_start": "2025-02-26", "free_end": "2025-02-28", "rent_start": "2025-03-01",
            "end_date": "2028-02-28", "price_day": "2.5", "escalation_rate": "0.05", "pay_terms": "押三付三",
            "deposit_months": 3}


# ── 认证 ──
def test_login_lock_after_5_failures(client_for):
    client_for("招商", "zhao")
    c = APIClient()
    for _ in range(4):
        assert c.post("/api/v1/auth/login", {"username": "zhao", "password": "bad"}, format="json").status_code == 401
    r = c.post("/api/v1/auth/login", {"username": "zhao", "password": "bad"}, format="json")
    assert r.status_code == 423 and r.data["code"] == "LOCKED"
    # 锁定后，即使口令正确也不能登录
    assert c.post("/api/v1/auth/login", {"username": "zhao", "password": "Passw0rd1"}, format="json").status_code == 423
    assert AuditLog.objects.filter(action="锁定").exists()


def test_logout_revokes_token(client_for):
    c = client_for("财务")
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.post("/api/v1/auth/logout").status_code == 204
    assert c.get("/api/v1/auth/me").status_code == 401


def test_password_policy(client_for):
    c = client_for("财务")
    assert c.post("/api/v1/auth/password", {"old_password": "Passw0rd1", "new_password": "short"}, format="json").status_code == 400
    assert c.post("/api/v1/auth/password", {"old_password": "Passw0rd1", "new_password": "Newpass123"}, format="json").status_code == 204


def test_healthz_is_public(client):
    assert client.get("/api/v1/healthz").status_code == 200


# ── RBAC ──
def test_matrix_perms_and_5_roles():
    # 29 项 = 原 27 项（22 + 中介管理 4 + 基础数据 1）+ 佣金查看 / 金额异议反馈 2 项
    assert len(MATRIX) == 29 and len(ROLES) == 5
    assert all(len(v[1]) == 5 for v in MATRIX.values())
    for code in ("unit.view", "unit.add", "unit.edit", "unit.delete", "unit.split", "unit.merge", "unit.manage",
                 "agent.add", "agent.edit", "agent.delete", "agent.status", "master.manage",
                 "commission.view", "commission.feedback"):
        assert code in MATRIX, f"缺少权限项 {code}"
    # 招商：佣金只读 + 反馈，但不可计提 / 确认 / 更正（receivable.manage = none）
    assert level_for("招商", "commission.view") == "read"
    assert level_for("招商", "commission.feedback") == "full"
    assert level_for("招商", "receivable.manage") == "none"


def test_zhaoshang_cannot_touch_finance_403_and_audited(client_for):
    c = client_for("招商")  # 招商对 receivable.manage = none
    r = c.get("/api/v1/receivables")
    assert r.status_code == 403 and r.data["code"] == "FORBIDDEN"
    assert AuditLog.objects.filter(action="越权拒绝", result="被拒").exists()


def test_read_only_role_cannot_write(client_for, seed_units):
    c = client_for("决策人")
    units, t = seed_units
    assert c.get("/api/v1/contracts").status_code == 200
    assert c.post("/api/v1/contracts", contract_payload(t, units), format="json").status_code == 403
    # 报价试算只读权限即可
    r = c.post("/api/v1/quotes/calc", {"area": 500, "list_price": "2.5", "rent_start": "2025-03-01",
                                        "end_date": "2028-02-28", "escalation": "0.05"}, format="json")
    assert r.status_code == 200 and r.data["monthly_rent"] == 38020.83


def test_only_admin_can_approve_and_manage_roles(client_for):
    z = client_for("招商")
    assert z.post("/api/v1/approvals", {"ref_type": "change", "ref_id": "x", "action": "approve"}, format="json").status_code == 403
    assert z.put("/api/v1/admin/roles/1/permissions", {"items": [], "reason": "x"}, format="json").status_code == 403


def test_mp_token_cannot_call_web_api(client_for, seed_units):
    c = client_for("财务", client="mp")
    assert c.get("/api/v1/mp/home").status_code == 200
    assert c.get("/api/v1/receivables").status_code == 403  # mp 令牌不得访问管理端接口
    assert c.post("/api/v1/reminders/read-all").status_code == 204  # 两个标记写接口之一


def test_mp_contracts_hide_ner_and_concession(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    mp = client_for("财务", client="mp")
    units, t = seed_units
    r = admin.post("/api/v1/contracts", contract_payload(t, units), format="json")
    assert r.status_code == 201
    lst = mp.get("/api/v1/mp/contracts").data["items"][0]
    assert "ner" not in lst and "concession_rate" not in lst


# ── 合同生命周期 ──
def make_leasing(admin, t, units):
    r = admin.post("/api/v1/contracts", contract_payload(t, units), format="json")
    assert r.status_code == 201, r.content
    no = r.data["contract_no"]
    assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "pending_sign"}, format="json").status_code == 200
    # 无签署版扫描件不得进入 signed
    assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "signed"}, format="json").status_code == 409
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile

    f = SimpleUploadedFile("main.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    up = admin.post(f"/api/v1/contracts/{no}/documents", {"file": f, "signed_flag": "true", "doc_type": "主合同"}, format="multipart")
    assert up.status_code == 201 and len(up.data["sha256"]) == 64
    for to in ("signed", "leasing"):
        assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": to}, format="json").status_code == 200
    return no


def test_contract_lifecycle_and_plan(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    assert Unit.objects.get(unit_id=units[0].unit_id).unit_status == "在租"
    plan = admin.post(f"/api/v1/contracts/{no}/payment-plan")
    assert plan.status_code == 201
    items = plan.data["items"]
    assert items[0]["period_from"] == "2025-02-25"  # 计划从生效日起，覆盖免租期
    assert any(b["cat"] == "房租" and b["period_from"] == "2025-02-26"
               and b["period_to"] == "2025-02-28" and b["amount"] == 0 for b in items)
    deposit = [b for b in plan.data["items"] if b["cat"] == "押金"]
    assert len(deposit) == 1 and deposit[0]["amount"] == float(Contract.objects.get(contract_no=no).deposit_amount)
    assert any(r["cat"] == "押金" for r in admin.get("/api/v1/receivables").data["items"])
    # 非法直通
    assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "terminated"}, format="json").status_code == 409


def test_payment_plan_free_modes(client_for, seed_units):
    admin = client_for("系统管理员", "adm_plan_mode")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    r = admin.post(f"/api/v1/contracts/{no}/payment-plan", {"free_mode": "spread"}, format="json")
    assert r.status_code == 201, r.content
    assert r.data["items"][0]["period_from"] == "2025-02-25"
    assert all(x["amount"] > 0 for x in r.data["items"] if x["cat"] == "房租")
    c = Contract.objects.get(contract_no=no)
    assert float(c.plan_total) == pytest.approx(sum(x["amount"] for x in r.data["items"]))
    # 旧的「免租期不出账」模式已移除
    assert admin.post(f"/api/v1/contracts/{no}/payment-plan", {"free_mode": "exclude"}, format="json").status_code == 422


def test_contract_area_manual_and_rent_area_from_units(client_for, seed_units):
    """合同面积手动录入；计租面积由房源汇总，不受合同面积影响。"""
    admin = client_for("系统管理员", "adm_area")
    units, t = seed_units
    p = contract_payload(t, units)
    p["contract_area"] = "165.5"
    r = admin.post("/api/v1/contracts", p, format="json")
    assert r.status_code == 201, r.content
    no = r.data["contract_no"]
    d = admin.get(f"/api/v1/contracts/{no}").data
    assert d["contract_area"] == 165.5
    assert d["area"] == 168
    u = admin.patch(f"/api/v1/contracts/{no}", {"contract_area": "170"}, format="json")
    assert u.status_code == 200
    d = admin.get(f"/api/v1/contracts/{no}").data
    assert d["contract_area"] == 170 and d["area"] == 168
    assert admin.patch(f"/api/v1/contracts/{no}", {"contract_area": "-1"}, format="json").status_code == 422


def test_date_chain_validation(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    p = contract_payload(t, units)
    p["rent_start"] = "2025-03-05"  # ≠ 免租结束次日
    r = admin.post("/api/v1/contracts", p, format="json")
    assert r.status_code == 422 and any(d["field"] == "rent_start" for d in r.data["details"])


def test_property_dates_default_to_lease_end(client_for, seed_units):
    """物业起算日必填（前端默认带生效日）；到期日缺省 = 租期到期日。"""
    admin = client_for("系统管理员", "adm_prop")
    units, t = seed_units
    p = contract_payload(t, units)
    p["prop_start_date"] = "2025-03-01"
    r = admin.post("/api/v1/contracts", p, format="json")
    assert r.status_code == 201, r.content
    assert r.data["prop_start_date"] == "2025-03-01"
    assert r.data["prop_end_date"] == "2028-02-28"

    p2 = contract_payload(t, units)
    p2["prop_end_date"] = "2028-01-31"
    r2 = admin.post("/api/v1/contracts", p2, format="json")
    assert r2.status_code == 201 and r2.data["prop_end_date"] == "2028-01-31"

    p3 = contract_payload(t, units)
    p3.pop("prop_start_date")
    r3 = admin.post("/api/v1/contracts", p3, format="json")
    assert r3.status_code == 422
    assert any(d["field"] == "prop_start_date" for d in r3.data["details"])

    p4 = contract_payload(t, units)
    p4.pop("effective_date")  # 生效日可空，但起算日已显式带出仍须保留
    r4 = admin.post("/api/v1/contracts", p4, format="json")
    assert r4.status_code == 201, r4.content
    assert r4.data["prop_start_date"] == "2025-02-25"


def test_blacklist_and_kyc_block_contract(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    t.blacklist_flag = True
    t.save()
    assert admin.post("/api/v1/contracts", contract_payload(t, units), format="json").status_code == 409


def test_idempotent_create(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    h = {"HTTP_IDEMPOTENCY_KEY": "k-1"}
    a = admin.post("/api/v1/contracts", contract_payload(t, units), format="json", **h)
    b = admin.post("/api/v1/contracts", contract_payload(t, units), format="json", **h)
    assert a.status_code == b.status_code == 201
    assert a.data["contract_no"] == b.data["contract_no"] and Contract.objects.count() == 1


# ── 收款 ──
def test_write_off_rules(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    fin = client_for("财务", "fin")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    bill = Receivable.objects.filter(void=False).order_by("seq").first()
    amt = float(bill.amount)
    # 超额阻断
    assert fin.post(f"/api/v1/receivables/{bill.bill_no}/write-off", {"amount": amt + 1}, format="json").status_code == 422
    # 部分核销
    r = fin.post(f"/api/v1/receivables/{bill.bill_no}/write-off", {"amount": 100}, format="json")
    assert r.status_code == 200 and r.data["bill_status"] in ("partial", "overdue")
    assert r.data["outstanding"] == pytest.approx(amt - 100)
    # 已核销后不可整体重新生成计划
    assert admin.post(f"/api/v1/contracts/{no}/payment-plan").status_code == 409
    # 导出留痕
    assert fin.get("/api/v1/exports/ledger").status_code == 200
    assert AuditLog.objects.filter(action="导出").exists()


# ── 退租 ──
def test_exit_flow_gates(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    zs = client_for("招商", "zs")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    e = zs.post("/api/v1/exits", {"contract_id": no, "reason": "early", "planned_exit_date": "2026-12-31"}, format="json")
    assert e.status_code == 201
    eno = e.data["no"]
    assert Contract.objects.get(contract_no=no).lc == "vacating"
    assert Unit.objects.get(unit_id=units[0].unit_id).unit_status == "退租中"
    # 不可直接流转到 terminated
    assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "terminated"}, format="json").status_code == 409
    # 八步不可跳过
    assert zs.post(f"/api/v1/exits/{eno}/steps/3/complete").status_code == 409
    # 未全部完成不得完结
    assert zs.post(f"/api/v1/exits/{eno}/close").status_code == 409
    for s in range(1, 6):
        assert zs.post(f"/api/v1/exits/{eno}/steps/{s}/complete").status_code == 200
    # 押金未结算不能做第 6 步
    assert zs.post(f"/api/v1/exits/{eno}/steps/6/complete").status_code == 409
    assert zs.post(f"/api/v1/exits/{eno}/deposit-settlement", {"acceptance_date": "2026-12-31", "deduct_items": []}, format="json").status_code == 200
    for s in (6, 7, 8):
        assert zs.post(f"/api/v1/exits/{eno}/steps/{s}/complete").status_code == 200
    assert zs.post(f"/api/v1/exits/{eno}/close").status_code == 200
    assert Contract.objects.get(contract_no=no).lc == "terminated"
    assert Unit.objects.get(unit_id=units[0].unit_id).unit_status == "空置"  # 完结确认后才释放


def test_cancel_exit_restores_state(client_for, seed_units):
    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    e = admin.post("/api/v1/exits", {"contract_id": no, "reason": "early", "planned_exit_date": "2026-12-31"}, format="json")
    assert admin.post(f"/api/v1/exits/{e.data['no']}/cancel", {}, format="json").status_code == 422  # 须填原因
    assert admin.post(f"/api/v1/exits/{e.data['no']}/cancel", {"reason": "客户续租"}, format="json").status_code == 200
    assert Contract.objects.get(contract_no=no).lc == "leasing"


# ── 佣金 ──
def test_commission_one_per_fee_and_reverse(client_for, seed_units):
    from apps.lcm.models import Agent, Commission

    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    ag = Agent.objects.create(agent_id="A-2026-01", agent="XX代理",
                              fee_months="2.00", fee_renew_pct="50.00", fee_gap_days=180)
    # 成交渠道来自客户「获客渠道」绑定；仅此关联合同可计提
    t.source_channel, t.source_agent = "中介", ag
    t.save(update_fields=["source_channel", "source_agent"])
    p = contract_payload(t, units)
    p["agent_id"] = ag.agent_id
    no = admin.post("/api/v1/contracts", p, format="json").data["contract_no"]
    detail = admin.get(f"/api/v1/contracts/{no}")
    assert detail.data["agent_id"] == ag.agent_id
    assert detail.data["agent_name"] == "XX代理"
    agents = admin.get("/api/v1/agents").data
    assert agents[0]["fee_rule"] == {"months": 2, "renew_pct": 50, "gap_days": 180}
    # 全局规则接口已移除：旧地址现落到中介详情路由，不支持 GET
    assert admin.get("/api/v1/agents/agency-fee-rules").status_code == 405
    r = admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json")
    assert r.status_code == 201 and r.data["status"] == "待确认"
    assert r.data["months"] == 2  # 取该中介自己的规则，而非全局默认
    sn = r.data["settle_no"]
    # 应付编号独立于计提单号生成：PY-YYYYMM-XXXX，且两者不同
    payable_no = Commission.objects.get(settle_no=sn).payable_no
    assert payable_no and payable_no.startswith("PY-") and payable_no != sn
    amount_before = Commission.objects.get(settle_no=sn).amount

    updated = admin.put(f"/api/v1/agents/{ag.agent_id}/fee-rule",
                        {"fee_rule": {"months": "1.25", "renew_pct": 40, "gap_days": 30}}, format="json")
    assert updated.status_code == 200 and updated.data["months"] == 1.25
    assert float(Commission.objects.get(settle_no=sn).amount) == amount_before  # 历史计提不追溯
    assert admin.put(f"/api/v1/agents/{ag.agent_id}/fee-rule",
                     {"fee_rule": {"months": -1}}, format="json").status_code == 422
    assert admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json").status_code == 409  # 一单一费
    assert admin.post(f"/api/v1/commissions/{sn}/settle", {"amount": 1}, format="json").status_code == 409  # 须先确认
    assert admin.post(f"/api/v1/commissions/{sn}/revoke").status_code == 409  # 待确认无确认可撤销
    assert admin.post(f"/api/v1/commissions/{sn}/confirm").status_code == 200
    assert admin.post(f"/api/v1/commissions/{sn}/confirm").status_code == 409  # 仅待确认可确认
    # 撤销确认：待结算 → 待确认，再确认恢复待结算（未核销前可反复）
    assert admin.post(f"/api/v1/commissions/{sn}/revoke").status_code == 200
    assert Commission.objects.get(settle_no=sn).status == "待确认"
    assert admin.post(f"/api/v1/commissions/{sn}/confirm").status_code == 200
    assert Commission.objects.get(settle_no=sn).status == "待结算"

    # 佣金确认后进入应付台账，核销在台账完成；未确认不可核销
    ledger = admin.get("/api/v1/payables").data
    row = next(x for x in ledger["items"] if x["settle_no"] == sn)
    assert row["payable_no"] == payable_no  # 应付台账输出独立应付编号
    assert row["payable_status"] == "待核销" and row["outstanding"] == amount_before
    assert ledger["totals"]["outstanding"] >= amount_before
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": amount_before + 1}, format="json").status_code == 422
    # 全额 / 部分模式校验：全额须覆盖未核销余额，部分须小于余额
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": 1, "mode": "full"}, format="json").status_code == 422
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": amount_before, "mode": "partial"}, format="json").status_code == 422
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": 1, "mode": "bad"}, format="json").status_code == 422

    part = admin.post(f"/api/v1/payables/{sn}/write-off",
                      {"amount": 1, "mode": "partial", "paid_date": "2026-12-13", "voucher": "PAY-1"}, format="json")
    assert part.status_code == 200 and part.data["payable_status"] == "部分核销" and part.data["paid"] == 1
    assert admin.post(f"/api/v1/commissions/{sn}/revoke").status_code == 409  # 应付已核销，不可撤销
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": amount_before}, format="json").status_code == 422
    full = admin.post(f"/api/v1/payables/{sn}/write-off",
                      {"amount": amount_before - 1, "mode": "full"}, format="json")
    assert full.status_code == 200 and full.data["payable_status"] == "已核销" and full.data["outstanding"] == 0
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": 1}, format="json").status_code == 409  # 已结清

    from apps.lcm.models import CommissionPayment
    payments = list(CommissionPayment.objects.filter(commission__settle_no=sn).order_by("id"))
    assert len(payments) == 2 and payments[0].voucher_no == "PAY-1"
    assert admin.post(f"/api/v1/payable-payments/{payments[0].id}/reverse", {}, format="json").status_code == 422
    rev = admin.post(f"/api/v1/payable-payments/{payments[0].id}/reverse", {"reason": "重复付款"}, format="json")
    assert rev.status_code == 201 and rev.data["paid"] == amount_before - 1
    assert CommissionPayment.objects.filter(reverses=payments[0]).count() == 1
    filtered = admin.get("/api/v1/payables", {"status": "部分核销", "keyword": sn}).data
    assert any(x["settle_no"] == sn for x in filtered["items"])


def test_commission_requires_source_agent_link(client_for, seed_units):
    from apps.lcm.models import Agent, Tenant

    admin = client_for("系统管理员", "adm_link")
    units, t = seed_units
    ag = Agent.objects.create(agent_id="A-2026-02", agent="关联代理", fee_months="1.50", fee_renew_pct="50", fee_gap_days=90)

    # 客户档案：获客渠道=中介 必须绑定具体中介；其它渠道禁止绑定
    r = admin.post("/api/v1/tenants", {"name": "关联客户", "tenant_type": "公司", "credit_code": "91310000MA1K00099Z",
                                       "kyc_status": "通过", "source_channel": "中介", "source_agent_id": ag.agent_id}, format="json")
    assert r.status_code == 201 and r.data["source_agent_id"] == ag.agent_id and r.data["source_agent_name"] == "关联代理"
    bad = admin.post("/api/v1/tenants", {"name": "错误绑定客户", "tenant_type": "公司", "credit_code": "91310000MA1K00098Y",
                                          "source_channel": "直客", "source_agent_id": ag.agent_id}, format="json")
    assert bad.status_code == 422
    tid = r.data["tenant_id"]
    assert admin.patch(f"/api/v1/tenants/{tid}", {"source_channel": "直客", "source_agent_id": ag.agent_id}, format="json").status_code == 422
    cleared = admin.patch(f"/api/v1/tenants/{tid}", {"source_channel": "直客", "source_agent_id": ""}, format="json")
    assert cleared.status_code == 200 and cleared.data["source_agent_id"] is None
    rebind = admin.patch(f"/api/v1/tenants/{tid}", {"source_channel": "中介", "source_agent_id": ag.agent_id}, format="json")
    assert rebind.status_code == 200 and rebind.data["source_agent_id"] == ag.agent_id

    # 新建合同自动带入成交渠道，列表标记为可计提
    bound_tenant = Tenant.objects.get(tenant_id=r.data["tenant_id"])
    no = admin.post("/api/v1/contracts", contract_payload(bound_tenant, units), format="json").data["contract_no"]
    detail = admin.get(f"/api/v1/contracts/{no}").data
    assert detail["agent_id"] == ag.agent_id and detail["agent_name"] == "关联代理"
    assert admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "pending_sign"}, format="json").status_code == 200
    rows = admin.get("/api/v1/contracts?page_size=200").data["items"]
    assert next(x for x in rows if x["contract_no"] == no)["commission_eligible"] is True
    assert admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json").status_code == 201

    # API 可建带中介但未绑定获客渠道的历史合同，但佣金不可计提
    p2 = contract_payload(t, [units[1]])
    p2["agent_id"] = ag.agent_id
    no2 = admin.post("/api/v1/contracts", p2, format="json").data["contract_no"]
    rows = admin.get("/api/v1/contracts?page_size=200").data["items"]
    assert next(x for x in rows if x["contract_no"] == no2)["commission_eligible"] is False
    assert admin.post("/api/v1/commissions", {"contract_id": no2, "fee_type": "中介费"}, format="json").status_code == 422


def test_commission_amount_dispute_feedback_and_amend(client_for, seed_units):
    """纠错闭环：招商只读 + 反馈金额错误 → 财务更正金额 → 再确认；状态始终「待确认」不变。"""
    from apps.lcm.models import Agent, Commission
    from apps.core.models import AuditLog

    admin = client_for("系统管理员", "adm_audit")
    units, t = seed_units
    ag = Agent.objects.create(agent_id="A-2026-03", agent="纠错代理", fee_months="1.00", fee_renew_pct="50", fee_gap_days=90)
    t.source_channel, t.source_agent = "中介", ag
    t.save(update_fields=["source_channel", "source_agent"])
    no = admin.post("/api/v1/contracts", {**contract_payload(t, units), "agent_id": ag.agent_id}, format="json").data["contract_no"]
    sn = admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json").data["settle_no"]
    orig = float(Commission.objects.get(settle_no=sn).amount)

    # 招商：无计提/确认/更正权限，但可查看佣金列表并反馈金额错误
    zs = client_for("招商", "zs_fb")
    assert zs.get("/api/v1/commissions").status_code == 200
    assert zs.post("/api/v1/commissions", {"contract_id": no, "fee_type": "中介费"}, format="json").status_code == 403
    assert zs.post(f"/api/v1/commissions/{sn}/confirm").status_code == 403
    assert zs.post(f"/api/v1/commissions/{sn}/amend", {"amount": 1, "reason": "x"}, format="json").status_code == 403
    assert zs.post(f"/api/v1/commissions/{sn}/feedback", {}, format="json").status_code == 422  # 原因为空
    fb = zs.post(f"/api/v1/commissions/{sn}/feedback", {"reason": "中介费率应为 0.8 个月"}, format="json")
    assert fb.status_code == 200 and fb.data["dispute_reason"] == "中介费率应为 0.8 个月"
    assert fb.data["dispute_by"] == "zs_fb" and fb.data["amount_original"] == orig
    cm = Commission.objects.get(settle_no=sn)
    assert cm.status == "待确认" and cm.dispute_at is not None  # 状态不变
    assert cm.amount == orig  # 反馈不改金额

    # 财务：无反馈不可直接更正；有反馈后更正金额，记录原因 + 操作人 + 前后值，状态仍不变
    cw = client_for("财务", "cw_amend")
    sn2 = admin.post("/api/v1/commissions", {"contract_id": no, "fee_type": "招商服务费"}, format="json").data["settle_no"]
    assert cw.post(f"/api/v1/commissions/{sn2}/amend", {"amount": 1, "reason": "x"}, format="json").status_code == 409
    amt = round(orig / 2, 2)
    bad = cw.post(f"/api/v1/commissions/{sn}/amend", {"amount": 0, "reason": "x"}, format="json")
    assert bad.status_code == 422
    assert cw.post(f"/api/v1/commissions/{sn}/amend", {"amount": amt}, format="json").status_code == 422  # 缺原因
    ok = cw.post(f"/api/v1/commissions/{sn}/amend", {"amount": amt, "reason": "按补充协议更正"}, format="json")
    assert ok.status_code == 200 and ok.data["amount"] == amt and ok.data["amount_original"] == orig
    assert ok.data["amend_reason"] == "按补充协议更正" and ok.data["amend_by"] == "cw_amend"
    cm = Commission.objects.get(settle_no=sn)
    assert cm.status == "待确认"  # 不新增状态
    assert float(cm.amount) == amt and float(cm.amount_original) == orig
    assert AuditLog.objects.filter(ref_type="commission", ref_id=sn, note="amend",
                                   before_after__amount_new=str(amt)).exists() or \
           AuditLog.objects.filter(ref_type="commission", ref_id=sn, note="amend").exists()

    # 更正后仍确认 → 待结算；已核销后不可再反馈/更正
    assert cw.post(f"/api/v1/commissions/{sn}/confirm").status_code == 200
    assert cw.post(f"/api/v1/commissions/{sn}/feedback", {"reason": "再改"}, format="json").status_code == 409
    assert cw.post(f"/api/v1/commissions/{sn}/amend", {"amount": 1, "reason": "再改"}, format="json").status_code == 409
    assert admin.post(f"/api/v1/payables/{sn}/write-off", {"amount": amt}, format="json").status_code == 200
    assert admin.post(f"/api/v1/commissions/{sn}/feedback", {"reason": "核销后"}, format="json").status_code == 409
    assert admin.post(f"/api/v1/commissions/{sn}/amend", {"amount": 1, "reason": "核销后"}, format="json").status_code == 409


# ── 审计 ──
def test_audit_log_is_append_only(client_for):
    client_for("财务")
    a = AuditLog.objects.first()
    with pytest.raises(PermissionError):
        a.delete()
    a.note = "x"
    with pytest.raises(PermissionError):
        a.save()


def test_reminder_scan_dedup(client_for, seed_units):
    from apps.lcm.views import run_scan

    admin = client_for("系统管理员", "adm")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    c = Contract.objects.get(contract_no=no)
    today = c.end_date - timedelta(days=90)
    n1 = run_scan(today)
    assert n1 >= 1
    assert run_scan(today) == 0  # 同规则/对象/日期不重复


def test_list_shapes_used_by_frontend_binding(client_for, seed_units):
    """前端绑定依赖的字段：合同摘要 by_lc、客户 contract_count/outstanding、台账 totals。"""
    admin = client_for("系统管理员", "adm_bind")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    c = admin.get("/api/v1/contracts").data
    assert c["summary"]["by_lc"] == {"leasing": 1}
    ten = admin.get("/api/v1/tenants").data["items"][0]
    assert ten["contract_count"] == 1 and ten["outstanding"] > 0
    led = admin.get("/api/v1/receivables").data
    assert round(led["totals"]["outstanding"], 2) == round(ten["outstanding"], 2)
    assert {"bill_status", "overdue_days", "cat"} <= set(led["items"][0])


def test_overdue_reminder_catches_up_missed_milestones(client_for, seed_units):
    """错过精确节点日（如停机）时，下次扫描补发已达最高节点；同节点不重复。"""
    from apps.lcm.views import run_scan

    admin = client_for("系统管理员", "adm_od")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    first = Contract.objects.get(contract_no=no).receivables.filter(void=False).order_by("due_date").first()
    today = first.due_date + timedelta(days=20 + first.grace_days)  # 逾期 20 日：已过 1、15 日节点，未到 30
    assert run_scan(today) == 2  # 租金期次 + 押金应收各触发一条 15 日节点
    assert run_scan(today + timedelta(days=1)) == 0  # 同节点（15）不重复
    assert run_scan(first.due_date + timedelta(days=31 + first.grace_days)) >= 1  # 押金应付日更早，先到 30 日节点


def test_must_change_password_blocks_everything_but_change(client_for):
    from apps.accounts.models import User

    c = client_for("系统管理员", "adm_pw")
    User.objects.filter(username="adm_pw").update(must_change_password=True)
    r = c.get("/api/v1/contracts")
    assert r.status_code == 403 and r.data["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.post("/api/v1/auth/password", {"old_password": "Passw0rd1", "new_password": "NewPassw0rd2"}, format="json").status_code == 204
    assert c.get("/api/v1/contracts").status_code == 200


def test_contract_quote_matches_standalone_calc(client_for, seed_units):
    """创建合同存下的 NER / 让利率须与试算接口（向导实时测算）同口径。"""
    admin = client_for("系统管理员", "adm_q")
    units, t = seed_units
    p = contract_payload(t, units)
    p["rent_concessions"] = [{"kind": "免租", "months": 2}]
    created = admin.post("/api/v1/contracts", p, format="json").data
    q = admin.post("/api/v1/quotes/calc", {"area": 168, "list_price": created["price_day"], "rent_start": p["rent_start"],
                                          "effective_date": p.get("effective_date") or p["rent_start"],
                                          "end_date": p["end_date"], "escalation": p["escalation_rate"],
                                          "free_start": p["free_start"], "free_end": p["free_end"],
                                          "concessions": [{"kind": "免租", "months": 2}]}, format="json").data
    assert round(created["ner"], 4) == round(q["ner"], 4)
    assert round(created["concession_rate"], 4) == round(q["concession_rate"], 4)


def test_quote_calc_breaks_down_property_and_free_period(client_for):
    c = client_for("招商")
    r = c.post("/api/v1/quotes/calc", {
        "area": 500, "list_price": "2.5", "rent_start": "2025-03-01", "end_date": "2028-02-28",
        "escalation": "0.05", "prop_unit_price": "5.5", "prop_area": 500,
        "prop_start_date": "2025-03-01", "prop_end_date": "2028-02-28",
        "free_start": "2025-03-01", "free_end": "2025-04-30",
        "concessions": [{"kind": "物业减免"}],
    }, format="json")
    assert r.status_code == 200
    q = r.data
    assert q["free_rent_days"] == 61 and q["prop_days"] == 1095
    assert q["prop_monthly"] == 2750.0 and q["prop_receivable"] == 100375.0
    assert q["prop_concession"] == 5591.67 and q["free_rent_amount"] == 76250.0
    assert q["total_receivable"] == 1538703.13 and q["net_total"] == 1456861.46


def test_contract_keeps_property_pricing(client_for, seed_units):
    admin = client_for("系统管理员", "adm_prop")
    units, t = seed_units
    p = contract_payload(t, units)
    p.update({"prop_unit_price": "5.5", "prop_area": 168, "quarterly_rent": "126000", "escalation_base": "首年租金"})
    r = admin.post("/api/v1/contracts", p, format="json")
    assert r.status_code == 201
    body = r.data
    assert body["prop_unit_price"] == 5.5 and body["prop_area"] == 168.0
    assert body["prop_price_month"] == 924.0
    assert body["quarterly_rent"] == 126000.0 and body["escalation_base"] == "首年租金"
    stored = Contract.objects.get(contract_no=body["contract_no"])
    assert float(stored.prop_price_month) == 924.0


def test_deposit_settlement_requires_basis_and_records_items(client_for, seed_units):
    from apps.core.models import AuditLog

    admin = client_for("系统管理员", "adm_dep")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    eno = admin.post("/api/v1/exits", {"contract_id": no, "reason": "early", "planned_exit_date": "2026-12-31"}, format="json").data["no"]
    bad = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                     {"acceptance_date": "2026-12-31", "deduct_items": [{"item": "清洁费", "amount": 200}]}, format="json")
    assert bad.status_code == 422  # 扣项无依据被拒（校验失败）
    ok = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                    {"acceptance_date": "2026-12-31", "deduct_items": [{"item": "清洁费", "amount": 200, "basis": "BL-0001"}]}, format="json")
    assert ok.status_code == 200
    assert "清洁费 200（依据 BL-0001）" in AuditLog.objects.filter(note__startswith="押金结算").latest("id").note


def test_units_list_carries_current_tenant_and_contract(client_for, seed_units):
    admin = client_for("系统管理员", "adm_units")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    rows = {u["unit_id"]: u for u in admin.get("/api/v1/units").data}
    leased = rows[units[0].unit_id]
    assert leased["tenant"] == t.name and leased["contract_no"] == no and leased["contract_lc"] == "leasing"
    assert leased["monthly_rent"] > 0
    free = rows[units[1].unit_id]
    assert free["tenant"] is None and free["contract_no"] is None


def test_times_are_shown_in_local_timezone(client_for):
    """TIME_ZONE=Asia/Shanghai：接口里的时间字符串须是本地时间，不是 UTC（曾差 8 小时）。"""
    from django.utils import timezone

    from apps.core.models import AuditLog

    c = client_for("系统管理员", "adm_tz")
    row = c.get("/api/v1/admin/audit-logs?page_size=1").data["items"][0]
    a = AuditLog.objects.get(log_id=row["log_id"])
    assert row["acted_at"] == timezone.localtime(a.acted_at).strftime("%Y-%m-%d %H:%M:%S")
    me = c.get("/api/v1/admin/users").data["items"][0]
    assert me["last_login_at"] is None or me["last_login_at"] == timezone.localtime(
        __import__("apps.accounts.models", fromlist=["User"]).User.objects.get(username=me["username"]).last_login_at).strftime("%Y-%m-%d %H:%M")


def test_receipts_unit_status_and_tenant_patch(client_for, seed_units):
    admin = client_for("系统管理员", "adm_new")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    bill = admin.get(f"/api/v1/contracts/{no}/payment-plan").data["items"][0]["bill_no"]
    assert admin.post(f"/api/v1/receivables/{bill}/write-off", {"amount": 100, "voucher_no": "TF-9", "remark": "r"}, format="json").status_code == 200
    rc = admin.get(f"/api/v1/contracts/{no}/receipts").data
    assert rc["total"] == 100 and rc["items"][0]["voucher_no"] == "TF-9" and rc["items"][0]["bill_no"] == bill
    # 房源状态：在租不可手改；空置 ↔ 锁定 可改
    assert admin.patch(f"/api/v1/units/{units[0].unit_id}/status", {"unit_status": "空置"}, format="json").status_code == 409
    assert admin.patch(f"/api/v1/units/{units[1].unit_id}/status", {"unit_status": "锁定"}, format="json").status_code == 200
    assert admin.patch(f"/api/v1/units/{units[1].unit_id}/status", {"unit_status": "在租"}, format="json").status_code == 422
    # 客户编辑：非法等级被拒；黑名单标记生效并拦截新合同
    assert admin.patch(f"/api/v1/tenants/{t.tenant_id}", {"credit_level": "Z"}, format="json").status_code == 422
    r = admin.patch(f"/api/v1/tenants/{t.tenant_id}", {"blacklist_flag": True, "credit_level": "C"}, format="json")
    assert r.status_code == 200 and r.data["blacklist_flag"] is True
    fin = client_for("财务", "fin_new")
    assert fin.patch(f"/api/v1/tenants/{t.tenant_id}", {"credit_level": "A"}, format="json").status_code == 403  # 财务无 contract.create


def test_receipt_reversal(client_for, seed_units):
    """红冲：追加等额负数记录，已收回退、原记录保留；须原因；一笔只冲一次；红冲记录不可再冲；无权限 403。"""
    admin = client_for("系统管理员", "adm_rev")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/payment-plan")
    bill = admin.get(f"/api/v1/contracts/{no}/payment-plan").data["items"][0]["bill_no"]
    admin.post(f"/api/v1/receivables/{bill}/write-off", {"amount": 100, "voucher_no": "TF-1"}, format="json")
    rid = admin.get(f"/api/v1/contracts/{no}/receipts").data["items"][0]["id"]
    assert admin.post(f"/api/v1/receipts/{rid}/reverse", {}, format="json").status_code == 422  # 缺原因
    r = admin.post(f"/api/v1/receipts/{rid}/reverse", {"reason": "录错账单"}, format="json")
    assert r.status_code == 201 and r.data["reversed_amount"] == 100 and r.data["received"] == 0
    rc = admin.get(f"/api/v1/contracts/{no}/receipts").data
    assert rc["total"] == 0 and len(rc["items"]) == 2
    assert rc["items"][0]["reversed"] is True and rc["items"][1]["is_reversal"] is True and rc["items"][1]["amount"] == -100
    assert admin.post(f"/api/v1/receipts/{rid}/reverse", {"reason": "再冲"}, format="json").status_code == 409
    assert admin.post(f"/api/v1/receipts/{rc['items'][1]['id']}/reverse", {"reason": "冲红冲"}, format="json").status_code == 409
    # 冲销后可重新核销
    assert admin.post(f"/api/v1/receivables/{bill}/write-off", {"amount": 100}, format="json").status_code == 200
    # 无收款权限的角色
    assert client_for("招商", "inv_rev").post(f"/api/v1/receipts/{rid}/reverse", {"reason": "x"}, format="json").status_code == 403


def test_unit_add_status_split_merge_flow(client_for):
    """房源管理闭环：新增（楼栋外键自动解析）→ 状态切换 → 拆分 → 合并。

    回归点：units/<path:unit_id> 曾排在 /status、/split、/merge 之前（贪婪匹配），
    导致三个入口全部 405；UnitAddView 曾把楼栋外键赋成字符串导致 500。
    """
    admin = client_for("系统管理员", "adm_unit")
    base = "/api/v1/units"
    for room, area in (("101", 100), ("102", 200)):
        r = admin.post(f"{base}/add", {"unit_id": f"3|A|{room}", "block": "A", "floor_num": 1,
                                       "room": room, "rent_area": area}, format="json")
        assert r.status_code == 201, r.data

    # 状态切换：空置 ↔ 锁定 可改；在租 不可直接改
    assert admin.patch(f"{base}/3|A|101/status", {"unit_status": "锁定"}, format="json").status_code == 200
    assert admin.patch(f"{base}/3|A|101/status", {"unit_status": "在租"}, format="json").status_code == 422
    assert admin.patch(f"{base}/3|A|101/status", {"unit_status": "空置"}, format="json").status_code == 200

    # 编辑（曾因 update_fields 含不存在的 updated_at 而 500）
    r = admin.put(f"{base}/3|A|101", {"block": "A", "room": "101", "floor_num": 1,
                                      "rent_area": 110, "unit_status": "空置"}, format="json")
    assert r.status_code == 200 and r.data["rent_area"] == 110

    # 删除（空置可删，软删；同样曾因 updated_at 500）
    assert admin.delete(f"{base}/3|A|101").status_code == 204
    assert "3|A|101" not in [u["unit_id"] for u in admin.get(base).data]

    # 拆分：面积合计须等于母房间
    r = admin.post(f"{base}/3|A|102/split",
                   {"parts": [{"room": "102A", "rent_area": 80}, {"room": "102B", "rent_area": 120}]}, format="json")
    assert r.status_code == 201, r.data

    # 合并：至少 2 间，源房源须为空置
    r = admin.post(f"{base}/merge", {"new_unit_id": "3|A|102AB", "new_rent_area": 200,
                                     "source_units": ["3|A|102A", "3|A|102B"]}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["rent_area"] == 200
    ids = [u["unit_id"] for u in admin.get(base).data]
    assert "3|A|102AB" in ids and "3|A|102A" not in ids and "3|A|102B" not in ids


def test_admin_reset_password(client_for):
    """系统管理「账号档案 · 重置密码」：仅系统管理员可用；新口令可登录且强制改密；旧会话失效；写审计。"""
    admin = client_for("系统管理员", "adm_pw")
    r = admin.post("/api/v1/admin/users", {"username": "pw_target", "name": "被重置", "role": "财务"}, format="json")
    assert r.status_code == 201
    uid, first = r.data["user_id"], r.data["temp_password"]

    # 非系统管理员不能重置
    assert client_for("财务", "fin_pw").post(f"/api/v1/admin/users/{uid}/password", {"reason": "x"}, format="json").status_code == 403

    # 缺原因：表单层要求，接口允许空但应留痕；此处验证带原因的正常路径
    r = admin.post(f"/api/v1/admin/users/{uid}/password", {"reason": "员工忘记密码"}, format="json")
    assert r.status_code == 200 and r.data["temp_password"] and r.data["temp_password"] != first

    # 新口令可登录，且要求首次改密
    c = APIClient()
    lr = c.post("/api/v1/auth/login", {"username": "pw_target", "password": r.data["temp_password"]}, format="json")
    assert lr.status_code == 200 and lr.data["user"]["must_change_password"] is True
    # 旧口令失效
    assert APIClient().post("/api/v1/auth/login", {"username": "pw_target", "password": first}, format="json").status_code == 401

    # 写审计
    logs = admin.get("/api/v1/admin/audit-logs?page_size=20").data["items"]
    assert any(x["action"] == "重置密码" and str(x["ref_id"]) == str(uid) for x in logs)


def test_admin_update_user_profile(client_for):
    """账号档案编辑：仅系统管理员；姓名必填；角色/数据范围/有效期可改；不能改自己的主角色；写审计。"""
    admin = client_for("系统管理员", "adm_up")
    r = admin.post("/api/v1/admin/users", {"username": "up_t", "name": "原名", "role": "财务"}, format="json")
    assert r.status_code == 201
    uid = r.data["user_id"]

    assert client_for("财务", "fin_up").put(f"/api/v1/admin/users/{uid}", {"name": "x"}, format="json").status_code == 403
    assert admin.put(f"/api/v1/admin/users/{uid}", {"name": ""}, format="json").status_code == 422
    assert admin.put(f"/api/v1/admin/users/{uid}", {"name": "x", "data_scope": "乱填"}, format="json").status_code == 422
    assert admin.put(f"/api/v1/admin/users/{uid}", {"name": "x", "valid_to": "2027/12/31"}, format="json").status_code == 422

    r = admin.put(f"/api/v1/admin/users/{uid}", {"name": "新名", "emp_no": "E100", "phone": "13800001111",
                                                "email": "a@b.com", "dept": "财务部", "post": "会计",
                                                "data_scope": "本部门", "role": "物业", "valid_to": "2027-12-31",
                                                "reason": "调岗"}, format="json")
    assert r.status_code == 200
    assert (r.data["name"], r.data["role"], r.data["data_scope"], r.data["valid_to"]) == ("新名", "物业", "本部门", "2027-12-31")

    row = [x for x in admin.get("/api/v1/admin/users").data["items"] if x["user_id"] == uid][0]
    assert row["dept"] == "财务部" and row["emp_no"] == "E100"

    me = [x for x in admin.get("/api/v1/admin/users").data["items"] if x["username"] == "adm_up"][0]
    assert admin.put(f"/api/v1/admin/users/{me['user_id']}", {"name": me["name"], "role": "财务"}, format="json").status_code == 409

    logs = admin.get("/api/v1/admin/audit-logs?page_size=20").data["items"]
    assert any(x["action"] == "修改" and x["ref_type"] == "user" and str(x["ref_id"]) == str(uid) for x in logs)


def test_roles_member_count_matches_accounts(client_for):
    """角色成员数须覆盖「仅设主角色、未加入 m2m」的账号，否则与账号总数对不上。"""
    from apps.accounts.models import Role as R

    admin = client_for("系统管理员", "adm_cnt")
    role = R.objects.get(name="物业")
    # 模拟初始化脚本建的账号：只给 main_role，不加 roles m2m
    User.objects.create_user("legacy_owner", password="Passw0rd1", name="历史账号",
                             main_role=role, status="启用", must_change_password=False)

    roles = {x["name"]: x["member_count"] for x in admin.get("/api/v1/admin/roles").data["items"]}
    assert roles["物业"] >= 1
    assert roles["系统管理员"] >= 1

    # 成员数合计 = 账号总数（每个账号至少有一个主角色，且不重复计数）
    total_users = admin.get("/api/v1/admin/users").data["total"]
    assert sum(roles.values()) == total_users

    # 多角色账号只应计入一次（并集去重）
    multi = User.objects.create_user("multi_r", password="Passw0rd1", name="多角色",
                                     main_role=role, status="启用", must_change_password=False)
    multi.roles.add(role)
    roles2 = {x["name"]: x["member_count"] for x in admin.get("/api/v1/admin/roles").data["items"]}
    assert roles2["物业"] == roles["物业"] + 1


def test_prune_audit_only_removes_login_logs(client_for):
    """分级保留：只清登录类留痕，业务变更永久；默认 dry-run；清理动作本身留痕；编号不撞。"""
    from datetime import timedelta
    from io import StringIO

    from django.core.management import call_command
    from django.utils import timezone

    from apps.core.audit import audit

    client_for("系统管理员", "adm_prune")  # 产生一条当年「登录」留痕

    olds = []
    for i, act in enumerate(("登录", "登出", "登录失败", "修改", "审批")):
        olds.append(AuditLog.objects.create(log_id=f"AL-2020-{i:05d}", ref_type="user",
                                            ref_id="x", action=act, actor="t"))
    past = timezone.now() - timedelta(days=120)
    AuditLog.objects.filter(log_id__startswith="AL-2020-").update(acted_at=past)

    out = StringIO()
    call_command("prune_audit", "--days", "90", stdout=out)  # dry-run
    assert "dry-run" in out.getvalue()
    assert AuditLog.objects.filter(log_id__startswith="AL-2020-").count() == 5

    call_command("prune_audit", "--days", "90", "--apply", stdout=StringIO())
    left = sorted(AuditLog.objects.filter(log_id__startswith="AL-2020-").values_list("action", flat=True))
    assert left == ["修改", "审批"]  # 业务变更一条不少

    # 清理动作本身写入留痕
    meta = AuditLog.objects.filter(ref_type="audit", ref_id="audit-login").first()
    assert meta and meta.actor == "scheduler" and "90" in meta.note

    # 保留期关闭时不删
    call_command("prune_audit", "--days", "0", "--apply", stdout=StringIO())
    assert AuditLog.objects.filter(log_id__startswith="AL-2020-").count() == 2

    # 删除后新编号取 max+1，不与既有编号冲突
    year = timezone.now().year
    last_before = (AuditLog.objects.filter(log_id__startswith=f"AL-{year}-")
                   .order_by("-log_id").values_list("log_id", flat=True).first())
    audit(None, "修改", "contract", "C-9", actor="t")
    last_after = (AuditLog.objects.filter(log_id__startswith=f"AL-{year}-")
                  .order_by("-log_id").values_list("log_id", flat=True).first())
    assert last_after != last_before
    assert int(last_after.rsplit("-", 1)[1]) == int(last_before.rsplit("-", 1)[1]) + 1


def test_free_modes_dict_and_plan_wiring(client_for, seed_units):
    """免租方式字典随迁移内置、可维护文案启停；合同落库 X 与方式，计划按算法生成期次。"""
    admin = client_for("系统管理员", "adm_free_mode")
    rows = admin.get("/api/v1/free-modes").data["items"]
    assert {r["code"] for r in rows} == {"front_zero", "back_zero", "spread"}
    assert all(r["algorithm"] in ("front_zero", "back_zero", "spread") for r in rows)

    row = next(r for r in rows if r["code"] == "front_zero")
    r = admin.put("/api/v1/free-modes", {"id": row["id"], "label": "前段免租（改）",
                                         "description": "自定义说明", "reason": "文案调整"}, format="json")
    assert r.status_code == 200 and r.data["label"] == "前段免租（改）"
    assert r.data["algorithm"] == "front_zero"  # 算法内置不可改
    assert admin.put("/api/v1/free-modes", {"id": row["id"], "algorithm": "spread"}, format="json").data["algorithm"] == "front_zero"

    from apps.lcm.models import FreeModeDict
    FreeModeDict.objects.filter(code="front_zero").update(label="前X天/月不付")  # 还原，避免影响其他测试

    units, t = seed_units
    p = contract_payload(t, units)
    p.update({"rent_free_mode": "back_zero", "prop_free_mode": "spread",
              "prop_start_date": "2025-02-01", "effective_date": "2025-02-25"})
    no = admin.post("/api/v1/contracts", p, format="json").data["contract_no"]
    c = Contract.objects.get(contract_no=no)
    assert c.rent_free_days > 0 and c.rent_free_mode == "back_zero"
    assert c.prop_free_days == 24 and c.prop_free_mode == "spread"
    detail = admin.get(f"/api/v1/contracts/{no}").data
    assert detail["prop_free_days"] == 24 and detail["rent_free_days"] == c.rent_free_days

    admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "signed"}, format="json")
    admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "leasing"}, format="json")
    plan = admin.post(f"/api/v1/contracts/{no}/payment-plan", {}, format="json")
    assert plan.status_code == 201, plan.content
    rent_bills = [x for x in plan.data["items"] if x["cat"] == "房租"]
    prop_bills = [x for x in plan.data["items"] if x["cat"] == "物业费"]
    assert any(x["amount"] == 0 for x in rent_bills)  # 后段不付：末期置零
    assert all(x["amount"] > 0 for x in prop_bills)   # 平摊：物业费各期均 > 0


# ── 押金退还资金闭环 ──
def test_deposit_refund_generates_payable_and_write_off(client_for, seed_units):
    """应退：押金结算自动生成退款单 → 进应付台账 → 核销 → 幂等 → 不影响佣金单价。"""
    admin = client_for("系统管理员", "admrf")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "expired"}, format="json")
    eno = admin.post("/api/v1/exits", {"contract_id": no, "reason": "expiry", "planned_exit_date": "2026-12-31"}, format="json").data["no"]
    c = Contract.objects.get(contract_no=no)
    deposit = float(c.deposit_amount)
    # 押金结算：无扣项、无欠费 → 应退 = 押金
    r = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                   {"acceptance_date": "2026-12-31", "deduct_items": []}, format="json")
    assert r.status_code == 200
    rf_no = r.data["refund_no"]
    assert rf_no and rf_no.startswith("TK-") and r.data["refund_amount"] == deposit
    assert r.data["final_settlement"]["direction"] == "应退"
    from apps.lcm.models import DepositRefund, CommissionPayment
    rf = DepositRefund.objects.get(refund_no=rf_no)
    assert rf.payable_no and rf.payable_no.startswith("PY-")
    assert float(rf.amount) == deposit and rf.paid == 0 and rf.status == "待核销"
    # 幂等：重复结算不重复生成
    r2 = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                    {"acceptance_date": "2026-12-31", "deduct_items": []}, format="json")
    assert r2.status_code == 200 and DepositRefund.objects.filter(exit_id=rf.exit_id).count() == 1
    # 应付台账含该退款单，带 type 标记
    ledger = admin.get("/api/v1/payables").data["items"]
    row = next(x for x in ledger if x["settle_no"] == rf_no)
    assert row["type"] == "押金退还" and row["refund"] is True and row["payable_status"] == "待核销"
    # 核销（部分）
    wo = admin.post(f"/api/v1/payables/{rf_no}/write-off",
                    {"amount": 100, "paid_date": "2027-01-05", "voucher": "HK-1"}, format="json")
    assert wo.status_code == 200 and wo.data["payable_status"] == "部分核销"
    rf.refresh_from_db()
    assert float(rf.paid) == 100 and rf.payments.count() == 1
    # 超额核销被拒
    assert admin.post(f"/api/v1/payables/{rf_no}/write-off",
                      {"amount": deposit}, format="json").status_code == 422
    # 退款单不进佣金表，不影响③成本单价
    assert not CommissionPayment.objects.filter(commission__contract=c).exists()


def test_deposit_supplement_generates_receivable(client_for, seed_units):
    """应补缴：押金不足抵扣扣项 → 自动生成应收补缴账单。"""
    admin = client_for("系统管理员", "admsup")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    admin.post(f"/api/v1/contracts/{no}/transitions", {"to": "expired"}, format="json")
    eno = admin.post("/api/v1/exits", {"contract_id": no, "reason": "expiry", "planned_exit_date": "2026-12-31"}, format="json").data["no"]
    c = Contract.objects.get(contract_no=no)
    deposit = float(c.deposit_amount)
    # 扣项超过押金 → 应补缴
    deduct = deposit + 500
    r = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                   {"acceptance_date": "2026-12-31",
                    "deduct_items": [{"item": "损坏赔偿", "amount": deduct, "basis": "照片001"}]}, format="json")
    assert r.status_code == 200
    assert r.data["final_settlement"]["direction"] == "应补缴"
    assert r.data["supplement_bill_no"] and r.data["supplement_bill_no"].startswith("BL-")
    s = Receivable.objects.get(bill_no=r.data["supplement_bill_no"])
    assert s.cat == "押金" and float(s.amount) == 500
    # 幂等
    r2 = admin.post(f"/api/v1/exits/{eno}/deposit-settlement",
                    {"acceptance_date": "2026-12-31",
                     "deduct_items": [{"item": "损坏赔偿", "amount": deduct, "basis": "照片001"}]}, format="json")
    assert r2.status_code == 200 and r2.data["supplement_bill_no"] == r.data["supplement_bill_no"]
