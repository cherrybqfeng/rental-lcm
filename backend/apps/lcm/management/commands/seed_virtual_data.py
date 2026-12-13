"""生成一套丰富、自洽的虚拟演示数据（仅 DEBUG）。

覆盖：多栋楼 / 房源、客户、中介、合同（在租/到期/退租中/终止）、
收款计划与核销、佣金计提与结算、退租单。
走与真实操作相同的 API 路径造数据，金额由项目 domain 引擎计算。

用法：
  python manage.py seed_virtual_data            # 追加（有数据时跳过）
  python manage.py seed_virtual_data --reset    # 先清空业务数据再生成
"""
from datetime import date, timedelta
from decimal import Decimal as D

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.lcm.models import (
    Agent, Building, Commission, Contract, Exit, Receivable, Receipt, Tenant, Unit,
)


def d(x):
    return x.isoformat() if isinstance(x, date) else x


class Command(BaseCommand):
    help = "生成一套丰富的虚拟演示数据（仅 DEBUG）"

    def add_arguments(self, p):
        p.add_argument("--reset", action="store_true", help="先清空业务数据")

    def handle(self, *a, **o):
        if not settings.DEBUG:
            raise CommandError("seed_virtual_data 仅限 DEBUG 环境")
        admin = User.objects.filter(username="admin").first()
        if not admin:
            raise CommandError("请先运行 seed_rbac --admin")

        if o["reset"]:
            self._reset()
        elif Tenant.objects.exists():
            self.stdout.write("已有数据，跳过（如需重建请加 --reset）")
            return

        # 用临时管理员走 API，且还原其内存态，避免污染 admin 密码/强制改密标记
        orig_must = admin.must_change_password
        admin.must_change_password = False
        c = APIClient(SERVER_NAME="localhost")
        c.force_authenticate(user=admin)

        today = date.today()
        try:
            buildings = self._buildings()
            units = self._units(buildings)
            tenants = self._tenants(c)
            agents = self._agents(c)
            contracts = self._contracts(c, tenants, units, agents, today)
            self._receivables(c, contracts, today)
            self._commissions(c, contracts)
            self._exits(c, contracts, units, today)
        finally:
            admin.must_change_password = orig_must  # 仅内存对象，不落库

        self.stdout.write(self.style.SUCCESS(
            f"虚拟数据完成：楼栋{Building.objects.count()} 房源{Unit.objects.count()} "
            f"客户{Tenant.objects.count()} 中介{Agent.objects.count()} 合同{Contract.objects.count()} "
            f"应收{Receivable.objects.count()} 佣金{Commission.objects.count()} 退租{Exit.objects.count()}"
        ))

    # ------------------------------------------------------------------
    def _reset(self):
        # 按依赖顺序删除业务数据，保留 accounts 角色权限与 admin
        from apps.lcm.models import Change, Document, ImportBatch, Reconciliation, Reminder, ReminderRule
        # 先删直接引用 Contract 的子表
        Document.objects.all().delete()
        Reminder.objects.all().delete()
        Change.objects.all().delete()
        Reconciliation.objects.all().delete()
        ImportBatch.objects.all().delete()
        Receipt.objects.all().delete()
        Receivable.objects.all().delete()
        Commission.objects.all().delete()
        Exit.objects.all().delete()
        Contract.objects.all().delete()
        Unit.objects.all().delete()
        Building.objects.all().delete()
        Tenant.objects.all().delete()
        Agent.objects.all().delete()
        ReminderRule.objects.all().delete()
        self.stdout.write("已清空旧业务数据")

    def _buildings(self):
        specs = [
            ("B-01", "1 号楼", "精装交付，含中央空调"),
            ("B-02", "2 号楼", "标准交付"),
            ("B-03", "3 号楼", "精装交付，含新风系统"),
        ]
        return [Building.objects.create(building_id=i, building_name=n, handover_standard=s)
                for i, n, s in specs]

    def _units(self, buildings):
        # 每栋楼若干房源，覆盖空置/在租/锁定
        specs = {
            # 用于新建合同的房源必须初始为「空置」；合同签约后 API 会自动置为「在租」
            "B-01": [("A", "801", 8, 168, "空置"), ("A", "802", 8, 96, "空置"),
                     ("A", "803", 8, 120, "空置"), ("B", "805", 8, 200, "空置"),
                     ("A", "901", 9, 168, "锁定"), ("A", "902", 9, 88, "空置")],
            "B-02": [("A", "1201", 12, 240, "空置"), ("A", "1202", 12, 160, "空置"),
                     ("B", "1203", 12, 320, "空置"), ("B", "1205", 12, 120, "空置"),
                     ("A", "1301", 13, 200, "在租")],
            "B-03": [("A", "1203", 12, 168, "空置"), ("A", "1204", 12, 80, "空置"),
                     ("A", "1205", 12, 200, "空置"), ("A", "1206", 12, 120, "锁定"),
                     ("B", "0910", 9, 120, "空置"), ("B", "0912", 9, 150, "空置")],
        }
        out = []
        for b in buildings:
            for block, room, fl, area, status in specs[b.building_id]:
                out.append(Unit.objects.create(
                    unit_id=f"{b.building_id[-1]}|{block}|{room}", building=b, block=block,
                    room=room, floor_num=fl, actual_area=D(area), rent_area=D(area),
                    list_price=D("3.2"), unit_status=status,
                ))
        return out

    def _tenants(self, c):
        specs = [
            ("上海云启科技有限公司", "公司", "91310000MA1K00011A", "A", "通过", "软件和信息技术服务业", "陈总", "13800000001"),
            ("悦见传媒（上海）有限公司", "公司", "91310000MA1K00022B", "B", "通过", "文化传媒", "李经理", "13800000002"),
            ("恒瑞咨询服务有限公司", "公司", "91310000MA1K00033C", "A", "通过", "商务服务", "王总", "13800000003"),
            ("锦程物流有限公司", "公司", "91310000MA1K00044D", "B", "有条件通过", "交通运输仓储", "赵经理", "13800000004"),
            ("星野设计工作室", "个人", "", "C", "通过", "设计服务", "周先生", "13800000005"),
            ("远望贸易有限公司", "公司", "91310000MA1K00066F", "B", "通过", "批发零售", "吴总", "13800000006"),
            ("中禾生物医药有限公司", "公司", "91310000MA1K00077G", "A", "通过", "医药制造", "郑经理", "13800000007"),
            ("启明教育培训有限公司", "公司", "91310000MA1K00088H", "C", "拒绝", "教育培训", "孙老师", "13800000008"),
        ]
        out = []
        for name, typ, code, level, kyc, industry, contact, phone in specs:
            body = {"name": name, "tenant_type": typ, "credit_level": level, "kyc_status": kyc,
                    "industry": industry, "contact": contact, "phone": phone,
                    "source_channel": "招商拓展", "first_sign_date": d(date(2024, 1, 1))}
            if typ == "公司":
                body["credit_code"] = code
            else:
                body["id_no"] = "310101199001011234"
            r = c.post("/api/v1/tenants", body, format="json")
            assert r.status_code == 201, (r.status_code, r.content[:300])
            out.append(Tenant.objects.get(tenant_id=r.data["tenant_id"]))
        return out

    def _agents(self, c):
        specs = [
            ("德诚房地产代理", "中介机构", "季结", 180, "1.5", 50, 90),
            ("优铺商业地产", "中介机构", "月结", 120, "1.2", 40, 60),
            ("联行顾问有限公司", "个人代理", "季结", 90, "1.0", 30, 120),
        ]
        out = []
        for name, typ, cycle, protect, months, renew_pct, gap_days in specs:
            r = c.post("/api/v1/agents", {"agent": name, "agent_type": typ,
                                          "settle_cycle": cycle, "protection_days": protect,
                                          "fee_rule": {"months": months, "renew_pct": renew_pct, "gap_days": gap_days}}, format="json")
            assert r.status_code == 201, (r.status_code, r.content[:300])
            out.append(Agent.objects.get(agent_id=r.data["agent_id"]))
        return out

    def _contracts(self, c, tenants, units, agents, today):
        """造 6 份合同，日期错位形成不同生命周期状态。"""
        by_unit = {u.unit_id: u for u in units}
        # (tenant_idx, unit_id, 起租偏移天, 租期年, 日单价, agent_idx 或 None, 目标状态)
        specs = [
            (0, "1|A|802", -420, 3, "3.6", 0, "leasing"),
            (1, "2|A|1201", -300, 2, "3.8", 1, "leasing"),
            (2, "2|B|1203", -200, 3, "3.5", None, "leasing"),
            (3, "3|A|1203", -150, 2, "3.2", 0, "leasing"),
            (5, "1|A|803", -900, 2, "3.0", 2, "expired"),
            (6, "3|B|0912", -1000, 2, "4.0", 1, "terminated"),  # 2 年期、起租 -1000 天 → 已到期，可走完退租
        ]
        out = []
        for ti, uid, start_off, years, price, ai, target in specs:
            t, u = tenants[ti], by_unit[uid]
            # 获客渠道与成交渠道绑定：有中介的合同先把客户绑定到该中介
            if ai is not None:
                t.source_channel = "中介"
                t.source_agent = agents[ai]
                t.save(update_fields=["source_channel", "source_agent"])
            rent_start = today + timedelta(days=start_off)
            end = rent_start.replace(year=rent_start.year + years) - timedelta(days=1)
            sign = rent_start - timedelta(days=45)
            free_end = rent_start - timedelta(days=1)
            free_start = free_end - timedelta(days=29)
            body = {
                "tenant_id": t.tenant_id, "units": [{"unit_id": uid, "rent_area": float(u.rent_area)}],
                "sign_date": d(sign), "effective_date": d(sign), "delivery_date": d(sign),
                "free_start": d(free_start), "free_end": d(free_end),
                "rent_start": d(rent_start), "end_date": d(end),
                "price_day": price, "escalation_rate": "0.05", "pay_terms": "押三付三",
                "deposit_months": 3, "rent_concessions": [{"kind": "免租", "months": 1}],
            }
            if ai is not None:
                body["agent_id"] = agents[ai].agent_id
            r = c.post("/api/v1/contracts", body, format="json")
            assert r.status_code == 201, (uid, r.status_code, r.content[:400])
            no = r.data["contract_no"]
            contract = Contract.objects.get(contract_no=no)
            # 状态机推进：draft -> pending_sign -> signed -> leasing
            c.post(f"/api/v1/contracts/{no}/transitions", {"to": "pending_sign"}, format="json")
            from io import BytesIO
            from django.core.files.uploadedfile import SimpleUploadedFile
            f = SimpleUploadedFile("main.pdf", b"%PDF-1.4 virtual demo", content_type="application/pdf")
            dr = c.post(f"/api/v1/contracts/{no}/documents",
                        {"file": f, "signed_flag": "true", "doc_type": "主合同"}, format="multipart")
            assert dr.status_code in (200, 201), (dr.status_code, dr.content[:300])
            for to in ("signed", "leasing"):
                c.post(f"/api/v1/contracts/{no}/transitions", {"to": to}, format="json")
            c.post(f"/api/v1/contracts/{no}/payment-plan")
            # 目标状态调整：到期与终止都需先推进到「已到期」
            if target in ("expired", "terminated"):
                c.post(f"/api/v1/contracts/{no}/transitions", {"to": "expired"}, format="json")
            contract.refresh_from_db()
            out.append(contract)
            self.stdout.write(f"  合同 {no}: {t.name} / {uid} / {contract.lc}")
        return out

    def _receivables(self, c, contracts, today):
        """对每份合同的部分账单核销，制造已收/未收/逾期分布。"""
        for i, contract in enumerate(contracts):
            rows = list(contract.receivables.filter(void=False).order_by("seq"))
            # 在租合同：前面若干期已核销；到期合同：全收；终止合同：部分收
            if contract.lc == "expired":
                paid_n = len(rows)
            elif contract.lc == "terminated":
                paid_n = len(rows) // 2
            else:
                paid_n = max(1, len(rows) - 2) if i < 2 else (len(rows) // 2)
            for j, r in enumerate(rows):
                if j < paid_n:
                    amt = r.amount if r.received == 0 else r.amount - r.received
                    if amt > 0:
                        paid = min(r.due_date, today - timedelta(days=30 * (paid_n - j)))
                        c.post(f"/api/v1/receivables/{r.bill_no}/write-off",
                               {"amount": float(amt), "paid_date": d(paid), "remark": "虚拟演示收款"}, format="json")

    def _commissions(self, c, contracts):
        for contract in contracts:
            if not contract.agent:
                continue
            for fee in ("中介费", "招商服务费"):
                r = c.post("/api/v1/commissions",
                           {"contract_id": contract.contract_no, "fee_type": fee}, format="json")
                if r.status_code != 201:
                    continue
                settle_no = r.data["settle_no"]
                cm = Commission.objects.get(settle_no=settle_no)
                c.post(f"/api/v1/commissions/{settle_no}/confirm", {}, format="json")
                cm.refresh_from_db()
                # 约一半结算，制造待结算/已结算分布
                if cm.id % 2 == 0:
                    c.post(f"/api/v1/commissions/{settle_no}/settle",
                           {"amount": float(cm.amount)}, format="json")

    def _exits(self, c, contracts, units, today):
        expired = [x for x in contracts if x.lc == "expired"]
        # 第一个到期合同：走完八步 + 押金结算 + 关单，形成「已终止」
        if expired:
            contract = expired[0]
            r = c.post("/api/v1/exits", {"contract_id": contract.contract_no, "reason": "expiry",
                                          "planned_exit_date": d(today - timedelta(days=5))}, format="json")
            if r.status_code == 201:
                no = r.data["no"]
                for step in range(1, 9):
                    if step == 6:
                        c.post(f"/api/v1/exits/{no}/deposit-settlement",
                               {"acceptance_date": d(today - timedelta(days=6)), "deduct_items": []}, format="json")
                    c.post(f"/api/v1/exits/{no}/steps/{step}/complete", {}, format="json")
                c.post(f"/api/v1/exits/{no}/close", {}, format="json")
        # 第二个到期合同：发起退租但只办前 3 步，形成「退租中」
        if len(expired) > 1:
            contract = expired[1]
            r = c.post("/api/v1/exits", {"contract_id": contract.contract_no, "reason": "expiry",
                                          "planned_exit_date": d(today + timedelta(days=10))}, format="json")
            if r.status_code == 201:
                no = r.data["no"]
                for step in range(1, 4):
                    c.post(f"/api/v1/exits/{no}/steps/{step}/complete", {}, format="json")
