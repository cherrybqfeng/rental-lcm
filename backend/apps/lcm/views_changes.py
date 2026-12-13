"""变更单与收款计划逐期编辑接口。"""
from datetime import date

from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Conflict, Illegal, Invalid

from domain.money import D, q2

from . import changes as chg
from .billing import create_tax_bill
from .constants import CATS
from .models import Change, Receivable
from .services import d, get_contract, paginate, receivable_item


def change_item(x: Change):
    return {"no": x.no, "contract_no": x.contract.contract_no, "tenant": x.contract.tenant.name, "type": x.type, "status": x.status,
            "before_after": x.before_after, "effective_at": d(x.effective_at), "approved_by": x.approved_by, "doc_ref": x.doc_ref,
            "note": x.note, "created_by": x.created_by, "created_at": timezone.localtime(x.created_at).strftime("%Y-%m-%d %H:%M")}


class ChangesView(APIView):
    perm_map = {"GET": "contract.view", "POST": "contract.create"}

    def get(self, request, cid):
        c = get_contract(cid)
        return Response({"items": [change_item(x) for x in c.changes.select_related("contract__tenant").order_by("-id")]})

    @transaction.atomic
    def post(self, request, cid):
        c = get_contract(cid)
        b = request.data
        eff = None
        if b.get("effective_at"):
            try:
                eff = date.fromisoformat(b["effective_at"])
            except ValueError:
                raise Invalid("effective_at 日期格式须为 YYYY-MM-DD") from None
        ba = chg.build_before_after(c, b.get("type"), b.get("after"), eff)
        x = Change.objects.create(no=chg.next_change_no(), contract=c, type=b["type"], status="draft", before_after=ba, effective_at=eff,
                                  doc_ref=(b.get("doc_ref") or "").strip()[:40], note=(b.get("note") or "")[:300], created_by=request.user.name)
        audit(request, "新建", "change", x.no, before_after=ba, note=f"{c.contract_no} {x.type}变更")
        return Response(change_item(x), status=201)


class ChangeListView(APIView):
    """全局变更单列表（审批人看待审批）。"""
    perm_map = {"GET": "contract.view"}

    def get(self, request):
        qs = Change.objects.select_related("contract__tenant").order_by("-id")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response(paginate(request, qs, change_item))


class ChangeDetailView(APIView):
    """草稿阶段补充 / 修改补充协议编号、说明、生效日（仅申请人本人）。"""
    perm_map = {"PATCH": "contract.create"}

    @transaction.atomic
    def patch(self, request, no):
        x = Change.objects.select_for_update().select_related("contract__tenant").filter(no=no).first()
        if not x:
            raise ApiError("NOT_FOUND", "变更单不存在", 404)
        if x.status != "draft":
            raise Illegal("仅草稿状态的变更单可修改")
        if x.created_by != request.user.name and request.user.main_role_name != "系统管理员":
            raise ApiError("FORBIDDEN", "仅申请人或系统管理员可修改", 403)
        b, before = request.data, {}
        if "doc_ref" in b:
            before["doc_ref"], x.doc_ref = x.doc_ref, str(b["doc_ref"]).strip()[:40]
        if "note" in b:
            before["note"], x.note = x.note, str(b["note"])[:300]
        if "effective_at" in b:
            try:
                new = date.fromisoformat(b["effective_at"])
            except ValueError:
                raise Invalid("effective_at 日期格式须为 YYYY-MM-DD") from None
            c = x.contract
            if not (c.rent_start <= new <= c.end_date):
                raise Invalid("生效日须在合同租期内")
            before["effective_at"], x.effective_at = d(x.effective_at), new
        x.save()
        audit(request, "修改", "change", x.no, before_after=before)
        return Response(change_item(x))


class ChangeApplyDueView(APIView):
    perm_map = {"POST": "approval.execute"}

    def post(self, request):
        done = chg.apply_due_changes(actor=request.user.name)
        for no in done:
            audit(request, "修改", "change", no, note="生效日已到，自动生效")
        return Response({"applied": done})


