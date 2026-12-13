"""基础数据（合作主体 / 收款账号 / 税率）与合同明细绑定、应收台账快照。"""
from decimal import Decimal

import pytest

from apps.core.models import AuditLog
from apps.lcm.models import BankAccount, Contract, Entity, Receivable, TaxRate
from tests.test_changes import setup_contract


def _seed_master(admin):
    e = admin.post("/api/v1/entities", {"credit_code": "91310000MA1K90001X", "legal_entity": "甲方置业", "tax_point": 6}, format="json")
    assert e.status_code == 201, e.content
    entity = Entity.objects.get(pk=e.data["id"])
    a = admin.post("/api/v1/bank-accounts", {"entity_id": entity.id, "bank": "工商银行", "account_name": "甲方置业",
                                             "bank_account": "6222021234567890123", "is_default": True}, format="json")
    assert a.status_code == 201, a.content
    account = BankAccount.objects.get(pk=a.data["id"])
    t = admin.post("/api/v1/tax-rates", {"code": "T6", "label": "增值税 6%", "rate": 6}, format="json")
    assert t.status_code == 201, t.content
    return entity, account, TaxRate.objects.get(pk=t.data["id"])


def test_contract_create_persists_billing_step(client_for, seed_units):
    """新建合同第 1 步的合作主体 / 收款账号 / 税率 / 是否开票须落库为合同快照。"""
    from tests.test_api import contract_payload

    admin = client_for("系统管理员", "adm_wizard")
    entity, account, rate = _seed_master(admin)
    units, t = seed_units
    p = contract_payload(t, units)
    p.update({"entity_id": entity.id, "account_id": account.id, "tax_rate_id": rate.id, "need_invoice": True})
    r = admin.post("/api/v1/contracts", p, format="json")
    assert r.status_code == 201, r.content
    d = r.data
    assert d["entity_id"] == entity.id and d["entity_name"] == "甲方置业"
    assert d["account_id"] == account.id and d["account_tail"] == "0123"
    assert d["tax_rate_id"] == rate.id and abs(d["tax_point"] - 0.06) < 1e-9
    assert d["need_invoice"] is True
    assert Contract.objects.get(contract_no=d["contract_no"]).need_invoice is True

    # 保存草稿同样带入第 1 步结算信息
    draft = contract_payload(t, units)
    draft.update({"entity_id": entity.id, "account_id": account.id, "tax_rate_id": rate.id,
                  "need_invoice": False, "is_draft": True})
    dr = admin.post("/api/v1/contracts", draft, format="json")
    assert dr.status_code == 201, dr.content
    assert dr.data["need_invoice"] is False and dr.data["entity_id"] == entity.id

    # 收款账号必须属于所选合作主体
    e2 = admin.post("/api/v1/entities", {"credit_code": "91310000MA1K90002X", "legal_entity": "乙方置业", "tax_point": 5}, format="json")
    a2 = admin.post("/api/v1/bank-accounts", {"entity_id": e2.data["id"], "bank": "建设银行", "account_name": "乙方置业",
                                              "bank_account": "6222021234567890999", "is_default": True}, format="json")
    bad = contract_payload(t, units)
    bad.update({"entity_id": entity.id, "account_id": a2.data["id"]})
    assert admin.post("/api/v1/contracts", bad, format="json").status_code == 422


def test_master_crud_disable_no_delete(client_for):
    admin = client_for("系统管理员", "adm_md")
    zs = client_for("招商", "zs_md")
    entity, account, rate = _seed_master(admin)

    # 只读：所有角色都能看选项；脱敏账号，不回全文
    assert zs.get("/api/v1/entities").status_code == 200
    listed = zs.get("/api/v1/bank-accounts").data["items"][0]
    assert listed["account_tail"] == "0123" and "6222021234567890" not in str(listed)
    assert zs.get("/api/v1/tax-rates").data["items"][0]["rate"] == 6
    # 写：招商无权
    assert zs.post("/api/v1/entities", {}, format="json").status_code == 403
    assert zs.put(f"/api/v1/tax-rates/{rate.id}", {"rate": 9}, format="json").status_code == 403

    # 编辑 + 停用（PUT 承载停用，不提供 DELETE）
    assert admin.put(f"/api/v1/entities/{entity.id}", {"legal_entity": "甲方置业（更名）"}, format="json").status_code == 200
    assert admin.put(f"/api/v1/bank-accounts/{account.id}", {"is_valid": False}, format="json").status_code == 200
    assert admin.put(f"/api/v1/tax-rates/{rate.id}", {"rate": 9, "is_valid": False}, format="json").data["rate"] == 9
    entity.refresh_from_db(); account.refresh_from_db(); rate.refresh_from_db()
    assert entity.legal_entity == "甲方置业（更名）" and not account.is_valid and not rate.is_valid
    assert float(rate.rate) == 0.09
    for path in (f"/api/v1/entities/{entity.id}", f"/api/v1/bank-accounts/{account.id}", f"/api/v1/tax-rates/{rate.id}"):
        assert admin.delete(path).status_code == 405  # 前端不可删除，后端也不注册 DELETE
    assert AuditLog.objects.filter(ref_type="entity", action="修改").exists()
    assert AuditLog.objects.filter(ref_type="tax_rate", action="修改").exists()


