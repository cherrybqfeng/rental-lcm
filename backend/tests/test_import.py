"""存量导入与月度对账。"""
import io

import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.lcm.models import Contract, Receipt, Receivable, Tenant, Unit

HEAD = ["合同号", "承租人", "房号", "面积", "月租金", "起租日", "到期日", "状态"]
LEDGER_HEAD = ["合同号", "应付日", "应收", "已收", "科目", "收款日", "凭证号"]


def xlsx(rows, header=HEAD):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile("存量.xlsx", buf.getvalue(), content_type="application/octet-stream")


def csv_file(text, name="x.csv"):
    return SimpleUploadedFile(name, text.encode("utf-8-sig"), content_type="text/csv")


def upload(admin, f, source="contract_catalog"):
    return admin.post("/api/v1/imports", {"file": f, "source": source}, format="multipart")


def run_import(admin, f, source="contract_catalog", mapping=None):
    up = upload(admin, f, source)
    assert up.status_code == 201, up.content
    iid = up.data["import_id"]
    v = admin.put(f"/api/v1/imports/{iid}/mapping", {"mapping": mapping or up.data["mapping"]}, format="json")
    return iid, up, v


GOOD = [["C-001", "导入甲", "3|A|1301", 100, 6000, "2024-01-01", "2027-12-31", "在租"],
        ["C-002", "导入乙", "3|A|1302、3|A|1303", 200, 12000, "2021-01-01", "2023-12-31", "已终止"]]


def test_upload_automaps_headers_and_requires_admin(client_for):
    admin = client_for("系统管理员", "adm_i1")
    up = upload(admin, xlsx(GOOD))
    assert up.status_code == 201
    assert up.data["mapping"]["合同号"] == "contract_no" and up.data["mapping"]["月租金"] == "monthly_rent"
    assert up.data["total"] == 2 and len(up.data["sample"]) == 2
    assert upload(client_for("财务", "fin_i1"), xlsx(GOOD)).status_code == 403  # 仅 admin.manage


@pytest.mark.parametrize("bad,msg", [
    (SimpleUploadedFile("a.txt", b"x"), "仅支持"),
    (csv_file(""), "文件为空"),
    (csv_file("合同号,合同号\n1,2"), "重复列名"),
    (csv_file("合同号,承租人\n"), "没有数据行"),
])
def test_unparseable_files_rejected(client_for, bad, msg):
    r = upload(client_for("系统管理员", "adm_i2"), bad)
    assert r.status_code == 422 and msg in r.data["message"]


def test_missing_required_mapping_blocked(client_for):
    admin = client_for("系统管理员", "adm_i3")
    iid, up, v = run_import(admin, xlsx(GOOD), mapping={"合同号": "contract_no"})
    assert v.status_code == 422 and "必填字段未映射" in v.data["message"]
    m = dict(up.data["mapping"])
    m["面积"] = "monthly_rent"  # 同一目标字段重复映射
    assert admin.put(f"/api/v1/imports/{iid}/mapping", {"mapping": m}, format="json").status_code == 422


def test_validation_reports_row_errors_and_warnings(client_for, seed_units):
    admin = client_for("系统管理员", "adm_i4")
    units, t = seed_units
    rows = [
        ["C-100", "新客户", "3|A|9901", 100, 5000, "2024-01-01", "2027-12-31", "在租"],        # 行 2 通过（新客户 / 新房号 → 警告）
        ["C-100", "新客户", "3|A|9902", 100, 5000, "2024-01-01", "2027-12-31", "在租"],        # 行 3 合同号重复
        ["C-101", "", "bad", 0, -1, "2024/13/40", "2023-01-01", "在租"],                          # 行 4 多处错误
        ["C-102", "新客户", units[0].unit_id, 100, 5000, "2024-01-01", "2027-12-31", "在租"],  # 行 5 通过
        ["C-103", "新客户", "3|A|9901", 100, 5000, "2024-01-01", "2027-12-31", "在租"],        # 行 6 与行 2 在租房号冲突
    ]
    iid, up, v = run_import(admin, xlsx(rows))
    assert v.status_code == 200
    rep = v.data["report"]
    by_row = {}
    for e in rep["errors"]:
        by_row.setdefault(e["row"], []).append(e["field"])
    assert "contract_no" in by_row[3]
    assert {"tenant", "unit_id", "area", "monthly_rent", "rent_start"} <= set(by_row[4])
    assert "unit_id" in by_row[6]
    assert rep["total"] == 5 and rep["valid"] == 2 and rep["error_rows"] == 3
    assert any(w["field"] == "tenant" for w in rep["warnings"]) and any(w["field"] == "unit_id" for w in rep["warnings"])
    ex = admin.post(f"/api/v1/imports/{iid}/execute")  # 有错误行：阻断，且不写任何数据
    assert ex.status_code == 422 and "导入被阻断" in ex.data["message"]
    assert not Contract.objects.filter(contract_no__in=["C-100", "C-102"]).exists()


