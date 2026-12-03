"""无 Docker 的本机联调 / 验收：SQLite 文件库 + mongomock（文档库仅存内存，重启即清空）。
真实 MySQL / MongoDB 路径请用 docker-compose.dev.yml。"""
from .base import *  # noqa

DEBUG = True
SECRET_KEY = "local-dev-only"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "local.sqlite3",
                         "OPTIONS": {"timeout": 30}}}  # noqa: F405  # SQLite 单写者：并发请求（含审计写入）等锁而不是报 locked
MONGO_URL = "mongomock://localhost"
