"""自动化测试 / CI 使用：SQLite 内存库 + mongomock，不依赖外部服务。
（预发布「test 环境」的容器配置见 settings/staging.py，使用真实 MySQL + MongoDB。）"""
from .base import *  # noqa

SECRET_KEY = "test-only"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # 仅测试：加速
MONGO_URL = "mongomock://localhost"
# 测试中放宽限流（限流行为本身由 test_login_rate_limit 单独覆盖）
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"login": "100000/min", "export": "100000/min", "admin": "100000/min"},
}
