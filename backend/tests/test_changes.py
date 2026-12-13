"""变更单（补充协议）与收款计划逐期编辑。"""
from datetime import timedelta

from django.utils import timezone

from apps.lcm.models import Change, Contract, Receivable
from tests.test_api import make_leasing


def setup_contract(client_for, seed_units, plan=True):
    admin = client_for("系统管理员", "adm_c")
    units, t = seed_units
    no = make_leasing(admin, t, units)
    if plan:
        assert admin.post(f"/api/v1/contracts/{no}/payment-plan").status_code == 201
    return admin, no


def bills(no):
    return list(Receivable.objects.filter(contract__contract_no=no, void=False).order_by("seq"))


def new_change(zs, no, type_, after, eff, doc="XY-2026-01", **extra):
    return zs.post(f"/api/v1/contracts/{no}/changes", {"type": type_, "after": after, "effective_at": eff, "doc_ref": doc, **extra}, format="json")


def test_create_validations(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c1")
    c = Contract.objects.get(contract_no=no)
    ok = new_change(zs, no, "租金", {"monthly_rent": 9000}, "2026-01-01")
    assert ok.status_code == 201 and ok.data["status"] == "draft" and ok.data["no"].startswith("CH-")
    ba = ok.data["before_after"]
    assert ba["monthly_rent"]["before"] == float(c.monthly_rent) and ba["monthly_rent"]["after"] == 9000.0 and ba["price_day"]["after"] > 0
    assert new_change(zs, no, "房号", {}, "2026-01-01").status_code == 422                       # 未知类型
    assert new_change(zs, no, "租金", {"monthly_rent": -1}, "2026-01-01").status_code == 422
    assert new_change(zs, no, "租金", {"monthly_rent": 9000}, "").status_code == 422             # 租金须填生效日
    assert new_change(zs, no, "租金", {"monthly_rent": 9000}, "2020-01-01").status_code == 422   # 生效日须在租期内
    assert new_change(zs, no, "付款", {"pay_terms": "押三付三"}, "2026-01-01").status_code == 422  # 与现有相同
    assert new_change(zs, no, "付款", {"pay_terms": "乱写"}, "2026-01-01").status_code == 422
    assert new_change(zs, no, "租期", {"end_date": str(c.end_date)}, "").status_code == 422
    assert new_change(zs, no, "用途", {"remark": ""}, "").status_code == 422
    assert client_for("财务", "fin_c1").post(f"/api/v1/contracts/{no}/changes", {"type": "用途", "after": {"remark": "x"}}, format="json").status_code == 403


def test_only_active_contracts_can_be_changed(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units, plan=False)
    Contract.objects.filter(contract_no=no).update(lc="draft")
    r = new_change(client_for("招商", "zs_c2"), no, "用途", {"remark": "x"}, "")
    assert r.status_code == 422 and "仅在租" in r.data["message"]


def test_rent_change_reprices_only_unpaid_future_periods(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c3")
    bs = bills(no)
    assert admin.post(f"/api/v1/receivables/{bs[0].bill_no}/write-off", {"amount": float(bs[0].amount)}, format="json").status_code == 200  # 第 1 期已核销
    old = [float(b.amount) for b in bs]
    eff = bs[2].period_from.isoformat()
    ch = new_change(zs, no, "租金", {"monthly_rent": 4000}, eff).data
    # 申请人不能审批自己的变更（招商无审批权 → 403；管理员自批 → 403）
    assert zs.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json").status_code == 403
    own = admin.post(f"/api/v1/contracts/{no}/changes", {"type": "用途", "after": {"remark": "自批"}, "doc_ref": "D-1"}, format="json").data
    assert admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": own["no"], "action": "approve"}, format="json").status_code == 403
    r = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "effective" and r.data["summary"]["repriced"] >= 1
    new = [float(b.amount) for b in bills(no)]
    assert new[:2] == old[:2]                       # 已核销与生效前的期次不变
    assert new[2] < old[2]                          # 之后的期次按新租金重算
    c = Contract.objects.get(contract_no=no)
    assert float(c.monthly_rent) == 4000.0 and c.ner is None
    assert float(c.plan_total) == round(sum(new), 2)
    assert Change.objects.get(no=ch["no"]).status == "effective"
    # 已生效的单不能再审批
    assert admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json").status_code == 409


def test_approval_requires_doc_ref_and_future_changes_wait_for_effective_date(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c4")
    nodoc = new_change(zs, no, "用途", {"remark": "新用途"}, "", doc="").data
    r = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": nodoc["no"], "action": "approve"}, format="json")
    assert r.status_code == 409 and "补充协议编号" in r.data["message"]
    # 补充协议编号后可批准；用途变更无生效日 → 立即生效
    assert zs.patch(f"/api/v1/changes/{nodoc['no']}", {"doc_ref": "XY-9"}, format="json").status_code == 200
    ok = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": nodoc["no"], "action": "approve"}, format="json")
    assert ok.data["status"] == "effective" and Contract.objects.get(contract_no=no).remark == "新用途"
    # 生效日在未来：批准后为 approved，待生效日到了由扫描 / 手动触发
    c = Contract.objects.get(contract_no=no)
    future = (timezone.localdate() + timedelta(days=30))
    if future > c.end_date:
        c.end_date = future + timedelta(days=400)
        c.save()
    ch = new_change(zs, no, "租金", {"monthly_rent": 5000}, future.isoformat()).data
    r2 = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json")
    assert r2.data["status"] == "approved"
    assert admin.post("/api/v1/changes/apply-due").data["applied"] == []
    from apps.lcm.changes import apply_due_changes
    assert apply_due_changes(future) == [ch["no"]] and Change.objects.get(no=ch["no"]).status == "effective"


def test_reject_and_draft_only_edit(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c5")
    ch = new_change(zs, no, "用途", {"remark": "x"}, "").data
    assert admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "reject"}, format="json").data["status"] == "rejected"
    assert zs.patch(f"/api/v1/changes/{ch['no']}", {"doc_ref": "Z"}, format="json").status_code == 409  # 非草稿不可改
    other = client_for("招商", "zs_c5b")
    ch2 = new_change(zs, no, "用途", {"remark": "y"}, "").data
    assert other.patch(f"/api/v1/changes/{ch2['no']}", {"note": "n"}, format="json").status_code == 403  # 非申请人
    lst = admin.get("/api/v1/changes?status=draft").data["items"]
    assert [x["no"] for x in lst] == [ch2["no"]] and lst[0]["tenant"]


def test_extend_and_shorten_lease_term(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c6")
    c = Contract.objects.get(contract_no=no)
    n0, total0 = len(bills(no)), float(c.plan_total)
    # 延长一年：追加期次，合计增加，已有期次金额不变
    old_amounts = [float(b.amount) for b in bills(no)]
    ext = c.end_date.replace(year=c.end_date.year + 1)
    ch = new_change(zs, no, "租期", {"end_date": ext.isoformat()}, "").data
    r = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json")
    assert r.data["summary"]["added"] >= 1
    assert [float(b.amount) for b in bills(no)][:n0] == old_amounts and len(bills(no)) > n0
    c.refresh_from_db()
    assert c.end_date == ext and float(c.plan_total) > total0
    # 缩短回原到期日：多出的未核销期次作废
    ch2 = new_change(zs, no, "租期", {"end_date": (ext.replace(year=ext.year - 1)).isoformat()}, "").data
    r2 = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch2["no"], "action": "approve"}, format="json")
    assert r2.data["summary"]["voided"] >= 1 and len(bills(no)) == n0
    # 缩短到已有核销之后 → 创建时即拒绝
    first = bills(no)[0]
    admin.post(f"/api/v1/receivables/{first.bill_no}/write-off", {"amount": 1}, format="json")
    bad = new_change(zs, no, "租期", {"end_date": (first.period_from - timedelta(days=1)).isoformat()}, "")
    assert bad.status_code in (409, 422)


def test_pay_terms_change_regenerates_unpaid_tail(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_c7")
    bs = bills(no)
    eff = bs[1].period_from
    before_sum = round(sum(float(b.amount) for b in bs), 2)
    ch = new_change(zs, no, "付款", {"pay_terms": "押三付一"}, eff.isoformat()).data   # 季付 → 月付
    r = admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch["no"], "action": "approve"}, format="json")
    assert r.data["status"] == "effective" and r.data["summary"]["voided"] >= 1 and r.data["summary"]["added"] > r.data["summary"]["voided"]
    now = bills(no)
    assert round(sum(float(b.amount) for b in now), 2) == before_sum   # 付款节奏改变，总额不变（逐分）
    assert (now[2].period_to - now[2].period_from).days < 40 and Contract.objects.get(contract_no=no).pay_terms == "押三付一"
    # 生效日之后已有核销 → 拒绝
    admin.post(f"/api/v1/receivables/{now[3].bill_no}/write-off", {"amount": 1}, format="json")
    ch2 = new_change(zs, no, "付款", {"pay_terms": "押三付三"}, eff.isoformat()).data
    assert admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch2["no"], "action": "approve"}, format="json").status_code == 409
    assert Change.objects.get(no=ch2["no"]).status == "draft"  # 冲突整体回滚，仍是草稿


