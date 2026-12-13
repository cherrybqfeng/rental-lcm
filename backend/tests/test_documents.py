"""合同附件：本地文档库上传 / 下载，云端登记入口已移除。"""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.lcm.models import Document
from tests.test_api import contract_payload  # 复用合同创建载荷

PDF = b"%PDF-1.4 local attachment"


@pytest.fixture
def contract_no(client_for, seed_units):
    admin = client_for("系统管理员", "u_doc_admin")
    units, t = seed_units
    r = admin.post("/api/v1/contracts", contract_payload(t, units), format="json")
    assert r.status_code == 201, r.content
    return admin, r.data["contract_no"]


def upload(admin, no, name="lease.pdf", mime="application/pdf", signed="false"):
    f = SimpleUploadedFile(name, PDF, content_type=mime)
    return admin.post(f"/api/v1/contracts/{no}/documents",
                      {"file": f, "doc_type": "主合同", "signed_flag": signed}, format="multipart")


def test_local_upload_and_download(contract_no):
    admin, no = contract_no
    r = upload(admin, no)
    assert r.status_code == 201, r.content
    doc = Document.objects.get(doc_id=r.data["doc_id"])
    assert doc.cloud_path == "" and doc.mongo_ref != "cloud"

    res = admin.get(f"/api/v1/contracts/{no}/documents/{doc.doc_id}/file")
    assert res.status_code == 200, res.content
    assert res.content == PDF
    assert "lease.pdf" in res["Content-Disposition"]


def test_json_cloud_registration_no_longer_accepted(contract_no):
    admin, no = contract_no
    payload = {"cloud_path": "shared/u1/a.pdf", "name": "a.pdf", "mime": "application/pdf",
               "size": 1024, "sha256": "a" * 64}
    r = admin.post(f"/api/v1/contracts/{no}/documents", payload, format="json")
    assert r.status_code in (400, 415, 422), r.content
    assert Document.objects.count() == 0


@pytest.mark.parametrize("mime", ["application/zip", "text/plain"])
def test_invalid_mime_rejected(contract_no, mime):
    admin, no = contract_no
    assert upload(admin, no, mime=mime).status_code in (400, 422)
    assert Document.objects.count() == 0


def test_signed_flag_uniqueness(contract_no):
    admin, no = contract_no
    assert upload(admin, no, signed="true").status_code == 201
    assert upload(admin, no, name="second.pdf", signed="true").status_code == 409
    assert Document.objects.count() == 1


def test_legacy_cloud_doc_cannot_download_locally(contract_no):
    admin, no = contract_no
    r = upload(admin, no)
    doc = Document.objects.get(doc_id=r.data["doc_id"])
    doc.cloud_path = "shared/u1/legacy.pdf"
    doc.mongo_ref = "cloud"
    doc.save(update_fields=["cloud_path", "mongo_ref"])
    res = admin.get(f"/api/v1/contracts/{no}/documents/{doc.doc_id}/file")
    assert res.status_code in (400, 404, 422), res.content


def test_download_requires_contract_permission(client_for, seed_units):
    viewer = client_for("招商", "u_doc_viewer")
    units, t = seed_units
    no = "C-NO-EXIST"
    r = viewer.get(f"/api/v1/contracts/{no}/documents/D-01/file")
    assert r.status_code in (403, 404)
