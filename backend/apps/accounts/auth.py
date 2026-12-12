import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import authentication, exceptions

from .models import SessionToken


def _hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def issue_token(user, audience="web", ip=None):
    raw = "sess_" + secrets.token_urlsafe(32)
    exp = timezone.now() + timedelta(hours=settings.SESSION_TTL_HOURS)
    SessionToken.objects.create(token_hash=_hash(raw), user=user, audience=audience, expires_at=exp, ip=ip)
    return raw, exp


class BearerSessionAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        parts = header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            return None
        try:
            st = SessionToken.objects.select_related("user", "user__main_role").get(token_hash=_hash(parts[1]))
        except SessionToken.DoesNotExist:
            raise exceptions.AuthenticationFailed("会话无效或已过期")
        if st.revoked or st.expires_at < timezone.now():
            raise exceptions.AuthenticationFailed("会话无效或已过期")
        u = st.user
        if not u.is_active or u.locked():
            raise exceptions.AuthenticationFailed("账号已停用或被锁定")
        request.audience = st.audience
        request.audit_source = {"mp": "mp", "wecom": "wecom"}.get(st.audience, "web")
        request.session_token = st
        return u, st

    def authenticate_header(self, request):
        return self.keyword