def test_edit_unpaid_bill_rules_and_audit(client_for, seed_units):
    admin, no = setup_contract(client_for, seed_units)
    fin = client_for("财务", "fin_c8")
    bs = bills(no)
    b0, b1 = bs[0], bs[1]
    admin.post(f"/api/v1/receivables/{b0.bill_no}/write-off", {"amount": 10}, format="json")
    url = lambda b: f"/api/v1/receivables/{b.bill_no}/edit"  # noqa: E731
    assert fin.patch(url(b0), {"amount": 1, "reason": "x"}, format="json").status_code == 409   # 已核销期次锁定
    assert fin.patch(url(b1), {"amount": 1000}, format="json").status_code == 422               # 须填原因
    assert fin.patch(url(b1), {"amount": -5, "reason": "x"}, format="json").status_code == 422
    assert fin.patch(url(b1), {"reason": "x"}, format="json").status_code == 422                 # 无字段
    old = float(b1.amount)
    r = fin.patch(url(b1), {"amount": 1000, "due_date": "2026-09-10", "grace_days": 3, "reason": "协商减免"}, format="json")
    assert r.status_code == 200, r.content
    assert r.data["amount"] == 1000.0 and r.data["due_date"] == "2026-09-10" and r.data["grace_days"] == 3
    assert r.data["plan_total"] != r.data["plan_total_before"]
    from apps.core.models import AuditLog
    log = AuditLog.objects.filter(ref_id=b1.bill_no, note="协商减免").latest("id")
    assert log.before_after["before"]["amount"] == old and log.before_after["after"]["amount"] == 1000.0
    assert client_for("招商", "zs_c8").patch(url(b1), {"amount": 5, "reason": "x"}, format="json").status_code == 403