def test_validation(client_for):
    admin = client_for("系统管理员", "adm_mv")
    entity, account, rate = _seed_master(admin)
    assert admin.post("/api/v1/entities", {"credit_code": entity.credit_code, "legal_entity": "x"}, format="json").status_code == 422
    assert admin.post("/api/v1/tax-rates", {"code": "T6", "label": "x", "rate": 6}, format="json").status_code == 422
    assert admin.post("/api/v1/tax-rates", {"code": "T9", "label": "x", "rate": 101}, format="json").status_code == 422
    assert admin.post("/api/v1/bank-accounts", {"entity_id": entity.id, "bank": "x", "account_name": "x",
                                                "bank_account": account.bank_account}, format="json").status_code == 422
    assert admin.patch("/api/v1/contracts/C-NOPE/billing", {"entity_id": entity.id}, format="json").status_code == 404


def test_contract_binding_and_ledger_snapshot(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units, plan=False)
    entity, account, rate = _seed_master(admin)

    # 停用后不可绑定
    admin.put(f"/api/v1/tax-rates/{rate.id}", {"is_valid": False}, format="json")
    r = admin.patch(f"/api/v1/contracts/{no}/billing", {"tax_rate_id": rate.id}, format="json")
    assert r.status_code == 422
    admin.put(f"/api/v1/tax-rates/{rate.id}", {"is_valid": True}, format="json")

    # 绑定三项；账号须属于主体
    r = admin.patch(f"/api/v1/contracts/{no}/billing", {"entity_id": entity.id, "account_id": account.id,
                                                        "tax_rate_id": rate.id, "reason": "主体账号落地"}, format="json")
    assert r.status_code == 200, r.content
    assert r.data["entity_name"] == "甲方置业" and r.data["account_tail"] == "0123" and abs(r.data["tax_point"] - 0.06) < 1e-9
    assert AuditLog.objects.filter(ref_type="contract", ref_id=no, note__contains="主体账号落地").exists()

    # 主体更名 / 停用后，合同与账单快照不追溯
    admin.put(f"/api/v1/entities/{entity.id}", {"legal_entity": "新名字", "is_valid": False}, format="json")
    admin.put(f"/api/v1/bank-accounts/{account.id}", {"bank": "招商银行"}, format="json")
    c = Contract.objects.get(contract_no=no)
    assert c.entity_name == "甲方置业" and c.account_tail == "0123"

    # 生成计划后账单携带主体快照，台账接口可读
    assert admin.post(f"/api/v1/contracts/{no}/payment-plan").status_code == 201
    b = Receivable.objects.filter(contract=c, void=False).first()
    assert b.entity_name == "甲方置业" and b.entity_credit_code == entity.credit_code
    row = admin.get("/api/v1/receivables?page_size=200").data["items"][0]
    assert row["entity_name"] == "甲方置业" and row["account_id"] == "**** **** 0123" and abs(row["tax_point"] - 0.06) < 1e-9

    # 导出含主体/账号/税率列，且支持主体筛选
    resp = admin.get("/api/v1/exports/ledger", {"entity_name": "甲方置业"})
    assert resp.status_code == 200
    head = resp.content.decode("utf-8", "ignore").split("\r\n")[0] if False else None  # xlsx 二进制，改由 openpyxl 读
    import io
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(resp.content)).active
    assert "合作主体" in [c.value for c in ws[1]] and "税率（开票信息）" in [c.value for c in ws[1]]
    assert "应收（不含税）" in [c.value for c in ws[1]] and "未收（不含税）" in [c.value for c in ws[1]]
    assert ws.max_row >= 2
    resp2 = admin.get("/api/v1/exports/ledger", {"entity_name": "不存在的主体"})
    ws2 = openpyxl.load_workbook(io.BytesIO(resp2.content)).active
    assert ws2.max_row == 1


