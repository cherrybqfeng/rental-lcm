"""合同附件云端登记：Django 只存元数据，文件本体在 WorkBuddy Storage。"""
import pytest

from apps.lcm.models import Document
from tests.test_api import contract_payload  # 复用合同创建载荷


@pytest.fixture
def contract_no(client_for, seed_units):
    admin = client_for("系统管理员", "u_cloud_admin")
    units, t = seed_units
    r = admin.post("/api/v1/contracts", contract_payload(t, units), format="json")
    assert r.status_code == 201, r.content
    return admin, r.data["contract_no"]


CLOUD = {
    "cloud_path": "shared/u1/contracts/C-2026-001/a.pdf",
    "name": "main.pdf", "mime": "application/pdf", "size": 1024,
    "sha256": "a" * 64, "doc_type": "主合同", "signed_flag": "false",
}


def test_cloud_document_registered_and_listed(contract_no):
    admin, no = contract_no
    r = admin.post(f"/api/v1/contracts/{no}/documents", CLOUD, format="json")
    assert r.status_code == 201, r.content
    assert r.data["storage"] == "cloud"
    doc = Document.objects.get(doc_id=r.data["doc_id"])
    assert doc.cloud_path == CLOUD["cloud_path"] and doc.mongo_ref == "cloud"
    items = admin.get(f"/api/v1/contracts/{no}/documents").data["items"]
    assert items[0]["cloud_path"] == CLOUD["cloud_path"]
    assert items[0]["sha256"] == "a" * 64


@pytest.mark.parametrize("bad,field", [
    ({"cloud_path": "/etc/passwd"}, "cloud_path"),
    ({"cloud_path": "http://evil/x"}, "cloud_path"),
    ({"size": -1}, "size"),
    ({"mime": "application/zip"}, "mime"),
    ({"sha256": ""}, "sha256"),
])
def test_invalid_cloud_metadata_rejected(contract_no, bad, field):
    admin, no = contract_no
    payload = {**CLOUD, **bad}
    r = admin.post(f"/api/v1/contracts/{no}/documents", payload, format="json")
    assert r.status_code in (400, 422), (field, r.content)
    assert Document.objects.count() == 0


def test_signed_flag_uniqueness_applies_to_cloud(contract_no):
    admin, no = contract_no
    payload = {**CLOUD, "signed_flag": "true"}
    assert admin.post(f"/api/v1/contracts/{no}/documents", payload, format="json").status_code == 201
    second = {**payload, "cloud_path": "shared/u1/contracts/C-2026-001/b.pdf", "sha256": "b" * 64}
    assert admin.post(f"/api/v1/contracts/{no}/documents", second, format="json").status_code == 409
    assert Document.objects.count() == 1


def test_local_multipart_still_supported(contract_no):
    from django.core.files.uploadedfile import SimpleUploadedFile
    admin, no = contract_no
    f = SimpleUploadedFile("local.pdf", b"%PDF-1.4 local", content_type="application/pdf")
    r = admin.post(f"/api/v1/contracts/{no}/documents",
                   {"file": f, "doc_type": "主合同", "signed_flag": "false"}, format="multipart")
    assert r.status_code == 201, r.content
    doc = Document.objects.get(doc_id=r.data["doc_id"])
    assert doc.cloud_path == "" and doc.mongo_ref != "cloud"


def test_cloud_upload_requires_create_permission(client_for, seed_units):
    viewer = client_for("招商", "u_cloud_viewer")  # 该角色无 contract.create:full
    units, t = seed_units
    no = "C-NO-EXIST"
    r = viewer.post(f"/api/v1/contracts/{no}/documents", CLOUD, format="json")
    assert r.status_code in (403, 404)