def test_execute_contract_catalog_atomic_and_totals(client_for):
    admin = client_for("系统管理员", "adm_i5")
    iid, up, v = run_import(admin, xlsx(GOOD))
    assert v.data["report"]["error_rows"] == 0
    ex = admin.post(f"/api/v1/imports/{iid}/execute")
    assert ex.status_code == 200, ex.content
    res = ex.data["result"]
    assert res["inserted_contracts"] == 2 and res["inserted_tenants"] == 2 and res["inserted_units"] == 3
    assert res["match"] is True
    assert res["totals"]["file"] == {"contracts": 2, "area": 300.0, "monthly_rent": 18000.0}
    c1, c2 = Contract.objects.get(contract_no="C-001"), Contract.objects.get(contract_no="C-002")
    assert c1.lc == "leasing" and c2.lc == "terminated"
    assert c2.units.count() == 2 and sum(float(u.rent_area) for u in c2.units.all()) == 200.0
    assert Unit.objects.get(unit_id="3|A|1301").unit_status == "在租"
    assert Unit.objects.get(unit_id="3|A|1302").unit_status == "空置"  # 已终止合同不占房
    assert Tenant.objects.get(name="导入甲").source_channel == "存量导入"
    assert admin.post(f"/api/v1/imports/{iid}/execute").status_code == 409  # 不可重复执行
    iid2, _, v2 = run_import(admin, xlsx(GOOD))  # 同文件再导入：合同号已存在，被校验拦下
    assert v2.data["report"]["error_rows"] == 2
    assert admin.post(f"/api/v1/imports/{iid2}/execute").status_code == 422


def test_execute_requires_validation_first(client_for):
    admin = client_for("系统管理员", "adm_i6")
    up = upload(admin, xlsx(GOOD))
    assert admin.post(f"/api/v1/imports/{up.data['import_id']}/execute").status_code == 409


def test_ledger_import_creates_bills_and_receipts_and_blocks_duplicates(client_for):
    admin = client_for("系统管理员", "adm_i7")
    iid, _, _ = run_import(admin, xlsx(GOOD))
    admin.post(f"/api/v1/imports/{iid}/execute")
    rows = [["C-001", "2024-02-05", 18000, 18000, "房租", "2024-02-06", "TF-1"],
            ["C-001", "2024-05-05", 18000, 5000, "房租", "", "TF-2"],
            ["C-001", "2024-08-05", 18000, 0, "", "", ""]]
    lid, up, v = run_import(admin, xlsx(rows, LEDGER_HEAD), source="ledger")
    assert up.data["mapping"]["应收"] == "amount" and v.data["report"]["error_rows"] == 0
    assert any(w["field"] == "paid_date" for w in v.data["report"]["warnings"])
    ex = admin.post(f"/api/v1/imports/{lid}/execute")
    assert ex.status_code == 200, ex.content
    res = ex.data["result"]
    assert res["inserted_ledgers"] == 3 and res["match"] is True
    assert res["totals"]["system"] == {"rows": 3, "amount": 54000.0, "received": 23000.0, "outstanding": 31000.0}
    assert Receipt.objects.filter(receivable__contract__contract_no="C-001").count() == 2
    bills = Receivable.objects.filter(contract__contract_no="C-001").order_by("due_date")
    assert [b.seq for b in bills] == [1, 2, 3] and bills[2].cat == "房租"
    lid2, _, v2 = run_import(admin, xlsx(rows, LEDGER_HEAD), source="ledger")  # 重复导入同一文件 → 防重复
    assert v2.data["report"]["error_rows"] == 3 and "防止重复导入" in v2.data["report"]["errors"][0]["message"]


