"""企业微信通讯录同步：绑定、调岗、离职停用与误停保护。"""
import pytest

from apps.accounts import wecom, wecom_directory
from apps.accounts.auth import issue_token
from apps.accounts.models import (User, WecomDirectoryMember, WecomDirectorySync,
                                  WecomIdentity, WecomPush)
from apps.core.models import AuditLog
from tests.conftest import make_user

DEPTS = [{"id": 1, "name": "总部"}, {"id": 2, "name": "招商部"}]


@pytest.fixture
def directory_settings(settings):
    settings.WECOM_CORP_ID = "corp-test"
    settings.WECOM_AGENT_ID = "1000002"
    settings.WECOM_SECRET = "secret-test"
    settings.WECOM_REDIRECT_URI = "https://rental.example.com/api/v1/auth/wecom/callback"
    settings.WECOM_DIRECTORY_SYNC = True
    settings.WECOM_DIRECTORY_DISABLE_DEPARTED = True
    settings.WECOM_DIRECTORY_MAX_DEPART_RATIO = 0.5


@pytest.fixture
def directory_api(monkeypatch):
    """可控的企微通讯录响应：state['members'] 按部门 ID 索引。"""
    state = {"departments": DEPTS, "members": {2: []}}
    calls = []

    def fake_get(path, params):
        calls.append(path)
        if path == "gettoken":
            return {"errcode": 0, "access_token": "at-test", "expires_in": 7200}
        if path == "department/list":
            return {"errcode": 0, "department": state["departments"]}
        if path == "user/simplelist":
            assert params["department_id"] in (1, 2)
            return {"errcode": 0, "userlist": state["members"].get(params["department_id"], [])}
        raise AssertionError(f"unexpected path: {path}")

    monkeypatch.setattr(wecom, "_api_get", fake_get)
    return state, calls


def member(userid, dept=(1, 2)):
    return {"userid": userid, "name": "成员" + userid, "department": list(dept)}


def test_first_sync_binds_by_emp_no_and_is_idempotent(directory_settings, directory_api):
    state, _calls = directory_api
    u = make_user("zhangsan", "招商")
    u.emp_no = "E1001"
    u.save(update_fields=["emp_no"])
    state["members"][2] = [member("E1001")]

    stats = wecom_directory.sync_directory()
    assert stats["status"] == "success" and stats["linked"] == 1 and stats["members"] == 1
    ident = WecomIdentity.objects.get(corp_id="corp-test", userid="E1001")
    assert ident.user_id == u.id and ident.bound_by == "directory"
    u.refresh_from_db()
    assert u.dept == "总部/招商部"
    snap = WecomDirectoryMember.objects.get(userid="E1001")
    assert snap.active and snap.name == "成员E1001" and snap.departments == [1, 2]
    assert WecomDirectorySync.objects.get().status == "success"

    again = wecom_directory.sync_directory()
    assert again["linked"] == 0 and again["departed"] == 0
    assert WecomDirectoryMember.objects.count() == 1


def test_transfer_updates_dept_with_audit(directory_settings, directory_api):
    state, _calls = directory_api
    u = make_user("zhangsan", "招商")
    u.dept = "旧部门"
    u.save(update_fields=["dept"])
    WecomIdentity.objects.create(corp_id="corp-test", userid="E1001", user=u, bound_by="admin")
    state["members"][2] = [member("E1001")]

    stats = wecom_directory.sync_directory()

    assert stats["updated"] == 1
    u.refresh_from_db()
    assert u.dept == "总部/招商部"
    assert AuditLog.objects.filter(source="wecom", ref_id=str(u.id), note="企微通讯录调岗").exists()


def test_departure_disables_user_and_revokes_tokens(directory_settings, directory_api):
    state, _calls = directory_api
    u1 = make_user("u1", "招商")
    u2 = make_user("u2", "招商")
    u1.emp_no, u2.emp_no = "E1001", "E1002"
    u1.save(update_fields=["emp_no"])
    u2.save(update_fields=["emp_no"])
    state["members"][2] = [member("E1001"), member("E1002")]
    assert wecom_directory.sync_directory()["linked"] == 2
    issue_token(u2, "wecom")
    assert u2.tokens.filter(revoked=False).exists()

    state["members"][2] = [member("E1001")]
    stats = wecom_directory.sync_directory()

    assert stats["departed"] == 1
    u2.refresh_from_db()
    assert u2.status == "停用"
    assert not u2.tokens.filter(revoked=False).exists()
    assert WecomDirectoryMember.objects.get(userid="E1002").active is False
    assert AuditLog.objects.filter(source="wecom", ref_id=str(u2.id), note__contains="离职").exists()
    u1.refresh_from_db()
    assert u1.status == "启用"


def test_empty_member_list_blocks_departure(directory_settings, directory_api):
    state, _calls = directory_api
    u = make_user("u1", "招商")
    u.emp_no = "E1001"
    u.save(update_fields=["emp_no"])
    state["members"][2] = [member("E1001")]
    wecom_directory.sync_directory()

    state["members"] = {}
    stats = wecom_directory.sync_directory()

    assert stats["status"] == "failed" and "空" in stats["detail"]["error"]
    u.refresh_from_db()
    assert u.status == "启用"
    assert WecomDirectoryMember.objects.get(userid="E1001").active is True


def test_high_departure_ratio_blocks_disable(directory_settings, directory_api):
    state, _calls = directory_api
    users = []
    for i in range(1, 4):
        u = make_user(f"u{i}", "招商")
        u.emp_no = f"E100{i}"
        u.save(update_fields=["emp_no"])
        users.append(u)
    state["members"][2] = [member(f"E100{i}") for i in range(1, 4)]
    wecom_directory.sync_directory()

    state["members"][2] = [member("E1001")]
    stats = wecom_directory.sync_directory()

    assert stats["status"] == "success" and stats["departed"] == 0
    assert "阈值" in stats["detail"]["depart_skipped_reason"]
    for u in users:
        u.refresh_from_db()
        assert u.status == "启用"
    # 阈值拒绝时不把快照标 inactive，下次仍会重试停用
    assert WecomDirectoryMember.objects.filter(active=True).count() == 3


def test_dry_run_previews_without_writing(directory_settings, directory_api):
    state, _calls = directory_api
    u = make_user("u1", "招商")
    u.emp_no = "E1001"
    u.save(update_fields=["emp_no"])
    state["members"][2] = [member("E1001")]

    stats = wecom_directory.sync_directory(dry_run=True)

    assert stats["linked"] == 1 and stats["status"] == "success"
    assert not WecomIdentity.objects.exists()
    assert not WecomDirectoryMember.objects.exists()
    assert not WecomDirectorySync.objects.exists()
    assert not WecomPush.objects.exists()
    u.refresh_from_db()
    assert u.dept == ""


def test_unmatched_members_are_recorded_not_created(directory_settings, directory_api):
    state, _calls = directory_api
    state["members"][2] = [member("E9999")]
    before = User.objects.count()

    stats = wecom_directory.sync_directory()

    assert stats["unmatched"] == 1 and stats["status"] == "success"
    assert "E9999" in stats["detail"]["unmatched"]
    assert User.objects.count() == before  # 未匹配成员不自动建号


def test_sync_disabled_skips_api(directory_settings, directory_api, settings):
    settings.WECOM_DIRECTORY_SYNC = False
    _state, calls = directory_api
    stats = wecom_directory.sync_directory()
    assert stats["enabled"] is False and stats["status"] == "skipped"
    assert calls == []
