from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.audit import audit
from apps.core.errors import ApiError

from .rbac import LEVEL_RANK


class RBACPermission(BasePermission):
    """服务端强制：视图声明 perm_map = {'GET': 'contract.view', 'POST': 'contract.create'}。
    读方法需 ≥ read，写方法需 full；POST 但语义只读（如试算）用 read_only_methods 声明。
    小程序令牌（audience=mp）只允许 /mp/* 与两个标记已读接口。"""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(request, "audience", "web") == "mp" and not getattr(view, "mp_allowed", False):
            self._deny(request, "小程序令牌无权访问该接口")
        pm = getattr(view, "perm_map", None)
        if not pm:
            return True
        code = pm.get(request.method)
        if code is None:
            return True
        need = "read" if (request.method in SAFE_METHODS or request.method in getattr(view, "read_only_methods", ())) else "full"
        if LEVEL_RANK[user.level(code)] >= LEVEL_RANK[need]:
            return True
        self._deny(request, f"缺少权限 {code}（需 {need}）")

    @staticmethod
    def _deny(request, msg):
        audit(request, "越权拒绝", "api", request.path, note=f"{request.method} {request.path}", result="被拒")
        raise ApiError("FORBIDDEN", msg, 403)