def test_ledger_validation_errors(client_for):
    admin = client_for("系统管理员", "adm_i8")
    rows = [["NOPE", "2024-02-05", 100, 0, "", "", ""], ["NOPE", "bad", 100, 0, "", "", ""], ["NOPE", "2024-02-05", 100, 200, "", "", ""]]
    lid, _, v = run_import(admin, xlsx(rows, LEDGER_HEAD), source="ledger")
    msgs = [e["message"] for e in v.data["report"]["errors"]]
    assert any("不存在" in m for m in msgs) and any("应付日" in m for m in msgs) and any("不得大于应收" in m for m in msgs)


def test_csv_import_with_gbk_and_dates(client_for):
    admin = client_for("系统管理员", "adm_i9")
    text = '合同号,承租人,房号,面积,月租金,起租日,到期日\nG-1,甲,3|A|1401,100,"￥6,000.00",2024/1/1,2026年12月31日\n'
    f = SimpleUploadedFile("g.csv", text.encode("gbk"), content_type="text/csv")
    iid, up, v = run_import(admin, f)
    assert v.data["report"]["error_rows"] == 0
    assert admin.post(f"/api/v1/imports/{iid}/execute").status_code == 200
    c = Contract.objects.get(contract_no="G-1")
    assert float(c.monthly_rent) == 6000.0 and str(c.end_date) == "2026-12-31"


# ───────────── 月度对账 ─────────────
def make_bills(admin):
    iid, _, _ = run_import(admin, xlsx(GOOD))
    admin.post(f"/api/v1/imports/{iid}/execute")
    rows = [["C-001", "2026-10-05", 6000, 6000, "房租", "2026-10-06", ""], ["C-002", "2026-10-20", 12000, 0, "房租", "", ""]]
    lid, _, _ = run_import(admin, xlsx(rows, LEDGER_HEAD), source="ledger")
    admin.post(f"/api/v1/imports/{lid}/execute")


def recon(admin, text, month="2026-10", basis="receivable"):
    return admin.post("/api/v1/reconciliations", {"file": csv_file(text), "month": month, "basis": basis}, format="multipart")


def test_reconciliation_clean_then_diff_confirm_sign(client_for):
    admin = client_for("系统管理员", "adm_r1")
    make_bills(admin)
    ok = recon(admin, "承租人,金额\n导入甲,6000\n导入乙,12000\n")
    assert ok.status_code == 201 and ok.data["diff"] == 0 and ok.data["items"] == [] and ok.data["status"] == "已签认"
    r = recon(admin, "承租人,金额\n导入甲,5999.5\n导入乙,12000\n只在源表,300\n")
    assert r.status_code == 201 and r.data["status"] == "待确认"
    items = {i["tenant"]: i for i in r.data["items"]}
    assert items["导入甲"]["diff"] == 0.5 and items["只在源表"]["note"] == "源表有、系统无"
    assert r.data["system_total"] == 18000.0 and r.data["source_total"] == 18299.5
    rid = r.data["id"]
    assert admin.post(f"/api/v1/reconciliations/{rid}/sign").status_code == 409  # 未全部确认不得签认
    assert admin.post(f"/api/v1/reconciliations/{rid}/items/0/confirm", {"note": ""}, format="json").status_code == 422
    for i in range(len(r.data["items"])):
        assert admin.post(f"/api/v1/reconciliations/{rid}/items/{i}/confirm", {"note": "源表录入误差"}, format="json").status_code == 200
    s = admin.post(f"/api/v1/reconciliations/{rid}/sign")
    assert s.status_code == 200 and s.data["status"] == "已签认" and s.data["signed_by"]
    assert admin.post(f"/api/v1/reconciliations/{rid}/sign").status_code == 409
    assert admin.post(f"/api/v1/reconciliations/{rid}/items/0/confirm", {"note": "x"}, format="json").status_code == 409
    assert len(admin.get("/api/v1/reconciliations?month=2026-10").data["items"]) == 2


def test_reconciliation_received_basis_and_validation(client_for):
    admin = client_for("系统管理员", "adm_r2")
    make_bills(admin)
    r = recon(admin, "客户,已收\n导入甲,6000\n", basis="received")
    assert r.status_code == 201 and r.data["system_total"] == 6000.0 and r.data["status"] == "已签认"
    assert recon(admin, "承租人,金额\n甲,1\n", month="2026-13").status_code == 422
    assert recon(admin, "名字,数\n甲,1\n").status_code == 422
    assert recon(admin, "承租人,金额\n甲,abc\n").status_code == 422
    assert client_for("物业", "wy_r2").get("/api/v1/reconciliations").status_code == 403
