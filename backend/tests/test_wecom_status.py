"""企微登录状态接口：供前端决定是否展示登录入口，不泄露任何凭据。"""
import pytest
from django.test import Client


@pytest.mark.django_db
def test_status_disabled_when_not_configured(settings):
    settings.WECOM_CORP_ID = ""
    settings.WECOM_AGENT_ID = ""
    settings.WECOM_SECRET = ""
    settings.WECOM_REDIRECT_URI = ""

    r = Client().get("/api/v1/auth/wecom/status")

    assert r.status_code == 200
    assert r.json() == {"enabled": False}


@pytest.mark.django_db
def test_status_enabled_when_configured(settings):
    settings.WECOM_CORP_ID = "corp-test"
    settings.WECOM_AGENT_ID = "1000002"
    settings.WECOM_SECRET = "secret-test"
    settings.WECOM_REDIRECT_URI = "https://example.com/api/v1/auth/wecom/callback"

    r = Client().get("/api/v1/auth/wecom/status")

    assert r.status_code == 200
    assert r.json() == {"enabled": True}
