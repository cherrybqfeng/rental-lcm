"""生成演示数据（全部为虚构）：存量合同目录 + 台账，供「系统管理 → 存量导入」上传。

用法（在 backend 虚拟环境里，需要 openpyxl）：
    python deploy/demo-data/make_demo_data.py [输出目录] [基准日 YYYY-MM-DD]
输出：演示_合同目录.xlsx（先导入，来源选「合同目录」）、演示_台账.xlsx（后导入，来源选「台账」）。
日期相对基准日（默认今天）生成，所以「90 天内到期」「逾期未收」「退租中」等画面都有数据。
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

CATALOG_HEAD = ["合同号", "承租人", "房号", "面积", "月租金", "起租日", "到期日", "状态", "签约日", "押金", "备注"]
LEDGER_HEAD = ["合同号", "应付日", "应收", "已收", "科目", "期间起", "期间止", "收款日", "凭证号"]

# (合同号, 承租人, 房号, 面积, 日单价, 起租偏移月, 租期月数, 状态)
# 偏移月：起租日 = 基准日所在月 1 日 往前 N 个月
SPEC = [
    ("DEMO-001", "演示科技有限公司", "8|A|0801", 320, 3.2, 14, 36, "在租"),
    ("DEMO-002", "示例贸易有限公司", "8|A|0802", 180, 2.9, 20, 36, "在租"),
    ("DEMO-003", "样本咨询有限公司", "8|A|0903", 260, 3.0, 33, 36, "在租"),      # 约 3 个月后到期
    ("DEMO-004", "虚构设计工作室", "8|B|1001", 120, 3.4, 10, 24, "在租"),
    ("DEMO-005", "测试网络科技有限公司", "8|B|1002、8|B|1003", 400, 2.8, 6, 36, "在租"),
    ("DEMO-006", "范例教育科技有限公司", "8|B|1101", 150, 3.1, 23, 24, "在租"),   # 约 1 个月后到期
    ("DEMO-007", "占位文化传媒有限公司", "8|C|1201", 210, 3.0, 36, 36, "已到期"),
    ("DEMO-008", "演练物流有限公司", "8|C|1202", 95, 2.7, 22, 36, "退租中"),
    ("DEMO-009", "模拟金融服务有限公司", "8|C|1203", 300, 3.6, 40, 36, "已终止"),
    ("DEMO-010", "示意医疗器械有限公司", "8|C|1301", 175, 3.3, 3, 36, "在租"),
]


def _first_of_month(d: date, back: int) -> date:
    m = d.year * 12 + d.month - 1 - back
    return date(m // 12, m % 12 + 1, 1)


def _add_months(d: date, n: int) -> date:
    m = d.year * 12 + d.month - 1 + n
    return date(m // 12, m % 12 + 1, 1)


def build(today: date | None = None):
    today = today or date.today()
    catalog, ledger = [], []
    for k, (no, tenant, unit, area, price, back, months, status) in enumerate(SPEC):
        start = _first_of_month(today, back)
        end = _add_months(start, months) - timedelta(days=1)
        rent = round(price * area * 365 / 12, 2)
        catalog.append([no, tenant, unit, area, rent, start.isoformat(), end.isoformat(), status,
                        (start - timedelta(days=20)).isoformat(), round(rent * 3, 2), "演示数据（虚构）"])
        # 台账：季度账单，应付日 = 季度首月 5 日；只生成到「下一季度」
        cur, seq = start, 0
        while cur <= end and cur <= today + timedelta(days=100):
            nxt = min(_add_months(cur, 3) - timedelta(days=1), end)
            due = date(cur.year, cur.month, 5)
            amount = round(price * area * ((nxt - cur).days + 1), 2)
            paid_all = due < today - timedelta(days=45)
            received, paid_date, voucher = 0.0, "", ""
            if status in ("已终止", "已到期"):
                received, paid_date, voucher = amount, (due + timedelta(days=1)).isoformat(), f"DM-{no[-3:]}-{seq + 1}"
            elif paid_all and not (k == 1 and seq == 3):       # DEMO-002 有一期整笔逾期未收
                received, paid_date, voucher = amount, (due + timedelta(days=1 + k % 3)).isoformat(), f"DM-{no[-3:]}-{seq + 1}"
            elif due < today and k == 4:                       # DEMO-005 最近一期只收了一半
                received, paid_date, voucher = round(amount / 2, 2), (due + timedelta(days=3)).isoformat(), f"DM-{no[-3:]}-P"
            ledger.append([no, due.isoformat(), amount, received, "房租", cur.isoformat(), nxt.isoformat(), paid_date, voucher])
            cur, seq = nxt + timedelta(days=1), seq + 1
    return catalog, ledger


def write(out: Path, today: date | None = None):
    import openpyxl

    out.mkdir(parents=True, exist_ok=True)
    catalog, ledger = build(today)
    for name, head, rows in (("演示_合同目录.xlsx", CATALOG_HEAD, catalog), ("演示_台账.xlsx", LEDGER_HEAD, ledger)):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(head)
        for r in rows:
            ws.append(r)
        wb.save(out / name)
    return len(catalog), len(ledger)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "out"
    day = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else None
    c, l = write(out, day)
    print(f"已生成 {c} 份合同、{l} 条台账 → {out}")
