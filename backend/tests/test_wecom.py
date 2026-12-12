"""企业微信单点登录：授权入口、绑定、回调换票与一次性会话交换。"""
import pytest
from rest_framework.test import APIClient

from apps.accounts import wecom
from apps.accounts.models import Role, SessionToken, User, WecomIdentity
from apps.core.models import AuditLog


def make_user(username, role):
    r = Role.objects.get(name=role)
    u = User.objects.create_user(username, password="Passw0rd1", name=username, main_role=r,
                                 status="启用", must_change_password=False)
    u.roles.add(r)
    return u


@pytest.fixture
def wecom_settings(settings):
    settings.WECOM_CORP_ID = "corp-test"
    settings.WECOM_AGENT_ID = "1000002"
    settings.WECOM_SECRET = "secret-test"
    settings.WECOM_REDIRECT_URI = "https://rental.example.com/api/v1/auth/wecom/callback"
    settings.WECOM_AUTO_BIND = False
    settings.WECOM_DEFAULT_ROLE = "招商"


@pytest.fixture
def fake_api(monkeypatch):
    def _fake(path, params):
        if path == "gettoken":
            return {"errcode": 0, "access_token": "at-test", "expires_in": 7200}
        if path == "auth/getuserinfo":
            return {"errcode": 0, "userid": "E1001"}
        raise AssertionError(f"unexpected path: {path}")
    monkeypatch.setattr(wecom, "_api_get", _fake)


def _authorize(client):
    r = client.get("/api/v1/auth/wecom/authorize")
    assert r.status_code == 302
    assert r["Location"].startswith("https://open.weixin.qq.com/connect/oauth2/authorize?")
    assert "#wechat_redirect" in r["Location"]
    return r.cookies[wecom.STATE_COOKIE].value


def test_authorize_disabled_without_config(settings):
    settings.WECOM_CORP_ID = ""
    r = APIClient().get("/api/v1/auth/wecom/authorize")
    assert r.status_code == 400
    assert "未配置完整" in r.content.decode()


def test_bind_callback_and_one_time_session(wecom_settings, fake_api):
    user = make_user("u_bind", "招商")
    user.emp_no = "E1001"
    user.save(update_fields=["emp_no"])
    client = APIClient()

    state = _authorize(client)
    r = client.get("/api/v1/auth/wecom/callback",
                   {"code": "CODE-1", "state": state},
                   HTTP_COOKIE=f"{wecom.STATE_COOKIE}={state}")
    assert r.status_code == 302
    assert r["Location"] == "/#/wecom/callback"
    bridge = r.cookies[wecom.BRIDGE_COOKIE].value
    assert bridge

    ident = WecomIdentity.objects.get(corp_id="corp-test", userid="E1001")
    assert ident.user_id == user.id and ident.bound_by == "match"
    assert SessionToken.objects.filter(user=user, audience="wecom").count() == 1
    assert AuditLog.objects.filter(source="wecom", action="登录", ref_id=str(user.id)).exists()

    r = client.post("/api/v1/auth/wecom/session", {},
                    HTTP_COOKIE=f"{wecom.BRIDGE_COOKIE}={bridge}", format="json")
    assert r.status_code == 200, r.content
    assert r.data["token"].startswith("sess_")
    assert r.data["user"]["user_id"] == user.id
    tokens = list(SessionToken.objects.filter(user=user, audience="wecom"))
    assert len(tokens) == 2 and sum(1 for t in tokens if t.revoked) == 1


def test_callback_rejects_state_mismatch(wecom_settings, fake_api):
    client = APIClient()
    state = _authorize(client)
    r = client.get("/api/v1/auth/wecom/callback",
                   {"code": "CODE-1", "state": state + "x"},
                   HTTP_COOKIE=f"{wecom.STATE_COOKIE}={state}")
    assert r.status_code == 400
    assert "状态校验失败" in r.content.decode()
    assert not SessionToken.objects.filter(audience="wecom").exists()


def test_callback_rejects_unbound_userid(wecom_settings, fake_api):
    client = APIClient()
    state = _authorize(client)
    r = client.get("/api/v1/auth/wecom/callback",
                   {"code": "CODE-1", "state": state},
                   HTTP_COOKIE=f"{wecom.STATE_COOKIE}={state}")
    assert r.status_code == 400
    assert "未绑定" in r.content.decode()