def test_amount_fields_are_tax_exclusive(client_for, seed_units):
    """合同与账单统一声明金额口径为不含税；不再暴露含税开关。"""
    admin, no = setup_contract(client_for, seed_units, plan=False)
    c = admin.get(f"/api/v1/contracts/{no}").data
    assert c["amount_basis"] == "不含税"
    assert "tax_included" not in c

    r = admin.post(f"/api/v1/contracts/{no}/payment-plan")
    assert r.status_code == 201, r.content
    bill = r.data["items"][0]
    assert bill["amount_basis"] == "不含税"
    assert admin.get("/api/v1/receivables").data["items"][0]["amount_basis"] == "不含税"


def test_invoice_flag_defaults_yes_and_no_forces_zero_tax(client_for, seed_units):
    """默认开票；开票按所选税率，不开票则税率固定 0% 且不生成税金账单。"""
    from tests.test_api import contract_payload

    admin = client_for("系统管理员", "adm_inv")
    entity, account, rate = _seed_master(admin)
    units, t = seed_units

    # 未显式传 need_invoice → 默认开票；未选税率则取主体默认
    p = contract_payload(t, units)
    p.update({"entity_id": entity.id, "account_id": account.id})
    d = admin.post("/api/v1/contracts", p, format="json").data
    assert d["need_invoice"] is True and abs(d["tax_point"] - 0.06) < 1e-9

    # 显式不开票 + 所选税率：税率被忽略，固定 0%
    p2 = contract_payload(t, units)
    p2.update({"entity_id": entity.id, "account_id": account.id,
               "tax_rate_id": rate.id, "need_invoice": False})
    d2 = admin.post("/api/v1/contracts", p2, format="json").data
    assert d2["need_invoice"] is False and d2["tax_point"] == 0
    assert d2["tax_rate_id"] is None
    assert admin.post(f"/api/v1/contracts/{d2['contract_no']}/payment-plan").status_code == 201
    assert Receivable.objects.filter(contract__contract_no=d2["contract_no"], cat="税金", void=False).count() == 0

    # 明细编辑切为不开票：税率同步归零
    r = admin.patch(f"/api/v1/contracts/{d['contract_no']}/billing",
                    {"need_invoice": False, "reason": "改不开票"}, format="json")
    assert r.status_code == 200 and r.data["need_invoice"] is False and r.data["tax_point"] == 0


def test_each_rent_bill_gets_tax_bill(client_for, seed_units):
    """每条房租按税率快照生成一条「税金」应收，且计入计划合计。"""
    admin, no = setup_contract(client_for, seed_units, plan=False)
    rate = TaxRate.objects.create(code="T6-P", label="增值税 6%", rate=Decimal("0.06"), is_valid=True)
    assert admin.patch(f"/api/v1/contracts/{no}/billing",
                       {"tax_rate_id": rate.id, "reason": "绑定税率生成税金"}, format="json").status_code == 200

    r = admin.post(f"/api/v1/contracts/{no}/payment-plan")
    assert r.status_code == 201, r.content
    rent = [x for x in r.data["items"] if x["cat"] == "房租"]
    tax = [x for x in r.data["items"] if x["cat"] == "税金"]
    positive_rent = [x for x in rent if x["amount"] > 0]  # 免租期单独成期且金额为 0，不生成税金
    assert len(positive_rent) == len(tax)
    for rent_row, tax_row in zip(positive_rent, tax):
        assert tax_row["period_from"] == rent_row["period_from"]
        assert tax_row["period_to"] == rent_row["period_to"]
        assert tax_row["due_date"] == rent_row["due_date"]
        assert tax_row["bill_no"].startswith("BL-T")
        assert tax_row["amount"] == pytest.approx(round(rent_row["amount"] * 0.06, 2))

    c = Contract.objects.get(contract_no=no)
    assert float(c.plan_total) == pytest.approx(sum(x["amount"] for x in r.data["items"]))
    assert Receivable.objects.filter(contract=c, cat="税金", void=False).count() == len(tax)
    assert any(x["cat"] == "税金" for x in admin.get("/api/v1/receivables?page_size=200").data["items"])


