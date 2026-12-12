from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.urls import include, path
from pathlib import Path

urlpatterns = [
    path("api/v1/", include("apps.lcm.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.core.urls")),
]

# 独立运行模式：由 Django 直接托管前端 Vue SPA（哈希路由，无需 URL 重写）
_STATIC_ROOT = Path(getattr(settings, "STATIC_ROOT", None) or (settings.BASE_DIR / "static"))


def _serve_spa(request, path: str = ""):
    """命中真实构建产物则返回该文件，否则回落 index.html。"""
    root = _STATIC_ROOT.resolve()
    if path:
        candidate = (root / path).resolve()
        # 防目录穿越：仅允许返回 STATIC_ROOT 之内的文件
        if root in candidate.parents and candidate.is_file():
            return FileResponse(open(candidate, "rb"))
    index = root / "index.html"
    if index.is_file():
        return FileResponse(open(index, "rb"), content_type="text/html")
    return HttpResponse("前端未构建，请先运行 npm run build", status=503)


# 仅当启用静态托管（独立版 DEBUG=True 或显式配置了 STATIC_ROOT）时挂载
if settings.DEBUG or getattr(settings, "STATIC_ROOT", None):
    urlpatterns += [
        path("", _serve_spa),
        path("<path:path>", _serve_spa),
    ]
