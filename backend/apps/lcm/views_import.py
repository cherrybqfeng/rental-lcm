"""存量导入与月度对账接口。"""
from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Conflict, Illegal, Invalid

from . import importer as imp
from .models import ImportBatch, Reconciliation
from .services import n, paginate


def _batch(import_id) -> ImportBatch:
    b = ImportBatch.objects.filter(import_id=import_id).first()
    if not b:
        raise ApiError("NOT_FOUND", "导入批次不存在", 404)
    return b


def _item(b: ImportBatch, full=False):
    out = {"import_id": b.import_id, "source": b.source, "filename": b.filename, "status": b.status, "headers": b.headers,
           "mapping": b.mapping, "total": len(b.rows), "report": b.report or None, "result": b.result or None,
           "created_by": b.created_by, "created_at": timezone.localtime(b.created_at).strftime("%Y-%m-%d %H:%M")}
    out["targets"] = [{"key": k, "label": v[0], "required": v[1]} for k, v in imp.FIELDS[b.source].items()]
    if full:
        out["sample"] = b.rows[:5]
    return out


class ImportsView(APIView):
    perm_map = {"GET": "admin.manage", "POST": "admin.manage"}

    def get(self, request):
        return Response(paginate(request, ImportBatch.objects.defer("rows", "headers", "mapping", "report").order_by("-id"), lambda b: {
            "import_id": b.import_id, "source": b.source, "filename": b.filename, "status": b.status, "total": b.total_rows,
            "created_by": b.created_by, "created_at": timezone.localtime(b.created_at).strftime("%Y-%m-%d %H:%M"),
            "result": b.result or None}))

    @transaction.atomic
    def post(self, request):
        source = request.data.get("source")
        f = request.FILES.get("file")
        if source not in imp.FIELDS:
            raise Invalid("source 须为 contract_catalog / ledger")
        if not f:
            raise Invalid("缺少文件")
        try:
            headers, rows = imp.parse_file(f)
        except imp.ImportError_ as e:
            raise Invalid(str(e)) from None
        b = ImportBatch.objects.create(import_id=imp.next_import_id(), source=source, filename=f.name[:200], headers=headers, rows=rows, total_rows=len(rows),
                                       mapping=imp.auto_map(source, headers), created_by=request.user.name)
        audit(request, "新建", "import", b.import_id, note=f"上传 {f.name}（{len(rows)} 行，{source}）")
        return Response(_item(b, full=True), status=201)


class ImportDetailView(APIView):
    perm_map = {"GET": "admin.manage"}

    def get(self, request, import_id):
        return Response(_item(_batch(import_id), full=True))


class ImportMappingView(APIView):
    perm_map = {"PUT": "admin.manage"}

    @transaction.atomic
    def put(self, request, import_id):
        b = _batch(import_id)
        if b.status == "executed":
            raise Illegal("该批次已执行，不可再改映射")
        mapping = request.data.get("mapping")
        if not isinstance(mapping, dict):
            raise Invalid("mapping 须为 {表头: 目标字段}")
        valid = set(imp.FIELDS[b.source])
        used: dict[str, str] = {}
        clean = {}
        for h, key in mapping.items():
            if not key:
                continue
            if h not in b.headers:
                raise Invalid(f"表头「{h}」不在文件中")
            if key not in valid:
                raise Invalid(f"未知目标字段「{key}」")
            if key in used:
                raise Invalid(f"目标字段「{imp.FIELDS[b.source][key][0]}」被「{used[key]}」与「{h}」重复映射")
            used[key] = h
            clean[h] = key
        miss = imp.missing_required(b.source, clean)
        if miss:
            raise Invalid("必填字段未映射：" + "、".join(miss), [{"field": m, "reason": "未映射"} for m in miss])
        b.mapping = clean
        b.report = imp.validate(b)
        b.status = "validated"
        b.save()
        audit(request, "修改", "import", b.import_id, note=f"映射并校验：错误 {len(b.report['errors'])}，警告 {len(b.report['warnings'])}")
        return Response(_item(b, full=True))


class ImportExecuteView(APIView):
    perm_map = {"POST": "admin.manage"}

    @transaction.atomic
    def post(self, request, import_id):
        b = ImportBatch.objects.select_for_update().filter(import_id=import_id).first()
        if not b:
            raise ApiError("NOT_FOUND", "导入批次不存在", 404)
        if b.status == "executed":
            raise Conflict("该批次已执行，不可重复导入")
        if b.status != "validated":
            raise Illegal("请先完成字段映射与校验")
        b.report = imp.validate(b)  # 执行前再校验一次：期间数据可能已变（如他人导入了同合同号）
        if b.report["errors"]:
            b.save(update_fields=["report"])
            raise Invalid(f"存在 {b.report['error_rows']} 行错误，导入被阻断；请修正文件后重新上传", b.report["errors"][:20])
        b.result = imp.execute(b, request.user.name)
        b.status, b.executed_at = "executed", timezone.now()
        b.save()
        audit(request, "新建", "import", b.import_id, note=f"执行导入：{b.result}")
        return Response(_item(b, full=False))


