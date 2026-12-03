"""演示数据生成器产出的文件必须能无错误导入（合同目录 → 台账），且三总数吻合。"""
import importlib.util
import io
from datetime import date
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.lcm.models import Contract, Receivable
from tests.test_import import run_import

P = Path(__file__).resolve().parents[2] / "deploy" / "demo-data" / "make_demo_data.py"


def _load():
    spec = importlib.util.spec_from_file_location("make_demo_data", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _file(head, rows):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(head)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile("d.xlsx", buf.getvalue(), content_type="application/octet-stream")


@pytest.mark.parametrize("today", [date(2026, 12, 4), date(2027, 3, 31), date(2026, 2, 28)])
def test_demo_files_import_cleanly(client_for, today):
    m = _load()
    cat, led = m.build(today)
    admin = client_for("系统管理员", f"adm_demo{today.month}")
    iid, _, v = run_import(admin, _file(m.CATALOG_HEAD, cat))
    assert v.data["report"]["error_rows"] == 0, v.data["report"]["errors"][:3]
    ex = admin.post(f"/api/v1/imports/{iid}/execute")
    assert ex.status_code == 200 and ex.data["result"]["match"] is True
    lid, _, v2 = run_import(admin, _file(m.LEDGER_HEAD, led), source="ledger")
    assert v2.data["report"]["error_rows"] == 0, v2.data["report"]["errors"][:3]
    ex2 = admin.post(f"/api/v1/imports/{lid}/execute")
    assert ex2.status_code == 200 and ex2.data["result"]["match"] is True
    assert Contract.objects.count() == len(cat) and Receivable.objects.count() == len(led)
    assert any(r[3] < r[2] for r in led)  # 含未收清的账单（逾期 / 部分收款演示）
