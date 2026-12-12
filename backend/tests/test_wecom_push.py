"""企业微信应用消息推送：收件人解析、投递台账、失败重试与扫描挂接。"""
from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts import wecom, wecom_notify
from apps.accounts.models import WecomIdentity, WecomPush
from apps.lcm import views as lcm_views
from apps.lcm.models import Contract, Reminder, ReminderRule, Tenant
from tests.conftest import make_user

TODAY = date(2026, 12, 11)


@pytest.fixture
def push_settings(settings):
    settings.WECOM_CORP_ID = "corp-test"
    settings.WECOM_AGENT_ID = "1000002"
    settings.WECOM_SECRET = "secret-test"
    settings.WECOM_REDIRECT_URI = "https://rental.example.com/api/v1/auth/wecom/callback"
    settings.WECOM_AUTO_BIND = False
    settings.WECOM_PUSH_ENABLED = True
    settings.WECOM_APP_URL = ""


@pytest.fixture
def api_spy(monkeypatch):
    """Mock 企微 GET/POST；返回调用记录供断言。"""
    calls = []

    def fake_get(path, params):
        calls.append((path, params, None))
        if path == "gettoken":
            return {"errcode": 0, "access_token": "at-test", "expires_in": 7200}
        if path == "auth/getuserinfo":
            return {"errcode": 0, "userid": "E1001"}
        raise AssertionError(f"unexpected path: {path}")

    def fake_post(path, params, body):
        calls.append((path, params, body))
        return {"errcode": 0, "msgid": "MSG-1"}

    monkeypatch.setattr(wecom, "_api_get", fake_get)
    monkeypatch.setattr(wecom, "_api_post", fake_post)
    return calls


def bound_user(username, role, userid, status="启用", must_change_password=False):
    u = make_user(username, role)
    u.status = status
    u.must_change_password = must_change_password
    u.save(update_fields=["status", "must_change_password"])
    WecomIdentity.objects.create(corp_id="corp-test", userid=userid, user=u, bound_by="admin")
    return u


def make_rule(code="RENT_DUE", roles=None, channels=None):
    return ReminderRule.objects.create(code=code, name="每期租金应付", lead_days=[10],
                                       roles=roles or ["招商"],
                                       channels=channels if channels is not None else ["站内", "企微"])


def make_reminder(rule_code="RENT_DUE"):
    return Reminder.objects.create(rule_code=rule_code, category="应付", ref_type="bill", ref_id="B-001",
                                   fire_date=TODAY, title="客户A 第1期租金应付 T−10")


def test_push_only_to_bound_active_role_members(push_settings, api_spy):
    bound_user("u_zs", "招商", "E1001")
    bound_user("u_cw", "财务", "E1002")               # 角色不匹配
    make_user("u_unbound", "招商")                    # 未绑定企微
    bound_user("u_stop", "招商", "E1004", status="停用")
    bound_user("u_pwd", "招商", "E1005", must_change_password=True)
    rule = make_rule()
    reminder = make_reminder()

    stats = wecom_notify.push([reminder.id])

    assert stats == {"enabled": True, "sent": 1, "failed": 0, "skipped": 0}
    row = WecomPush.objects.get(reminder=reminder)
    assert row.status == "sent" and row.msgid == "MSG-1" and row.attempts == 1 and row.sent_at
    posts = [c for c in api_spy if c[0] == "message/send"]
    assert len(posts) == 1
    path, params, body = posts[0]
    assert path == "message/send" and params["access_token"] == "at-test"
    assert body["touser"] == "E1001" and body["msgtype"] == "textcard" and body["agentid"] == 1000002
    assert body["textcard"]["title"] == "每期租金应付·应付"
    assert "客户A 第1期租金应付" in body["textcard"]["description"]
    assert body["textcard"]["url"] == (
        "https://rental.example.com/api/v1/auth/wecom/authorize?next=%2Freminders")


def test_push_is_idempotent(push_settings, api_spy):
    bound_user("u_zs", "招商", "E1001")
    make_rule()
    reminder = make_reminder()
    assert wecom_notify.push([reminder.id])["sent"] == 1
    stats = wecom_notify.push([reminder.id])
    assert stats["sent"] == 0 and stats["skipped"] == 1
    assert WecomPush.objects.count() == 1
    assert len([c for c in api_spy if c[0] == "message/send"]) == 1