class ImportReportView(APIView):
    perm_map = {"GET": "admin.manage"}

    def get(self, request, import_id):
        b = _batch(import_id)
        return Response({"import_id": b.import_id, "filename": b.filename, "status": b.status, "report": b.report, "result": b.result})


# ───────────── 月度对账 ─────────────
def _recon(r: Reconciliation):
    return {"id": r.id, "month": r.month, "basis": r.basis, "system_total": n(r.system_total), "source_total": n(r.source_total),
            "diff": n(r.diff), "items": r.items, "status": r.status, "created_by": r.created_by, "signed_by": r.signed_by or None,
            "signed_at": timezone.localtime(r.signed_at).strftime("%Y-%m-%d %H:%M") if r.signed_at else None,
            "created_at": timezone.localtime(r.created_at).strftime("%Y-%m-%d %H:%M")}


class ReconciliationsView(APIView):
    perm_map = {"GET": "receivable.manage", "POST": "receivable.manage"}

    def get(self, request):
        qs = Reconciliation.objects.order_by("-id")
        if request.query_params.get("month"):
            qs = qs.filter(month=request.query_params["month"])
        return Response({"items": [_recon(r) for r in qs[:50]]})

    @transaction.atomic
    def post(self, request):
        month, basis = request.data.get("month", ""), request.data.get("basis", "receivable")
        if len(month) != 7 or month[4] != "-" or not (month[:4] + month[5:]).isdigit() or not 1 <= int(month[5:]) <= 12:
            raise Invalid("month 须为 YYYY-MM")
        if basis not in ("receivable", "received"):
            raise Invalid("basis 须为 receivable（应收）/ received（已收）")
        f = request.FILES.get("file")
        if not f:
            raise Invalid("缺少源表文件（.xlsx / .csv）")
        try:
            source = imp.parse_recon_source(f)
        except imp.ImportError_ as e:
            raise Invalid(str(e)) from None
        system = imp.system_by_tenant(month, basis)
        st, so, items = imp.reconcile(system, source)
        r = Reconciliation.objects.create(month=month, basis=basis, system_total=st, source_total=so, diff=st - so, items=items,
                                          status="已签认" if not items else "待确认", created_by=request.user.name,
                                          **({"signed_by": request.user.name, "signed_at": timezone.now()} if not items else {}))
        audit(request, "新建", "reconciliation", r.id, note=f"{month} {basis}：系统 {st} / 源表 {so} / 差异 {st - so}，{len(items)} 项差异")
        return Response(_recon(r), status=201)


class ReconciliationItemView(APIView):
    perm_map = {"POST": "receivable.manage"}

    @transaction.atomic
    def post(self, request, rid, idx):
        r = Reconciliation.objects.select_for_update().filter(pk=rid).first()
        if not r:
            raise ApiError("NOT_FOUND", "对账记录不存在", 404)
        if r.status == "已签认":
            raise Illegal("已签认的对账不可再改")
        if not 0 <= idx < len(r.items):
            raise Invalid("差异项不存在")
        note = (request.data.get("note") or "").strip()
        if not note:
            raise Invalid("确认差异须填写原因 / 处理说明")
        r.items[idx]["status"], r.items[idx]["note"] = "已确认", note
        r.save(update_fields=["items"])
        audit(request, "修改", "reconciliation", r.id, note=f"确认差异 {r.items[idx]['tenant']}：{note}")
        return Response(_recon(r))


class ReconciliationSignView(APIView):
    perm_map = {"POST": "receivable.manage"}

    @transaction.atomic
    def post(self, request, rid):
        r = Reconciliation.objects.select_for_update().filter(pk=rid).first()
        if not r:
            raise ApiError("NOT_FOUND", "对账记录不存在", 404)
        if r.status == "已签认":
            raise Conflict("已签认")
        left = [i["tenant"] for i in r.items if i["status"] != "已确认"]
        if left:
            raise Conflict(f"仍有 {len(left)} 项差异未确认：{'、'.join(left[:5])}")
        r.status, r.signed_by, r.signed_at = "已签认", request.user.name, timezone.now()
        r.save()
        audit(request, "审批", "reconciliation", r.id, note=f"签认 {r.month} 对账（差异 {r.diff}）")
        return Response(_recon(r))
