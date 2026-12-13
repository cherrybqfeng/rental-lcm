"""合同模板：上传校验（Word + 占位符）、版本管理、启用唯一、下载与权限。"""
import io
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core import docstore
from apps.lcm.models import ContractTemplate
from apps.lcm.template_engine import DOCX_MIME

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def docx_bytes(*texts) -> bytes:
    """构造最小合法 .docx：正文含若干 w:t 文本节点。"""
    body = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in texts)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document xmlns:w="{W_NS}"><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def post_upload(c, *, code="fixed", name="租赁合同", texts=("{{contract.contract_no}}", "${tenant.name}"),
                filename="lease.docx", data=None, activate="false"):
    payload = docx_bytes(*texts) if data is None else data
    f = SimpleUploadedFile(filename, payload, content_type=DOCX_MIME)
    return c.post("/api/v1/contract-templates",
                  {"code": code, "name": name, "file": f, "activate": activate, "remark": "测试"},
                  format="multipart")


def file_count() -> int:
    return docstore._db()["files"].count_documents({})


def test_fields_whitelist(client_for):
    admin = client_for("系统管理员")
    r = admin.get("/api/v1/contract-templates/fields")
    assert r.status_code == 200
    tables = {x["table"]: x["fields"] for x in r.data["items"]}
    assert "contract" in tables and "tenant" in tables
    assert "contract_no" in tables["contract"]
    assert "name" in tables["tenant"]
    assert "agent" in tables and "bank_account" in tables


def test_upload_validates_docx_and_placeholders_before_persisting(client_for):
    admin = client_for("系统管理员")
    before = file_count()
    r = post_upload(admin)
    assert r.status_code == 201, r.content
    assert r.data["version"] == 1 and not r.data["is_active"]
    assert [p["token"] for p in r.data["placeholders"]] == ["contract.contract_no", "tenant.name"]
    assert ContractTemplate.objects.count() == 1
    assert file_count() == before + 1
    assert docstore.get(ContractTemplate.objects.first().mongo_ref)["size"] > 0

    cases = [
        (dict(filename="lease.doc", data=docx_bytes("{{contract.contract_no}}")), "仅支持 Word .docx"),
        (SimpleUploadedFile("broken.docx", b"not-a-zip", content_type=DOCX_MIME), "不是有效的 Word"),
        (SimpleUploadedFile("none.docx", docx_bytes("租赁合同正文"), content_type=DOCX_MIME), "未检测到占位符"),
        (SimpleUploadedFile("fmt.docx", docx_bytes("{{name}}"), content_type=DOCX_MIME), "占位符格式须为 table.attribute"),
        (SimpleUploadedFile("tbl.docx", docx_bytes("{{unknown.contract_no}}"), content_type=DOCX_MIME), "未知数据表"),
        (SimpleUploadedFile("attr.docx", docx_bytes("{{contract.not_a_field}}"), content_type=DOCX_MIME), "无字段"),
    ]
    for kw, expect in cases:
        if isinstance(kw, SimpleUploadedFile):
            resp = admin.post("/api/v1/contract-templates",
                              {"code": "bad", "name": "不合格", "file": kw}, format="multipart")
        else:
            resp = post_upload(admin, **kw)
        assert resp.status_code == 422, (expect, resp.content)
        reasons = " ".join([resp.data["message"]] + [str(d.get("reason", "")) for d in resp.data.get("details", [])])
        assert expect in reasons, (expect, resp.data)
    assert ContractTemplate.objects.count() == 1  # 不合格一律未入库
    assert file_count() == before + 1              # 且未写入文档库


def test_versions_activate_unique_download_and_edit(client_for):
    admin = client_for("系统管理员")
    v1 = post_upload(admin, texts=("{{contract.contract_no}}",)).data
    v2 = post_upload(admin, texts=("${tenant.name}",), activate="true").data
    assert (v1["version"], v2["version"]) == (1, 2)
    assert not v1["is_active"] and v2["is_active"]
    listing = admin.get("/api/v1/contract-templates").data["items"]
    assert len(listing) == 2 and all(x["version_count"] == 2 for x in listing)

    # 启用 V1 → V2 自动停用；同一编号始终只有一个启用版本
    assert admin.post(f"/api/v1/contract-templates/{v1['id']}/activate", {"active": True}, format="json").status_code == 200
    rows = {r["version"]: r["is_active"] for r in admin.get("/api/v1/contract-templates").data["items"]}
    assert rows == {1: True, 2: False}

    # 启用中的版本不可删除；停用后可软删除
    assert admin.delete(f"/api/v1/contract-templates/{v1['id']}").status_code == 422
    assert admin.post(f"/api/v1/contract-templates/{v2['id']}/activate", {"active": True}, format="json").status_code == 200
    assert admin.delete(f"/api/v1/contract-templates/{v1['id']}").status_code == 204
    assert admin.get(f"/api/v1/contract-templates/{v1['id']}").status_code == 422

    # 下载本体
    dl = admin.get(f"/api/v1/contract-templates/{v2['id']}/file")
    assert dl.status_code == 200
    assert zipfile.is_zipfile(io.BytesIO(dl.content))
    assert b"tenant.name" in dl.content

    # 编辑元信息（编号与版本不可改）
    ed = admin.put(f"/api/v1/contract-templates/{v2['id']}",
                   {"name": "租赁合同（修订）", "remark": "定稿", "reason": "改名"}, format="json")
    assert ed.status_code == 200 and ed.data["name"] == "租赁合同（修订）"
    assert ed.data["code"] == "fixed" and ed.data["version"] == 2


def test_template_permissions(client_for):
    reader = client_for("财务")
    assert reader.get("/api/v1/contract-templates").status_code == 200
    resp = post_upload(reader)
    assert resp.status_code == 403
    assert ContractTemplate.objects.count() == 0
