"""生产：数据不出 NAS。应用仅监听内网，经 Cloudflare Tunnel 对外，TLS 在 Cloudflare 边缘终止。"""
from .base import *  # noqa

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")  # noqa: F405  必填，不给默认值
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # noqa: F405

# 隧道在 cloudflared 与源站之间为内部 HTTP，由隧道代理设置 X-Forwarded-Proto
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = False  # 由 Cloudflare 强制 HTTPS；源站只对隧道可达
SECURE_HSTS_SECONDS = 31536000
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_COOKIE_SECURE = True
