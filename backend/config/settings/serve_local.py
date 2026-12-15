"""本地起服务专用：继承 standalone，移除未安装的 whitenoise。"""
from .standalone import *  # noqa

# 本环境未安装 whitenoise：中间件改为 base 的安全集合；静态由 urls._serve_spa 直接托管。
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
# 不使用 whitenoise storage（避免 import），静态不经 collectstatic。
STATICFILES_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"
