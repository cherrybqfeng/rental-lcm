"""角色增删改：仅系统管理员可用，变更全部写审计。"""
import pytest

from apps.accounts.models import Role


@pytest.fixture
def admin(client_for):
    return client_for("系统管理员", "u_role_admin")


def create(admin, name="测试角色", **extra):
    return admin.post("/api/v1/admin/roles", {"name": name, "description": "临时角色",
                                              "max_data_scope": "本部门", "reason": "新增测试角色", **extra}, format="json")


def test_admin_create_update_delete_role(admin):
    r = create(admin)
    assert r.status_code == 201, r.content
    rid = r.data["role_id"]
    assert r.data["member_count"] == 0 and r.data["is_system"] is False
    assert any(x["role_id"] == rid for x in admin.get("/api/v1/admin/roles").data["items"])

    r = admin.put(f"/api/v1/admin/roles/{rid}",
                  {"name": "测试角色改", "description": "已调整", "max_data_scope": "仅本人", "reason": "调整角色"},
                  format="json")
    assert r.status_code == 200, r.content
    row = [x for x in admin.get("/api/v1/admin/roles").data["items"] if x["role_id"] == rid][0]
    assert row["name"] == "测试角色改" and row["max_data_scope"] == "仅本人"

    r = admin.delete(f"/api/v1/admin/roles/{rid}", {"reason": "测试结束"}, format="json")
    assert r.status_code == 204, r.content
    assert not Role.objects.filter(pk=rid).exists()


def test_duplicate_name_rejected(admin):
    assert create(admin).status_code == 201
    r = create(admin)
    assert r.status_code in (409, 422), r.content


def test_missing_reason_and_bad_scope_rejected(admin):
    assert admin.post("/api/v1/admin/roles", {"name": "无原因"}, format="json").status_code in (400, 422)
    assert create(admin, max_data_scope="全宇宙").status_code in (400, 422)


def test_system_role_cannot_rename_or_delete(admin):
    sys_role = next(x for x in admin.get("/api/v1/admin/roles").data["items"] if x["is_system"])
    rid = sys_role["role_id"]
    assert admin.put(f"/api/v1/admin/roles/{rid}", {"name": "改名系统管理员", "reason": "x"}, format="json").status_code in (409, 422)
    assert admin.delete(f"/api/v1/admin/roles/{rid}", {"reason": "x"}, format="json").status_code in (409, 422)


def test_role_with_members_cannot_delete(admin):
    r = create(admin, name="在用角色")
    rid = r.data["role_id"]
    u = admin.post("/api/v1/admin/users", {"username": "role_member", "name": "角色成员", "role": "在用角色"}, format="json")
    assert u.status_code == 201, u.content
    row = [x for x in admin.get("/api/v1/admin/roles").data["items"] if x["role_id"] == rid][0]
    assert row["member_count"] == 1
    assert admin.delete(f"/api/v1/admin/roles/{rid}", {"reason": "x"}, format="json").status_code in (409, 422)


def test_non_admin_cannot_manage_roles(client_for):
    fin = client_for("财务", "u_role_fin")
    assert fin.post("/api/v1/admin/roles", {"name": "越权角色", "reason": "x"}, format="json").status_code == 403
