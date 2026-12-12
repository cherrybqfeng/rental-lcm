"""企业微信自建应用：网页授权、身份绑定与 access_token 缓存。

仅使用标准库发 HTTP 请求；密钥只从环境变量读取，不入库、不写日志。
"""
import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import timedelta
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.errors import ApiError

from .models import Role, User, WecomIdentity, WecomToken

log = logging.getLogger(__name__)

AUTH_URL = "https://open.weixin.qq.com/connect/oauth2/authorize"
API_BASE = "https://qyapi.weixin.qq.com/cgi-bin"
STATE_TTL = 300
STATE_COOKIE = "lcm_wecom_state"
BRIDGE_COOKIE = "lcm_wecom_bridge"
BRIDGE_SALT = "lcm-wecom-bridge"


def enabled():
    return bool(settings.WECOM_CORP_ID and settings.WECOM_AGENT_ID
                and settings.WECOM_SECRET and settings.WECOM_REDIRECT_URI)


def require_enabled():
    if not enabled():
        raise ApiError("WECOM_DISABLED", "企业微信登录未配置完整", 503)


def _state_key():
    return (settings.SECRET_KEY + "|wecom-state").encode()


def safe_next(value):
    """仅允许本站前端路由路径（如 /reminders），拒绝绝对 URL / 协议相对 / 哈希注入。"""
    if not value or not isinstance(value, str) or len(value) > 200:
        return ""
    if not value.startswith("/") or value.startswith("//") or "#" in value or "\\" in value:
        return ""
    if any(ord(c) < 32 for c in value):
        return ""
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return ""
    return value


def make_state(next_url=""):
    """一次性 CSRF state：签名 + 5 分钟有效期，站内跳转目标随 state 一起签名。"""
    payload = {"ts": int(time.time()), "n": secrets.token_hex(8)}
    if next_url:
        payload["nxt"] = next_url
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(_state_key(), raw.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{raw}.{sig}"


def _state_data(state):
    if not state or "." not in state:
        return None
    raw, sig = state.rsplit(".", 1)
    expected = hmac.new(_state_key(), raw.encode(), hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        return data
    except Exception:
        return None


def verify_state(state):
    data = _state_data(state)
    if not data:
        return False
    try:
        age = int(time.time()) - int(data["ts"])
    except Exception:
        return False
    return 0 <= age <= STATE_TTL


def state_next(state):
    """从已验签的 state 中取回站内跳转目标（未验签或非法一律返回空）。"""
    if not verify_state(state):
        return ""
    return safe_next((_state_data(state) or {}).get("nxt", ""))


def authorize_url(state):
    params = {
        "appid": settings.WECOM_CORP_ID,
        "redirect_uri": settings.WECOM_REDIRECT_URI,
        "response_type": "code",
        "scope": "snsapi_base",
        "state": state,
        "agentid": settings.WECOM_AGENT_ID,
    }
    return AUTH_URL + "?" + urlencode(params) + "#wechat_redirect"


def _api_get(path, params):
    url = f"{API_BASE}/{path}?" + urlencode(params)
    try:
        with urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        log.warning("企微接口请求失败: %s", path, exc_info=True)
        raise ApiError("WECOM_UPSTREAM", "企业微信接口暂不可用", 502)
    if data.get("errcode") not in (0, None):
        raise ApiError("WECOM_UPSTREAM", f"企业微信接口返回错误（{data.get('errcode')}）", 502)
    return data


def _api_post(path, params, body):
    """POST 企微接口；返回原始响应，由调用方判断 errcode（token 失效需特殊处理）。"""
    url = f"{API_BASE}/{path}?" + urlencode(params)
    req = Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                  headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        log.warning("企微接口请求失败: %s", path, exc_info=True)
        raise ApiError("WECOM_UPSTREAM", "企业微信接口暂不可用", 502)


def _secret_fp():
    return hashlib.sha256(settings.WECOM_SECRET.encode()).hexdigest()[:16]


def access_token():
    """缓存 access_token；密钥变更或剩余不足 2 分钟时重新获取。"""
    corp, fp = settings.WECOM_CORP_ID, _secret_fp()
    now = timezone.now()
    with transaction.atomic():
        row = WecomToken.objects.select_for_update().filter(corp_id=corp).first()
        if row and row.secret_fp == fp and row.expires_at > now + timedelta(minutes=2):
            return row.token
        data = _api_get("gettoken", {"corpid": corp, "corpsecret": settings.WECOM_SECRET})
        WecomToken.objects.update_or_create(corp_id=corp, defaults={
            "secret_fp": fp,
            "token": data["access_token"],
            "expires_at": now + timedelta(seconds=int(data.get("expires_in", 7200))),
        })
        return data["access_token"]


def invalidate_token():
    """企微报告 token 失效时清缓存，下次调用强制重新获取。"""
    WecomToken.objects.filter(corp_id=settings.WECOM_CORP_ID).delete()


def userid_from_code(code):
    data = _api_get("auth/getuserinfo", {"access_token": access_token(), "code": code})
    userid = data.get("userid")
    if not userid:
        raise ApiError("WECOM_USERID_MISSING", "无法获取企微成员身份", 401)
    return userid


def resolve_user(userid):
    """按绑定关系 → 工号/账号匹配 → 可选自动建号的顺序解析本地账号。"""
    corp = settings.WECOM_CORP_ID
    ident = WecomIdentity.objects.select_related("user").filter(corp_id=corp, userid=userid).first()
    if ident:
        return ident.user

    matches = list(User.objects.filter(emp_no=userid)[:2]) or list(User.objects.filter(username=userid)[:2])
    if len(matches) == 1:
        user, source = matches[0], "match"
    elif settings.WECOM_AUTO_BIND:
        role = Role.objects.filter(name=settings.WECOM_DEFAULT_ROLE).first()
        if not role:
            raise ApiError("WECOM_ROLE_MISSING", f"默认角色「{settings.WECOM_DEFAULT_ROLE}」不存在", 500)
        username = f"wecom:{userid}"[:64]
        user = User.objects.filter(username=username).first()
        if not user:
            user = User.objects.create_user(username, password=None, name=userid, main_role=role,
                                            status="启用", must_change_password=False)
            user.roles.add(role)
        source = "auto"
    else:
        raise ApiError("WECOM_NOT_BOUND", "企微账号未绑定系统账号，请联系管理员", 403)

    WecomIdentity.objects.get_or_create(
        corp_id=corp, userid=userid, defaults={"user": user, "bound_by": source})
    return user
