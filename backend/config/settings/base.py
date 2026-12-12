"""基础配置。三套环境（dev / test / prod）仅通过环境变量与 settings 子模块区分。"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "apps.core",
    "apps.accounts",
    "apps.lcm",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 不启用 CSRF 中间件：API 仅用 Authorization: Bearer（不依赖 Cookie），无 CSRF 面
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 关系数据：MySQL 8（utf8mb4，InnoDB）。账号来自环境变量，不入库。
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env("MYSQL_DB", default="rental_lcm"),
        "USER": env("MYSQL_USER", default="rental"),
        "PASSWORD": env("MYSQL_PASSWORD", default=""),
        "HOST": env("MYSQL_HOST", default="mysql"),
        "PORT": env("MYSQL_PORT", default="3306"),
        "OPTIONS": {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'"},
        "CONN_MAX_AGE": 60,
        "ATOMIC_REQUESTS": False,
    }
}

# 文档库：MongoDB（合同扫描件 / 留痕附件 / 配置）
MONGO_URL = env("MONGO_URL", default="mongodb://mongo:27017")
MONGO_DB = env("MONGO_DB", default="rental_lcm_docs")

PASSWORD_HASHERS = ["django.contrib.auth.hashers.BCryptSHA256PasswordHasher"]

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_TZ = True

SESSION_TTL_HOURS = env.int("SESSION_TTL_HOURS", default=12)
LOGIN_MAX_FAILS = 5
LOGIN_LOCK_MINUTES = 15
# 小程序令牌与 Web 同体系，独立签发（audience 区分）
MP_TOKEN_AUDIENCE = "mp"

# 企业微信自建应用（网页授权 sso）：值为空时相关接口返回 503
WECOM_CORP_ID = env("WECOM_CORP_ID", default="")
WECOM_AGENT_ID = env("WECOM_AGENT_ID", default="")
WECOM_SECRET = env("WECOM_SECRET", default="")
# 必须是企微后台登记的 OAuth 回调完整地址（含协议/域名/端口/路径）
WECOM_REDIRECT_URI = env("WECOM_REDIRECT_URI", default="")
WECOM_TOKEN_AUDIENCE = "wecom"
# 默认只认已绑定账号；设为 1 才允许按 userid 自动建号
WECOM_AUTO_BIND = env.bool("WECOM_AUTO_BIND", default=False)
WECOM_DEFAULT_ROLE = env("WECOM_DEFAULT_ROLE", default="招商")
# 应用消息推送：默认关闭；站点根地址留空时从 OAuth 回调地址推导
WECOM_PUSH_ENABLED = env.bool("WECOM_PUSH_ENABLED", default=False)
WECOM_APP_URL = env("WECOM_APP_URL", default="")
# 通讯录同步：默认关闭；离职停用默认开启，但首次同步与异常比例不触发
WECOM_DIRECTORY_SYNC = env.bool("WECOM_DIRECTORY_SYNC", default=False)
WECOM_DIRECTORY_DISABLE_DEPARTED = env.bool("WECOM_DIRECTORY_DISABLE_DEPARTED", default=True)
WECOM_DIRECTORY_MAX_DEPART_RATIO = env.float("WECOM_DIRECTORY_MAX_DEPART_RATIO", default=0.5)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.auth.BearerSessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["apps.accounts.permissions.RBACPermission"],
    "COERCE_DECIMAL_TO_STRING": False,  # 与 OpenAPI 一致：金额为 number
    "EXCEPTION_HANDLER": "apps.core.errors.exception_handler",
    "DEFAULT_PAGINATION_CLASS": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"login": "20/min", "export": "10/hour", "admin": "120/min"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
