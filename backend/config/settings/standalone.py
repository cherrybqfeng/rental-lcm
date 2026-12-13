"""Rental-LCM 本地独立运行配置。

使用 SQLite 替代 MySQL，mongomock 替代 MongoDB，whitenoise 托管前端静态文件。
无需 Docker、无需联网、无需安装数据库服务。
"""
from .base import *  # noqa
from pathlib import Path

DEBUG = True
SECRET_KEY = "local-standalone-only"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "*"]

# 独立版不装 bcrypt（避免 Windows 上编译依赖），改用 Django 内置 PBKDF2。
# 与已有数据库里的 pbkdf2_sha256 哈希兼容，登录/改密正常。
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher"]

# ── 数据库：SQLite ──
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "standalone.sqlite3",
        "OPTIONS": {"timeout": 30},
    }
}

# ── 文档存储：mongomock ──
MONGO_URL = "mongomock://localhost"
MONGO_DB = "rental_lcm_docs"
PERSIST_MOCK_DOCS = True  # 附件落到 backend/mongomock-files.json，重启后仍可下载

# ── 静态文件：whitenoise（Django 直接托管前端 dist/）──
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "static"

# whitenoise 配置
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    # 独立版本地运行/内嵌预览用，不设 X-Frame-Options 否则 iframe 白屏。
    # 生产环境 prod.py 仍保留该中间件。
]

# whitenoise 静态文件：独立版直接用构建产物目录，不做 collectstatic / manifest 哈希，
# 否则访问 index.html 引用的 /assets/xxx.js 会因找不到 manifest 而 500。
STATICFILES_STORAGE = "whitenoise.storage.CompressedStaticFilesStorage"
WHITENOISE_AUTOREFRESH = True

# ── 简化日志 ──
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