def _approve(admin, ch_no):
    return admin.post("/api/v1/approvals", {"ref_type": "change", "ref_id": ch_no, "action": "approve"}, format="json")


def test_area_change_reprices_unpaid_periods_and_adjusts_primary_unit(client_for, seed_units):
    from apps.lcm.models import ContractUnit

    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_area")
    bs = bills(no)
    assert admin.post(f"/api/v1/receivables/{bs[0].bill_no}/write-off", {"amount": float(bs[0].amount)}, format="json").status_code == 200
    old = [float(b.amount) for b in bs]
    c0 = Contract.objects.get(contract_no=no)
    area0 = float(c0.area)
    eff = bs[2].period_from.isoformat()
    assert new_change(zs, no, "面积", {"area": area0}, eff).status_code == 422          # 与现有相同
    assert new_change(zs, no, "面积", {"area": 0}, eff).status_code == 422
    assert zs.post(f"/api/v1/contracts/{no}/changes", {"type": "面积", "after": {"area": area0 / 2}}, format="json").status_code == 422  # 缺生效日
    ch = new_change(zs, no, "面积", {"area": area0 / 2}, eff).data
    assert ch["before_after"]["area"] == {"before": area0, "after": area0 / 2}
    assert _approve(admin, ch["no"]).status_code == 200
    new = [float(b.amount) for b in bills(no)]
    assert new[:2] == old[:2] and abs(new[2] - old[2] / 2) < 1      # 已核销 / 生效前不变；之后约减半
    c = Contract.objects.get(contract_no=no)
    assert float(c.area) == area0 / 2 and c.ner is None
    assert abs(float(c.monthly_rent) - float(c0.monthly_rent) / 2) < 1
    assert sum(float(u.rent_area) for u in ContractUnit.objects.filter(contract=c)) > 0


def test_area_decrease_beyond_primary_unit_is_rejected(client_for, seed_units):
    from apps.lcm.models import ContractUnit

    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_area2")
    c = Contract.objects.get(contract_no=no)
    pu = ContractUnit.objects.filter(contract=c).order_by("-is_primary", "id").first()
    eff = bills(no)[1].period_from.isoformat()
    # 新面积 ≤ 0（等同于减掉整个主房号）→ 拒绝；扩租允许
    assert new_change(zs, no, "面积", {"area": float(c.area) - float(pu.rent_area) - 1}, eff).status_code == 422
    assert new_change(zs, no, "面积", {"area": float(c.area) + 10}, eff).status_code == 201