class ContractBillsView(APIView):
    """收款计划手动新增科目账单（物业费 / 水电费 / 押金等）。"""
    perm_map = {"POST": "plan.edit_unreconciled"}

    @transaction.atomic
    def post(self, request, cid):
        c = get_contract(cid)
        if c.lc not in ("leasing", "amended", "signed", "expired"):
            raise Conflict("该合同当前状态不可编辑收款计划")
        body = request.data
        cat = str(body.get("cat") or "").strip()
        if cat not in CATS:
            raise Invalid(f"收款科目须为：{' / '.join(CATS)}")
        try:
            amount = q2(D(str(body.get("amount"))))
        except Exception:
            raise Invalid("应收金额须为数字") from None
        if amount <= 0:
            raise Invalid("应收金额须大于 0")
        try:
            due = date.fromisoformat(str(body.get("due_date")))
        except ValueError:
            raise Invalid("应付日格式须为 YYYY-MM-DD") from None
        try:
            seq = max((b.seq for b in c.receivables.all()), default=0) + 1
        except AttributeError:
            seq = 1
        # 账单号：BL-YYYYMM-MxxxNN，9 段前缀区分手动新增，循环确保唯一
        ym = due.strftime("%Y%m")
        n = 1
        while True:
            bill_no = f"BL-{ym}-M{c.id:03d}{n:02d}"
            if not Receivable.objects.filter(bill_no=bill_no).exists():
                break
            n += 1
        grace = int(body.get("grace_days") or 0)
        if not 0 <= grace <= 60:
            raise Invalid("宽限天数须在 0–60 之间")
        b = Receivable.objects.create(
            bill_no=bill_no, contract=c, seq=seq, period_from=due, period_to=due,
            due_date=due, grace_days=grace, cat=cat, amount=amount,
            tax_point=c.tax_point, account_tail=c.account_tail,
            entity_name=c.entity_name, entity_credit_code=c.entity.credit_code if c.entity_id else "")
        tax = create_tax_bill(b) if cat == "房租" else None
        # 计入计划合计（房租附带的税金一并计入）
        c.plan_total = (D(str(c.plan_total)) if c.plan_total is not None else D(0)) + amount + (tax.amount if tax else D(0))
        c.save(update_fields=["plan_total"])
        audit(request, "新建", "bill", bill_no,
              before_after={"after": {"cat": cat, "amount": float(amount), "due_date": due.isoformat()}},
              note=body.get("reason") or f"新增科目账单 {cat}")
        out = receivable_item(b)
        out["plan_total"] = float(c.plan_total)
        return Response(out, status=201)


class ReceivableEditView(APIView):
    """收款计划逐期编辑（未核销期次）：应付日 / 金额 / 宽限天数 / 收款科目，须填原因，前后值留痕。"""
    perm_map = {"PATCH": "plan.edit_unreconciled"}

    @transaction.atomic
    def patch(self, request, bill_no):
        r = Receivable.objects.select_for_update().select_related("contract__tenant").filter(bill_no=bill_no).first()
        if not r:
            raise ApiError("NOT_FOUND", "账单不存在", 404)
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("请填写修改原因（写入审计）", [{"field": "reason", "reason": "必填"}])
        if r.contract.lc not in ("leasing", "amended", "signed", "expired"):
            raise Conflict("该合同当前状态不可编辑收款计划")
        ba = chg.edit_bill(r, request.data)
        c = r.contract
        before_total = c.plan_total
        chg._sum_plan(c)
        audit(request, "修改", "bill", r.bill_no, before_after=ba, note=reason)
        out = receivable_item(r)
        out["plan_total"] = float(c.plan_total)
        out["plan_total_before"] = float(before_total) if before_total is not None else None
        out["scope"] = ba.get("scope")
        out["cascade_count"] = ba.get("cascade_count", 0)
        out["cascade_errors"] = ba.get("cascade_errors", [])
        return Response(out)


class ReceivableEditRetryView(APIView):
    """重试级联更新失败的期次。"""
    perm_map = {"POST": "plan.edit_unreconciled"}

    @transaction.atomic
    def post(self, request, bill_no):
        r = Receivable.objects.select_for_update().select_related("contract__tenant").filter(bill_no=bill_no).first()
        if not r:
            raise ApiError("NOT_FOUND", "账单不存在", 404)
        failed_bills = request.data.get("failed_bills", [])
        if not failed_bills:
            raise Invalid("请提供需要重试的失败期次列表", [{"field": "failed_bills", "reason": "必填"}])
        if r.contract.lc not in ("leasing", "amended", "signed", "expired"):
            raise Conflict("该合同当前状态不可编辑收款计划")

        result = chg.retry_cascade_edit(r, failed_bills)
        c = r.contract
        before_total = c.plan_total
        chg._sum_plan(c)

        audit(request, "修改", "bill", r.bill_no, note=f"重试级联更新 {result['retry_count']} 期")
        return Response({
            "scope": result["scope"],
            "cascade_count": result["cascade_count"],
            "cascade_errors": result["cascade_errors"],
            "retry_count": result["retry_count"],
            "plan_total": float(c.plan_total),
            "plan_total_before": float(before_total) if before_total is not None else None,
        })