def test_admin_can_adjust_master_permission_by_role(client_for):
    """基础数据权限由管理员按角色配置；调整后即时生效于接口。"""
    from apps.accounts.models import Role

    admin = client_for("系统管理员", "adm_master_perm")
    zs = client_for("招商", "zs_master_perm")
    assert zs.get("/api/v1/entities").status_code == 200
    assert zs.post("/api/v1/entities", {"credit_code": "91310000MA1K90009X", "legal_entity": "招商主体"}, format="json").status_code == 403

    role = Role.objects.get(name="招商")
    r = admin.put(f"/api/v1/admin/roles/{role.id}/permissions",
                  {"items": [{"code": "master.manage", "level": "full"}], "reason": "招商维护基础数据"}, format="json")
    assert r.status_code == 200, r.content
    assert zs.post("/api/v1/entities", {"credit_code": "91310000MA1K90009X", "legal_entity": "招商主体"}, format="json").status_code == 201

    r = admin.put(f"/api/v1/admin/roles/{role.id}/permissions",
                  {"items": [{"code": "master.manage", "level": "none"}], "reason": "收回基础数据权限"}, format="json")
    assert r.status_code == 200, r.content
    assert zs.get("/api/v1/entities").status_code == 403
    assert AuditLog.objects.filter(action="授权", note__contains="基础数据").exists()


def test_pay_terms_master_drives_deposit_and_bill(client_for, seed_units):
    """付款方式在基础数据维护；押金月数由后端配置决定，并生成押金应收。"""
    from tests.test_api import contract_payload

    admin = client_for("系统管理员", "adm_pt")
    zs = client_for("招商", "zs_pt")
    units, t = seed_units

    listed = zs.get("/api/v1/pay-terms").data["items"]
    assert any(x["code"] == "押三付三" and x["deposit_months"] == 3 and x["cycle_months"] == 3 for x in listed)

    r = admin.post("/api/v1/pay-terms", {"code": "押二付二", "deposit_months": 2, "cycle_months": 2,
                                          "reason": "新增常用付款方式"}, format="json")
    assert r.status_code == 201, r.content
    item_id = r.data["id"]
    assert admin.post("/api/v1/pay-terms", {"code": "押二付二", "deposit_months": 2, "cycle_months": 2}, format="json").status_code == 422
    assert admin.post("/api/v1/pay-terms", {"code": "乱写", "deposit_months": 2, "cycle_months": 2}, format="json").status_code == 422
    assert admin.post("/api/v1/pay-terms", {"code": "押三付一", "deposit_months": 2, "cycle_months": 1}, format="json").status_code == 422
    assert zs.post("/api/v1/pay-terms", {"code": "押一付一", "deposit_months": 1, "cycle_months": 1}, format="json").status_code == 403
    assert admin.put("/api/v1/pay-terms", {"id": item_id, "is_active": False, "reason": "停用"}, format="json").status_code == 200
    assert not next(x for x in admin.get("/api/v1/pay-terms").data["items"] if x["id"] == item_id)["is_active"]
    assert AuditLog.objects.filter(ref_type="pay_terms", note__contains="停用").exists()

    # 前端即使传入覆盖值，押金月数仍以后端付款方式为准
    p = contract_payload(t, units)
    p["pay_terms"], p["deposit_months"] = "押一付一", 9
    created = admin.post("/api/v1/contracts", p, format="json")
    assert created.status_code == 201, created.content
    assert created.data["deposit_months"] == 1
    assert abs(created.data["deposit_amount"] - created.data["monthly_rent"]) < 0.01

    no = created.data["contract_no"]
    Contract.objects.filter(contract_no=no).update(lc="leasing")
    plan = admin.post(f"/api/v1/contracts/{no}/payment-plan")
    assert plan.status_code == 201
    deposit = [b for b in plan.data["items"] if b["cat"] == "押金"]
    assert len(deposit) == 1 and abs(deposit[0]["amount"] - created.data["deposit_amount"]) < 0.01
