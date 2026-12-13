"""中介新增 / 编辑 / 删除 / 合作状态变更，及对应权限项。"""
from apps.accounts.models import Role
from apps.lcm.models import Agent


def contract_payload(t, units):
    return {"tenant_id": t.tenant_id, "units": [{"unit_id": units[0].unit_id, "rent_area": 168}],
            "sign_date": "2025-02-18", "effective_date": "2025-02-25", "delivery_date": "2025-02-26",
            "prop_start_date": "2025-02-25",
            "free_start": "2025-02-26", "free_end": "2025-02-28", "rent_start": "2025-03-01",
            "end_date": "2028-02-28", "price_day": "2.5", "escalation_rate": "0.05",
            "pay_terms": "押三付三", "deposit_months": 3}


def _new(client, name="测试代理"):
    return client.post("/api/v1/agents", {"agent": name, "agent_type": "中介机构"}, format="json")


def test_agent_crud_permissions(client_for):
    admin = client_for("系统管理员", "adm_agm")
    zs = client_for("招商", "zs_agm")
    fin = client_for("财务", "fin_agm")

    # 新增：招商 / 管理员可，财务不可
    assert fin.post("/api/v1/agents", {"agent": "财务无权", "agent_type": "中介机构"}, format="json").status_code == 403
    r = _new(zs)
    assert r.status_code == 201 and r.data["is_active"] is True
    aid = r.data["agent_id"]
    assert _new(zs, "测试代理").status_code == 422  # 同名不可重复

    # 编辑：招商可，财务不可
    payload = {"agent": "测试代理改名", "agent_type": "中介机构", "settle_cycle": "月结",
               "protection_days": 90, "agent_svc_days": {"first": 30, "renew": 15}, "is_exclusive": True}
    assert fin.put(f"/api/v1/agents/{aid}", payload, format="json").status_code == 403
    u = zs.put(f"/api/v1/agents/{aid}", payload, format="json")
    assert u.status_code == 200 and u.data["agent"] == "测试代理改名" and u.data["agent_svc_days"]["first"] == 30
    assert Agent.objects.get(agent_id=aid).settle_cycle == "月结"

    # 删除：财务不可，招商不可；管理员可软删除
    assert fin.delete(f"/api/v1/agents/{aid}").status_code == 403
    assert zs.delete(f"/api/v1/agents/{aid}").status_code == 403
    assert admin.delete(f"/api/v1/agents/{aid}").status_code == 204
    assert Agent.objects.get(agent_id=aid).is_deleted is True
    assert all(x["agent_id"] != aid for x in admin.get("/api/v1/agents").data)
    assert admin.delete(f"/api/v1/agents/{aid}").status_code == 404


def test_agent_status_blocks_new_contract(client_for, seed_units):
    admin = client_for("系统管理员", "adm_ags")
    zs = client_for("招商", "zs_ags")
    units, t = seed_units
    aid = _new(zs, "状态测试代理").data["agent_id"]
    t.source_channel, t.source_agent = "中介", Agent.objects.get(agent_id=aid)
    t.save(update_fields=["source_channel", "source_agent"])

    assert zs.put(f"/api/v1/agents/{aid}/status", {"is_active": False}, format="json").status_code == 200
    p = contract_payload(t, units)
    p["agent_id"] = aid
    assert zs.post("/api/v1/contracts", p, format="json").status_code == 422  # 停用不可用于新合同
    assert zs.put(f"/api/v1/agents/{aid}/status", {"is_active": True}, format="json").status_code == 200
    assert zs.post("/api/v1/contracts", p, format="json").status_code == 201

    # 已有合同的中介只能停用，不能删除
    assert admin.delete(f"/api/v1/agents/{aid}").status_code == 409


def test_rule_edit_includes_service_fee_days(client_for):
    admin = client_for("系统管理员", "adm_agr")
    zs = client_for("招商", "zs_agr")
    fin = client_for("财务", "fin_agr")
    aid = _new(zs, "规则测试代理").data["agent_id"]
    body = {"fee_rule": {"months": 2, "renew_pct": 60, "gap_days": 120},
            "agent_svc_days": {"first": 60, "renew": 25}}

    assert fin.put(f"/api/v1/agents/{aid}/fee-rule", body, format="json").status_code == 403
    r = zs.put(f"/api/v1/agents/{aid}/fee-rule", body, format="json")
    assert r.status_code == 200 and r.data["months"] == 2
    a = Agent.objects.get(agent_id=aid)
    assert (float(a.fee_months), float(a.fee_renew_pct), a.fee_gap_days) == (2, 60, 120)
    assert (a.svc_first, a.svc_renew) == (60, 25)
    assert admin.put(f"/api/v1/agents/{aid}/fee-rule",
                     {"agent_svc_days": {"first": -1}}, format="json").status_code == 422


def test_agent_permission_items_exposed(client_for):
    admin = client_for("系统管理员", "adm_agp")
    role_id = Role.objects.get(name="系统管理员").pk
    codes = {x["code"]: x for x in admin.get(f"/api/v1/admin/roles/{role_id}/permissions").data["items"]}
    for code in ("agent.add", "agent.edit", "agent.delete", "agent.status"):
        assert codes[code]["level"] == "full"
    assert codes["agent.delete"]["sensitive"] is True
