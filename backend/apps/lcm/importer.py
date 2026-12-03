"""存量导入：文件解析、字段映射、逐行校验、原子入库，以及月度对账的源表解析。
纯逻辑集中在此，视图层只做参数与权限。"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from domain.money import D, q2

from .models import Building, Contract, ContractUnit, ImportBatch, Receipt, Receivable, Tenant, Unit

MAX_ROWS = 5000
MAX_BYTES = 10 * 1024 * 1024

# 目标字段：key → (中文名, 是否必填, 自动匹配用的表头同义词)
FIELDS = {
    "contract_catalog": {
        "contract_no": ("合同号", True, ["合同号", "合同编号", "合同no", "contract_no", "contractno"]),
        "tenant": ("承租人", True, ["承租人", "承租人名称", "客户", "客户名称", "租户", "tenant"]),
        "unit_id": ("房号", True, ["房号", "房间", "房源", "unit", "unit_id"]),
        "area": ("计租面积", True, ["面积", "计租面积", "租赁面积", "招租面积", "area"]),
        "monthly_rent": ("月租金", True, ["月租金", "月租", "租金", "monthly_rent"]),
        "rent_start": ("起租日", True, ["起租日", "起租日期", "租期起", "开始日期", "rent_start"]),
        "end_date": ("到期日", True, ["到期日", "到期日期", "租期止", "结束日期", "end_date"]),
        "status": ("状态", False, ["状态", "合同状态", "status"]),
        "sign_date": ("签约日", False, ["签约日", "签约日期", "sign_date"]),
        "deposit_amount": ("押金", False, ["押金", "押金金额", "deposit"]),
        "remark": ("备注", False, ["备注", "说明", "remark"]),
    },
    "ledger": {
        "contract_no": ("合同号", True, ["合同号", "合同编号", "contract_no"]),
        "due_date": ("应付日", True, ["应付日", "应付日期", "日期", "到期日", "due_date"]),
        "amount": ("应收金额", True, ["应收", "应收金额", "金额", "amount"]),
        "received": ("已收金额", False, ["已收", "已收金额", "实收", "received"]),
        "cat": ("科目", False, ["科目", "费用类型", "类型", "cat"]),
        "period_from": ("期间起", False, ["期间起", "起", "period_from"]),
        "period_to": ("期间止", False, ["期间止", "止", "period_to"]),
        "paid_date": ("收款日", False, ["收款日", "收款日期", "核销日", "paid_date"]),
        "voucher_no": ("凭证号", False, ["凭证号", "流水号", "voucher_no"]),
    },
}
LC_MAP = {"在租": "leasing", "履约中": "leasing", "已到期": "expired", "到期": "expired", "退租中": "vacating",
          "已终止": "terminated", "已退租": "terminated", "终止": "terminated", "已签约": "signed"}
CATS = {"房租", "物业费", "押金", "水电费", "税金", "风口费", "其他"}


class ImportError_(Exception):
    """文件无法解析等致命错误（整批不可用）。"""


# ───────────── 解析 ─────────────
def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def parse_file(f) -> tuple[list[str], list[list[str]]]:
    name = (getattr(f, "name", "") or "").lower()
    if f.size > MAX_BYTES:
        raise ImportError_("文件超过 10MB 上限")
    data = f.read()
    if name.endswith(".xlsx"):
        import openpyxl

        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as e:  # noqa: BLE001
            raise ImportError_(f"无法读取 Excel 文件：{e}") from None
        raw = [[_cell(c) for c in r] for r in wb.worksheets[0].iter_rows(values_only=True)]
    elif name.endswith(".csv"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("gbk", errors="replace")
        raw = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text))]
    else:
        raise ImportError_("仅支持 .xlsx / .csv 文件")
    raw = [r for r in raw if any(c for c in r)]
    if not raw:
        raise ImportError_("文件为空")
    headers = [h or f"列{i + 1}" for i, h in enumerate(raw[0])]
    if len(set(headers)) != len(headers):
        raise ImportError_("表头有重复列名，请先修正文件")
    rows = [r + [""] * (len(headers) - len(r)) for r in raw[1:]]
    rows = [r[: len(headers)] for r in rows]
    if len(rows) > MAX_ROWS:
        raise ImportError_(f"单次最多导入 {MAX_ROWS} 行，当前 {len(rows)} 行，请分批")
    if not rows:
        raise ImportError_("文件只有表头，没有数据行")
    return headers, rows


def _norm(s: str) -> str:
    return re.sub(r"[\s_\-（）()]", "", s).lower()


def auto_map(source: str, headers: list[str]) -> dict[str, str]:
    """按同义词自动匹配：表头 → 目标字段；每个目标字段只被一个表头占用。"""
    taken: set[str] = set()
    out: dict[str, str] = {}
    for h in headers:
        for key, (_, _, syn) in FIELDS[source].items():
            if key not in taken and _norm(h) in {_norm(x) for x in syn}:
                out[h] = key
                taken.add(key)
                break
    return out


# ───────────── 值解析 ─────────────
def p_date(s: str) -> date | None:
    s = s.strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?$", s)
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def p_num(s: str) -> Decimal | None:
    s = re.sub(r"[¥￥,\s元]", "", s or "")
    if not s:
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def split_units(s: str) -> list[str]:
    return [u.strip() for u in re.split(r"[、,，;；\n]+", s) if u.strip()]


UNIT_RE = re.compile(r"^[^|\s]+\|[^|\s]+\|[^|\s]+$")


def _row_dict(batch: ImportBatch, row: list[str]) -> dict[str, str]:
    idx = {h: i for i, h in enumerate(batch.headers)}
    return {key: row[idx[h]] for h, key in batch.mapping.items() if h in idx and key}


def missing_required(source: str, mapping: dict[str, str]) -> list[str]:
    mapped = set(mapping.values())
    return [name for key, (name, req, _) in FIELDS[source].items() if req and key not in mapped]


# ───────────── 校验 ─────────────
def validate(batch: ImportBatch) -> dict:
    """返回 {errors, warnings, valid, total}；每条 {row, field, message}（row 为文件行号，表头为第 1 行）。"""
    errors: list[dict] = []
    warnings: list[dict] = []
    bad_rows: set[int] = set()

    def err(r, field, msg):
        errors.append({"row": r, "field": field, "message": msg})
        bad_rows.add(r)

    def warn(r, field, msg):
        warnings.append({"row": r, "field": field, "message": msg})

    today = timezone.localdate()
    if batch.source == "contract_catalog":
        seen_no: dict[str, int] = {}
        active_units: dict[str, int] = {}
        existing_no = set(Contract.objects.values_list("contract_no", flat=True))
        existing_units = {u.unit_id: u for u in Unit.objects.filter(is_deleted=False)}
        existing_tenants = set(Tenant.objects.values_list("name", flat=True))
        new_tenants: set[str] = set()
        for i, raw in enumerate(batch.rows):
            r = i + 2
            v = _row_dict(batch, raw)
            no = v.get("contract_no", "").strip()
            if not no:
                err(r, "contract_no", "合同号必填")
            elif len(no) > 16:
                err(r, "contract_no", "合同号不得超过 16 个字符")
            elif no in existing_no:
                err(r, "contract_no", f"合同号 {no} 已存在于系统")
            elif no in seen_no:
                err(r, "contract_no", f"合同号 {no} 与第 {seen_no[no]} 行重复")
            else:
                seen_no[no] = r
            t = v.get("tenant", "").strip()
            if not t:
                err(r, "tenant", "承租人必填")
            elif t not in existing_tenants and t not in new_tenants:
                new_tenants.add(t)
                warn(r, "tenant", f"客户「{t}」不存在，将新建（准入状态按『通过』，等级 B）")
            start, end = p_date(v.get("rent_start", "")), p_date(v.get("end_date", ""))
            if start is None:
                err(r, "rent_start", "起租日缺失或格式错误（应为 YYYY-MM-DD）")
            if end is None:
                err(r, "end_date", "到期日缺失或格式错误（应为 YYYY-MM-DD）")
            if start and end and end <= start:
                err(r, "end_date", "到期日须晚于起租日")
            if v.get("sign_date", "").strip() and p_date(v["sign_date"]) is None:
                err(r, "sign_date", "签约日格式错误")
            area, rent = p_num(v.get("area", "")), p_num(v.get("monthly_rent", ""))
            if area is None or area <= 0:
                err(r, "area", "面积须为大于 0 的数字")
            if rent is None or rent < 0:
                err(r, "monthly_rent", "月租金须为不小于 0 的数字")
            if v.get("deposit_amount", "").strip() and (p_num(v["deposit_amount"]) is None):
                err(r, "deposit_amount", "押金须为数字")
            st = v.get("status", "").strip()
            lc = LC_MAP.get(st) if st else None
            if st and lc is None:
                warn(r, "status", f"状态「{st}」无法识别，将按日期推断")
            if lc is None and end:
                lc = "expired" if end < today else "leasing"
            if lc == "vacating":
                warn(r, "status", "退租中的存量合同没有退租单，导入后请到退租管理补办")
            units = split_units(v.get("unit_id", ""))
            if not units:
                err(r, "unit_id", "房号必填")
            for u in units:
                if not UNIT_RE.match(u):
                    err(r, "unit_id", f"房号「{u}」格式须为 楼|幢|房号（如 3|A|1203）")
                    continue
                if u not in existing_units:
                    warn(r, "unit_id", f"房号 {u} 不存在，将新建")
                if lc in ("leasing", "expired", "vacating"):
                    if u in existing_units and existing_units[u].unit_status in ("在租", "退租中"):
                        err(r, "unit_id", f"房号 {u} 当前已被占用（{existing_units[u].unit_status}）")
                    elif u in active_units:
                        err(r, "unit_id", f"房号 {u} 与第 {active_units[u]} 行的在租合同冲突")
                    else:
                        active_units[u] = r
            if len(units) > 1 and area:
                warn(r, "area", f"{len(units)} 个房号，面积将平均分摊")
    else:  # ledger
        existing = defaultdict(set)
        for c, d, cat in Receivable.objects.filter(void=False).values_list("contract__contract_no", "due_date", "cat"):
            existing[c].add((d, cat))
        contracts = set(Contract.objects.values_list("contract_no", flat=True))
        seen: dict[tuple, int] = {}
        for i, raw in enumerate(batch.rows):
            r = i + 2
            v = _row_dict(batch, raw)
            no = v.get("contract_no", "").strip()
            if not no:
                err(r, "contract_no", "合同号必填")
            elif no not in contracts:
                err(r, "contract_no", f"合同 {no} 不存在（请先导入合同目录）")
            due = p_date(v.get("due_date", ""))
            if due is None:
                err(r, "due_date", "应付日缺失或格式错误（应为 YYYY-MM-DD）")
            amount = p_num(v.get("amount", ""))
            if amount is None or amount <= 0:
                err(r, "amount", "应收金额须为大于 0 的数字")
            rec = p_num(v.get("received", "")) if v.get("received", "").strip() else D(0)
            if rec is None or rec < 0:
                err(r, "received", "已收金额须为不小于 0 的数字")
            elif amount is not None and amount > 0 and rec > amount:
                err(r, "received", "已收金额不得大于应收金额")
            for f in ("period_from", "period_to", "paid_date"):
                if v.get(f, "").strip() and p_date(v[f]) is None:
                    err(r, f, f"{FIELDS['ledger'][f][0]}格式错误")
            cat = v.get("cat", "").strip() or "房租"
            if cat not in CATS:
                warn(r, "cat", f"科目「{cat}」不在常用科目内，将原样导入")
            if rec and rec > 0 and not v.get("paid_date", "").strip():
                warn(r, "paid_date", "有已收金额但无收款日，将以应付日作为收款日")
            if no in contracts and due:
                key = (no, due, cat)
                if (due, cat) in existing.get(no, set()):
                    err(r, "due_date", f"系统已有该合同 {due} 的「{cat}」账单（防止重复导入）")
                elif key in seen:
                    err(r, "due_date", f"与第 {seen[key]} 行重复（同合同同应付日同科目）")
                else:
                    seen[key] = r
    total = len(batch.rows)
    return {"errors": errors, "warnings": warnings, "total": total, "valid": total - len(bad_rows), "error_rows": len(bad_rows)}


# ───────────── 执行 ─────────────
def _next_tenant_id() -> str:
    last = Tenant.objects.order_by("-id").values_list("tenant_id", flat=True).first()
    n = int(re.sub(r"\D", "", last or "0") or 0) + 1
    return f"T-{n:05d}"


def _floor(room: str) -> int:
    digits = re.sub(r"\D", "", room)
    return int(digits[:-2]) if len(digits) >= 3 else 0


@transaction.atomic
def execute(batch: ImportBatch, operator: str) -> dict:
    today = timezone.localdate()
    if batch.source == "contract_catalog":
        made_t = made_u = 0
        tot_area = tot_rent = D(0)
        for raw in batch.rows:
            v = _row_dict(batch, raw)
            tenant = Tenant.objects.filter(name=v["tenant"].strip()).first()
            if not tenant:
                tenant = Tenant.objects.create(tenant_id=_next_tenant_id(), name=v["tenant"].strip(), tenant_base=v["tenant"].strip(),
                                               kyc_status="通过", credit_level="B", source_channel="存量导入")
                made_t += 1
            start, end = p_date(v["rent_start"]), p_date(v["end_date"])
            area, rent = q2(p_num(v["area"])), q2(p_num(v["monthly_rent"]))
            st = v.get("status", "").strip()
            lc = LC_MAP.get(st) or ("expired" if end < today else "leasing")
            sign = p_date(v.get("sign_date", "")) or start
            deposit = q2(p_num(v["deposit_amount"])) if v.get("deposit_amount", "").strip() else q2(rent * 3)
            c = Contract.objects.create(
                contract_no=v["contract_no"].strip(), tenant=tenant, area=area, sign_date=sign, effective_date=sign, delivery_date=sign,
                rent_start=start, end_date=end, price_day=(rent * 12 / 365 / area).quantize(Decimal("0.0001")), monthly_rent=rent,
                deposit_amount=deposit, lc=lc, created_by=f"存量导入:{operator}", remark=(v.get("remark", "") or "")[:500])
            units = split_units(v["unit_id"])
            share = q2(area / len(units))
            for k, uid in enumerate(units):
                unit = Unit.objects.filter(unit_id=uid, is_deleted=False).first()
                if not unit:
                    a, b_, room = uid.split("|")
                    bid = "B-" + (re.sub(r"\D", "", a).zfill(2) or a)
                    bld, _ = Building.objects.get_or_create(building_id=bid, defaults={"building_name": f"{a} 号楼"})
                    unit = Unit.objects.create(unit_id=uid, building=bld, block=b_, room=room, floor_num=_floor(room), rent_area=share)
                    made_u += 1
                ContractUnit.objects.create(contract=c, unit=unit, rent_area=share if k < len(units) - 1 else area - share * (len(units) - 1),
                                            is_primary=(k == 0), start_date=start, end_date=end if lc == "terminated" else None)
                if lc in ("leasing", "expired"):
                    unit.unit_status = "在租"
                    unit.save(update_fields=["unit_status"])
                elif lc == "vacating":
                    unit.unit_status = "退租中"
                    unit.save(update_fields=["unit_status"])
            tot_area += area
            tot_rent += rent
        nos = [_row_dict(batch, r)["contract_no"].strip() for r in batch.rows]
        db = Contract.objects.filter(contract_no__in=nos)
        db_area = sum((c.area for c in db), D(0))
        db_rent = sum((c.monthly_rent for c in db), D(0))
        result = {"inserted_contracts": db.count(), "inserted_tenants": made_t, "inserted_units": made_u,
                  "totals": {"file": {"contracts": len(nos), "area": float(tot_area), "monthly_rent": float(tot_rent)},
                             "system": {"contracts": db.count(), "area": float(db_area), "monthly_rent": float(db_rent)}}}
        result["match"] = result["totals"]["file"] == result["totals"]["system"]
        return result
    # ledger
    seq_next: dict[str, int] = {}
    created: list[Receivable] = []
    f_amount = f_recv = D(0)
    for i, raw in enumerate(batch.rows):
        v = _row_dict(batch, raw)
        c = Contract.objects.get(contract_no=v["contract_no"].strip())
        due = p_date(v["due_date"])
        amount = q2(p_num(v["amount"]))
        rec = q2(p_num(v["received"])) if v.get("received", "").strip() else D(0)
        seq = seq_next.get(c.contract_no) or ((c.receivables.order_by("-seq").values_list("seq", flat=True).first() or 0) + 1)
        seq_next[c.contract_no] = seq + 1
        pf = p_date(v.get("period_from", "")) or due
        pt = p_date(v.get("period_to", "")) or due
        paid = p_date(v.get("paid_date", "")) or due
        bill = Receivable.objects.create(bill_no=f"BL-{batch.import_id[4:]}-{i + 1:04d}", contract=c, seq=seq, period_from=pf, period_to=pt,
                                         due_date=due, cat=(v.get("cat", "").strip() or "房租"), amount=amount, received=rec,
                                         paid_date=paid if rec > 0 else None)
        if rec > 0:
            Receipt.objects.create(receivable=bill, amount=rec, paid_date=paid, voucher_no=(v.get("voucher_no", "") or "")[:40],
                                   remark="存量导入", operator=operator)
        created.append(bill)
        f_amount += amount
        f_recv += rec
    s_amount = sum((b.amount for b in created), D(0))
    s_recv = sum((b.received for b in created), D(0))
    result = {"inserted_ledgers": len(created),
              "totals": {"file": {"rows": len(batch.rows), "amount": float(f_amount), "received": float(f_recv), "outstanding": float(f_amount - f_recv)},
                         "system": {"rows": len(created), "amount": float(s_amount), "received": float(s_recv), "outstanding": float(s_amount - s_recv)}}}
    result["match"] = result["totals"]["file"] == result["totals"]["system"]
    return result


def next_import_id() -> str:
    day = timezone.localdate().strftime("%Y%m%d")
    n = ImportBatch.objects.filter(import_id__startswith=f"IMP-{day}-").count() + 1
    return f"IMP-{day}-{n:03d}"


# ───────────── 月度对账：源表解析 ─────────────
def parse_recon_source(f) -> dict[str, Decimal]:
    """源表需含「承租人 / 客户」与「金额 / 应收 / 已收」两列；同一承租人多行合并求和。"""
    headers, rows = parse_file(f)
    ti = next((i for i, h in enumerate(headers) if _norm(h) in {_norm(x) for x in ["承租人", "承租人名称", "客户", "客户名称", "租户", "tenant"]}), None)
    ai = next((i for i, h in enumerate(headers) if _norm(h) in {_norm(x) for x in ["金额", "应收", "应收金额", "已收", "已收金额", "实收", "amount"]}), None)
    if ti is None or ai is None:
        raise ImportError_("源表须包含「承租人」列与「金额」列（表头名可为 承租人/客户/租户、金额/应收/已收）")
    out: dict[str, Decimal] = defaultdict(lambda: D(0))
    for k, r in enumerate(rows):
        name = r[ti].strip()
        if not name:
            continue
        amt = p_num(r[ai])
        if amt is None:
            raise ImportError_(f"第 {k + 2} 行金额「{r[ai]}」不是数字")
        out[name] += q2(amt)
    return dict(out)


def system_by_tenant(month: str, basis: str) -> dict[str, Decimal]:
    y, m = int(month[:4]), int(month[5:7])
    out: dict[str, Decimal] = defaultdict(lambda: D(0))
    if basis == "receivable":
        for r in Receivable.objects.filter(void=False, due_date__year=y, due_date__month=m).select_related("contract__tenant"):
            out[r.contract.tenant.name] += r.amount
    else:
        for r in Receipt.objects.filter(paid_date__year=y, paid_date__month=m).select_related("receivable__contract__tenant"):
            out[r.receivable.contract.tenant.name] += r.amount
    return dict(out)


def reconcile(system: dict[str, Decimal], source: dict[str, Decimal]) -> tuple[Decimal, Decimal, list[dict]]:
    items = []
    for name in sorted(set(system) | set(source)):
        s, o = system.get(name, D(0)), source.get(name, D(0))
        diff = q2(s - o)
        if abs(diff) >= Decimal("0.005"):
            note = "系统有、源表无" if name not in source else "源表有、系统无" if name not in system else ""
            items.append({"tenant": name, "system": float(s), "source": float(o), "diff": float(diff), "status": "待确认", "note": note})
    return q2(sum(system.values(), D(0))), q2(sum(source.values(), D(0))), items