def test_channel_switch_and_global_switch(push_settings, api_spy, settings):
    bound_user("u_zs", "招商", "E1001")
    rule = make_rule(channels=["站内"])
    reminder = make_reminder()
    assert wecom_notify.push([reminder.id])["sent"] == 0
    assert not WecomPush.objects.exists()

    settings.WECOM_PUSH_ENABLED = False
    rule.channels = ["站内", "企微"]
    rule.save(update_fields=["channels"])
    stats = wecom_notify.push([reminder.id])
    assert stats["enabled"] is False and stats["sent"] == 0
    assert not [c for c in api_spy if c[0] == "message/send"]


def test_failed_delivery_recorded_and_retried(push_settings, monkeypatch):
    bound_user("u_zs", "招商", "E1001")
    make_rule()
    reminder = make_reminder()
    state = {"fail": True}

    def fake_post(path, params, body):
        return {"errcode": 40003, "errmsg": "invalid user"} if state["fail"] else {"errcode": 0, "msgid": "MSG-2"}

    monkeypatch.setattr(wecom, "_api_post", fake_post)
    monkeypatch.setattr(wecom, "_api_get", lambda path, params: {"errcode": 0, "access_token": "at-test", "expires_in": 7200})

    stats = wecom_notify.push([reminder.id])
    row = WecomPush.objects.get()
    assert stats["failed"] == 1 and row.status == "failed" and row.attempts == 1
    assert "40003" in row.error and not row.sent_at

    state["fail"] = False
    assert wecom_notify.retry_failed()["sent"] == 1
    row.refresh_from_db()
    assert row.status == "sent" and row.attempts == 2 and row.msgid == "MSG-2"
    assert wecom_notify.retry_failed()["sent"] == 0  # 已发送不再重投


def test_expired_token_refreshed_once(push_settings, monkeypatch):
    bound_user("u_zs", "招商", "E1001")
    make_rule()
    reminder = make_reminder()
    tokens = iter(["at-1", "at-2"])
    gets, posts = [], []

    def fake_get(path, params):
        gets.append(path)
        return {"errcode": 0, "access_token": next(tokens), "expires_in": 7200}

    def fake_post(path, params, body):
        posts.append(params["access_token"])
        return {"errcode": 42001} if len(posts) == 1 else {"errcode": 0, "msgid": "MSG-3"}

    monkeypatch.setattr(wecom, "_api_get", fake_get)
    monkeypatch.setattr(wecom, "_api_post", fake_post)

    assert wecom_notify.push([reminder.id])["sent"] == 1
    assert gets == ["gettoken", "gettoken"]
    assert posts == ["at-1", "at-2"]
    assert WecomPush.objects.get().status == "sent"


def test_safe_next_and_signed_state(push_settings):
    assert wecom.safe_next("/reminders?tab=1") == "/reminders?tab=1"
    for bad in ("https://evil.com", "//evil.com", "/\\evil.com", "/#/reminders", "/a\nb", "reminders"):
        assert wecom.safe_next(bad) == ""

    state = wecom.make_state("/reminders")
    assert wecom.state_next(state) == "/reminders"
    assert wecom.state_next(state + "x") == ""
    assert wecom.state_next(wecom.make_state("//evil.com")) == ""


def test_callback_passes_signed_next(push_settings, api_spy):
    u = make_user("u_zs", "招商")
    u.emp_no = "E1001"
    u.save(update_fields=["emp_no"])
    state = wecom.make_state("/reminders")
    r = APIClient().get("/api/v1/auth/wecom/callback", {"code": "CODE-1", "state": state},
                        HTTP_COOKIE=f"{wecom.STATE_COOKIE}={state}")
    assert r.status_code == 302
    assert r["Location"] == "/#/wecom/callback?next=%2Freminders"


def test_daily_scan_pushes_new_reminders(push_settings, api_spy, monkeypatch):
    bound_user("u_zs", "招商", "E1001")
    make_rule("CONTRACT_EXPIRY")
    ReminderRule.objects.exclude(code="CONTRACT_EXPIRY").delete()
    tenant = Tenant.objects.create(tenant_id="T-00002", name="客户B", tenant_type="公司")
    Contract.objects.create(
        contract_no="2026-002", tenant=tenant, area=Decimal("100"), sign_date=TODAY,
        rent_start=TODAY, end_date=TODAY, price_day=Decimal("0"), monthly_rent=Decimal("0"),
        deposit_amount=Decimal("0"), lc="leasing")
    monkeypatch.setattr(lcm_views.rem, "due_today", lambda *a, **k: [30])

    created = lcm_views.run_scan(today=TODAY)

    assert created == 1
    reminder = Reminder.objects.get()
    assert reminder.rule_code == "CONTRACT_EXPIRY"
    assert WecomPush.objects.get(reminder=reminder).status == "sent"
    assert len([c for c in api_spy if c[0] == "message/send"]) == 1
