"""局域网部署（NAS + 局域网直连，不用 Cloudflare Tunnel）。"""
from .base import *  # noqa

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")  # noqa: F405  必填
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # noqa: F405

# 去掉 Cloudflare 相关安全头，局域网内网直接访问
SECURE_PROXY_SSL_HEADER = None
SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
SECURE_CONTENT_TYPE_NOSNIFF = False
CSRF_COOKIE_SECURE = False
