"""合同模板（基础数据）：上传校验 / 版本管理 / 启用唯一 / 下载。

同一 code 下多个版本，version 自动递增；仅一个版本 is_active=True。
文件本体放 docstore（关系库只存元数据 + SHA-256 + 识别出的占位符）。
上传时先校验文件与占位符，校验不通过不写 docstore、不写库。
"""
import re
from urllib.parse import quote

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import docstore
from apps.core.audit import audit
from apps.core.errors import Invalid

from .models import ContractTemplate
from .template_engine import DOCX_MIME, allowed_fields, validate_template_file

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def _item(t: ContractTemplate) -> dict:
    return {
        "id": t.id, "code": t.code, "name": t.name, "version": t.version,
        "file_name": t.file_name, "size": t.size, "sha256": t.file_hash,
        "placeholders": t.placeholders or [], "placeholder_count": len(t.placeholders or []),
        "is_active": t.is_active, "remark": t.remark, "upload_by": t.created_by,
        "upload_at": timezone.localtime(t.created_at).strftime("%Y-%m-%d %H:%M"),
    }


def _get(pk):
    t = ContractTemplate.objects.filter(pk=pk, is_deleted=False).first()
    if not t:
        raise Invalid("合同模板版本不存在或已删除")
    return t


class ContractTemplateFieldsView(APIView):
    """可用占位符白名单：合同套打核心表及其真实字段。"""
    perm_map = {"GET": "master.manage"}

    def get(self, request):
        fields = allowed_fields()
        return Response({"items": [{"table": k, "fields": v} for k, v in fields.items()]})


class ContractTemplatesView(APIView):
    perm_map = {"GET": "master.manage", "POST": "master.manage"}

    def get(self, request):
        code = str(request.query_params.get("code") or "").strip()
        qs = ContractTemplate.objects.filter(is_deleted=False)
        if code:
            qs = qs.filter(code=code)
        rows = list(qs)
        counts: dict[str, int] = {}
        for t in rows:
            counts[t.code] = counts.get(t.code, 0) + 1
        return Response({"items": [{**_item(t), "version_count": counts.get(t.code, 0)} for t in rows],
                         "total": len(rows)})

    def post(self, request):
        """上传新版本：先验文件与占位符，全部合格才写 docstore 与数据库。"""
        code = str(request.data.get("code") or "").strip()
        name = str(request.data.get("name") or "").strip()
        remark = str(request.data.get("remark") or "").strip()[:200]
        if not code or not name:
            raise Invalid("模板编号与模板名称均必填")
        if not CODE_RE.match(code):
            raise Invalid("模板编号仅允许字母 / 数字 / - / _，且不超过 32 位")
        f = request.FILES.get("file")
        if not f:
            raise Invalid("缺少文件")

        data = f.read()
        result = validate_template_file(f.name, data)  # 不合格在此抛错，后续零写入
        last = (ContractTemplate.objects.filter(code=code).order_by("-version")
                .values_list("version", flat=True).first())
        version = (last or 0) + 1
        stored = docstore.put(data, f.name, DOCX_MIME)
        activate = str(request.data.get("activate", "false")).lower() == "true"

        with transaction.atomic():
            if activate:
                ContractTemplate.objects.filter(code=code, is_active=True).update(is_active=False)
            t = ContractTemplate.objects.create(
                code=code, name=name, version=version, file_name=f.name, mime=DOCX_MIME,
                size=stored["size"], file_hash=stored["sha256"], mongo_ref=stored["ref"],
                placeholders=result["placeholders"], is_active=activate, remark=remark,
                created_by=getattr(request.user, "name", ""))
        audit(request, "新建", "contract_template", f"{code} V{version}",
              before_after={"after": _item(t)}, note=f"合同模板 {name} V{version}")
        return Response({**_item(t), "version_count": ContractTemplate.objects.filter(code=code, is_deleted=False).count()},
                        status=201)


class ContractTemplateDetailView(APIView):
    """模板版本详情 / 编辑元信息 / 软删除（启用中的版本须先停用或切换）。"""
    perm_map = {"GET": "master.manage", "PUT": "master.manage", "DELETE": "master.manage"}

    def get(self, request, pk):
        t = _get(pk)
        return Response(_item(t))

    @transaction.atomic
    def put(self, request, pk):
        t = _get(pk)
        before = _item(t)
        name = str(request.data.get("name") or "").strip()
        remark = str(request.data.get("remark") or "").strip()[:200]
        if not name:
            raise Invalid("模板名称必填")
        t.name, t.remark = name, remark
        t.save(update_fields=["name", "remark"])
        audit(request, "修改", "contract_template", f"{t.code} V{t.version}",
              before_after={"before": before, "after": _item(t)},
              note=str(request.data.get("reason") or "模板元信息维护"))
        return Response(_item(t))

    @transaction.atomic
    def delete(self, request, pk):
        t = _get(pk)
        if t.is_active:
            raise Invalid("该版本正在启用，请先启用其他版本或停用后再删除")
        t.is_deleted = True
        t.save(update_fields=["is_deleted"])
        audit(request, "删除", "contract_template", f"{t.code} V{t.version}",
              before_after={"before": _item(t)}, note="合同模板版本删除（软删除）")
        return Response(status=204)


class ContractTemplateActivateView(APIView):
    """启用 / 停用版本；同一模板编号下仅一个版本启用。"""
    perm_map = {"POST": "master.manage"}

    @transaction.atomic
    def post(self, request, pk):
        t = _get(pk)
        active = bool(request.data.get("active"))
        if active:
            ContractTemplate.objects.filter(code=t.code, is_active=True).exclude(pk=t.pk).update(is_active=False)
        elif not t.is_active:
            return Response(_item(t))  # 已停用，幂等
        t.is_active = active
        t.save(update_fields=["is_active"])
        audit(request, "修改", "contract_template", f"{t.code} V{t.version}",
              before_after={"after": {"is_active": active}},
              note=f"合同模板版本{'启用' if active else '停用'}")
        return Response(_item(t))


class ContractTemplateFileView(APIView):
    """下载模板 .docx 本体。"""
    perm_map = {"GET": "master.manage"}

    def get(self, request, pk):
        t = _get(pk)
        stored = docstore.get(t.mongo_ref)
        if not stored:
            raise Invalid("模板文件丢失，请联系管理员")
        res = HttpResponse(stored["data"], content_type=t.mime or DOCX_MIME)
        res["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(t.file_name, safe='')}"
        return res
