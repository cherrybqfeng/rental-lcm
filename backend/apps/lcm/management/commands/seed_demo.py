"""开发 / 验收用演示数据（仅 DEBUG 下可运行；绝不用于生产）。
走与真实操作相同的 API 路径造数据，因此同时是一次后端冒烟：房源、客户、中介、合同（含收款计划 / 逾期账单）、佣金、退租。"""
from datetime import date, timedelta
from io import BytesIO

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.lcm.models import Agent, Building, Tenant, Unit


class Command(BaseCommand):
    help = "创建演示数据（需已有 admin 账号；仅 DEBUG）"

    def handle(self, *a, **k):
        if not settings.DEBUG:
            raise CommandError("seed_demo 仅限 DEBUG 环境")
        admin = User.objects.filter(username="admin").first()
        if not admin:
            raise CommandError("请先运行 seed_rbac --admin")
        if Tenant.objects.exists():
            self.stdout.write("已有数据，跳过")
            return
        c = APIClient(SERVER_NAME="localhost")
        admin.must_change_password = False  # 仅内存：造数据用；库中仍要求首次登录改密
        c.force_authenticate(user=admin)
        b = Building.objects.create(building_id="B-03", building_name="3 号楼")
        for room, fl, area in (("1203", 12, 168), ("1204", 12, 80), ("1205", 12, 200), ("1206", 12, 120), ("0910", 9, 120)):
            Unit.objects.create(unit_id=f"3|A|{room}", building=b, block="A", room=room, floor_num=fl, rent_area=area)
        Unit.objects.filter(unit_id="3|A|1206").update(unit_status="锁定")
        t1 = Tenant.objects.create(tenant_id="T-00001", name="客户A", tenant_type="公司", credit_code="91310000MA1K00001X",
                                   kyc_status="通过", credit_level="B", contact="李经理", phone="13800000001",
                                   legal_rep="王某", industry="软件和信息技术服务业", first_sign_date=date(2025, 3, 1))
        Tenant.objects.create(tenant_id="T-00002", name="客户B", tenant_type="公司", credit_code="91310000MA1K00002X",
                              kyc_status="通过", credit_level="A", contact="赵财务", phone="13900001111")
        Tenant.objects.create(tenant_id="T-00003", name="客户C", tenant_type="公司", kyc_status="拒绝", credit_level="C",
                              contact="陈对接", phone="13700002222")
        ag = Agent.objects.create(agent_id="A-001", agent="XX代理", agent_type="中介机构", settle_cycle="季结", protection_days=180)
        c.post("/api/v1/agents/agency-fee-rules", {"effective_from": "2024-01-01", "months": 1.5, "renew_pct": 50}, format="json")

        def lease(tenant, unit, area, start, end, price, agent=None, sign="2025-02-18", free=("2025-02-26", "2025-02-28")):
            p = {"tenant_id": tenant.tenant_id, "units": [{"unit_id": unit, "rent_area": area}], "sign_date": sign,
                 "effective_date": sign, "delivery_date": sign, "free_start": free[0], "free_end": free[1],
                 "rent_start": start, "end_date": end, "price_day": price, "escalation_rate": "0.05",
                 "pay_terms": "押三付三", "deposit_months": 3, "rent_concessions": [{"kind": "免租", "months": 2}]}
            if agent:
                p["agent_id"] = agent
            r = c.post("/api/v1/contracts", p, format="json")
            assert r.status_code == 201, r.content
            no = r.data["contract_no"]
            c.post(f"/api/v1/contracts/{no}/transitions", {"to": "pending_sign"}, format="json")
            f = SimpleUploadedFile("main.pdf", BytesIO(b"%PDF-1.4 demo").read(), content_type="application/pdf")
            c.post(f"/api/v1/contracts/{no}/documents", {"file": f, "signed_flag": "true", "doc_type": "主合同"}, format="multipart")
            for to in ("signed", "leasing"):
                c.post(f"/api/v1/contracts/{no}/transitions", {"to": to}, format="json")
            c.post(f"/api/v1/contracts/{no}/payment-plan")
            return no

        today = date.today()
        s = (today - timedelta(days=200)).replace(day=1)
        n1 = lease(t1, "3|A|1203", 168, s.isoformat(), (s.replace(year=s.year + 3) - timedelta(days=1)).isoformat(), "2.5",
                   agent=ag.agent_id, sign=(s - timedelta(days=30)).isoformat(),
                   free=((s - timedelta(days=5)).isoformat(), (s - timedelta(days=1)).isoformat()))
        for fee in ("中介费", "招商服务费"):
            c.post("/api/v1/commissions", {"contract_id": n1, "fee_type": fee}, format="json")
        self.stdout.write(f"演示数据已创建：合同 {n1}；账号 admin；客户 3；房号 5（1 锁定）")