def test_tenant_change_switches_party_keeps_bills(client_for, seed_units):
    from apps.lcm.models import Tenant

    admin, no = setup_contract(client_for, seed_units)
    zs = client_for("招商", "zs_ten")
    t2 = Tenant.objects.create(tenant_id="T-00002", name="客户B", tenant_type="公司", credit_code="91310000MA1K00002X", kyc_status="通过")
    bad = Tenant.objects.create(tenant_id="T-00003", name="黑名单户", tenant_type="公司", credit_code="91310000MA1K00003X", blacklist_flag=True)
    before_bills = [(b.bill_no, float(b.amount)) for b in bills(no)]
    assert new_change(zs, no, "主体", {"tenant_id": "T-00001"}, None).status_code == 422   # 与现承租人相同
    assert new_change(zs, no, "主体", {"tenant_id": "T-99999"}, None).status_code == 422   # 不存在
    assert new_change(zs, no, "主体", {"tenant_id": bad.tenant_id}, None).status_code == 409
    ch = new_change(zs, no, "主体", {"tenant_id": t2.tenant_id}, None).data
    assert ch["before_after"]["tenant"] == {"before": "客户A", "after": "客户B"}
    assert _approve(admin, ch["no"]).status_code == 200
    assert Contract.objects.get(contract_no=no).tenant.tenant_id == "T-00002"
    assert [(b.bill_no, float(b.amount)) for b in bills(no)] == before_bills   # 账单不变


def test_edit_bill_cat_and_add_cat_bill(client_for, seed_units):
    """收款科目：逐期改科目留痕；手动新增科目账单计入合计；非法科目/状态/金额被拒。"""
    from apps.core.models import AuditLog

    admin, no = setup_contract(client_for, seed_units)
    fin = client_for("财务", "fin_cat")
    bs = bills(no)
    url = lambda b: f"/api/v1/receivables/{b.bill_no}/edit"  # noqa: E731
    b0 = bs[0]

    # 逐期编辑改科目：非法科目拒绝，合法写入审计
    assert fin.patch(url(b0), {"cat": "乱科目", "reason": "x"}, format="json").status_code == 422
    r = fin.patch(url(b0), {"cat": "物业费", "reason": "科目调整"}, format="json")
    assert r.status_code == 200, r.content
    assert r.data["cat"] == "物业费"
    log = AuditLog.objects.filter(ref_id=b0.bill_no, note="科目调整").latest("id")
    assert log.before_after["before"]["cat"] == "房租"
    assert log.before_after["after"]["cat"] == "物业费"

    # 手动新增科目账单
    add_url = f"/api/v1/contracts/{no}/bills"
    assert fin.post(add_url, {"cat": "乱科目", "amount": 100, "due_date": "2026-10-05"}, format="json").status_code == 422
    assert fin.post(add_url, {"cat": "水电费", "amount": -1, "due_date": "2026-10-05"}, format="json").status_code == 422
    assert fin.post(add_url, {"cat": "水电费", "amount": 100, "due_date": "bad"}, format="json").status_code == 422
    assert client_for("招商", "zs_cat_noedit").post(add_url, {"cat": "水电费", "amount": 100, "due_date": "2026-10-05"}, format="json").status_code == 403
    before_total = float(Contract.objects.get(contract_no=no).plan_total)
    r = admin.post(add_url, {"cat": "水电费", "amount": 250.5, "due_date": "2026-10-05", "grace_days": 5,
                             "reason": "代收水电"}, format="json")
    assert r.status_code == 201, r.content
    assert r.data["cat"] == "水电费" and r.data["amount"] == 250.5
    assert r.data["bill_no"].startswith("BL-202610-M")
    new = Receivable.objects.get(bill_no=r.data["bill_no"])
    assert new.grace_days == 5 and float(new.amount) == 250.5
    assert abs(float(Contract.objects.get(contract_no=no).plan_total) - (before_total + 250.5)) < 0.01
    assert AuditLog.objects.filter(ref_id=new.bill_no, action="新建", note="代收水电").exists()
    # 账单号唯一：再新增同月同科目自动递增不撞号
    r2 = admin.post(add_url, {"cat": "水电费", "amount": 10, "due_date": "2026-10-05"}, format="json")
    assert r2.status_code == 201 and r2.data["bill_no"] != r.data["bill_no"]

    # 合同状态不允许时拒绝（转退租中后不可编辑收款计划）
    c = Contract.objects.get(contract_no=no)
    c.lc = "vacating"
    c.save(update_fields=["lc"])
    assert admin.post(add_url, {"cat": "水电费", "amount": 10, "due_date": "2026-11-05"}, format="json").status_code == 409
