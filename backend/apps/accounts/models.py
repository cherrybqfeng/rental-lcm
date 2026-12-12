from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone

from .rbac import LEVEL_RANK


class Role(models.Model):
    name = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=200, blank=True)
    is_system = models.BooleanField(default=False)  # 系统内置不可删除
    max_data_scope = models.CharField(max_length=16, default="全部")

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="perms")
    code = models.CharField(max_length=48)
    level = models.CharField(max_length=4, default="none")  # full / read / none
    need_2fa = models.BooleanField(default=False)

    class Meta:
        unique_together = [("role", "code")]


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra):
        u = self.model(username=username, **extra)
        u.set_password(password)
        u.save(using=self._db)
        return u


class User(AbstractBaseUser):
    STATUSES = ["启用", "待激活", "锁定", "停用"]
    username = models.CharField(max_length=64, unique=True)
    emp_no = models.CharField(max_length=16, blank=True)
    name = models.CharField(max_length=64)
    dept = models.CharField(max_length=32, blank=True)
    post = models.CharField(max_length=32, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.CharField(max_length=128, blank=True)
    roles = models.ManyToManyField(Role, blank=True, related_name="users")
    main_role = models.ForeignKey(Role, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    data_scope = models.CharField(max_length=16, default="全部")
    status = models.CharField(max_length=8, default="待激活")
    failed_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    must_change_password = models.BooleanField(default=True)
    mfa_type = models.CharField(max_length=12, default="none")
    valid_to = models.DateField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    # last_login 由 AbstractBaseUser 提供；这里不重复

    USERNAME_FIELD = "username"
    objects = UserManager()

    @property
    def is_active(self):
        return self.status in ("启用", "待激活")

    @property
    def main_role_name(self):
        return self.main_role.name if self.main_role_id else ""

    def role_names(self):
        names = {r.name for r in self.roles.all()}
        if self.main_role_id:
            names.add(self.main_role.name)
        return names

    def level(self, code: str) -> str:
        """多角色取最高权限。以数据库中的角色权限为准（可由管理员调整）。"""
        best = "none"
        qs = RolePermission.objects.filter(role__in=list(self.roles.all()) + ([self.main_role] if self.main_role_id else []), code=code)
        for p in qs:
            if LEVEL_RANK[p.level] > LEVEL_RANK[best]:
                best = p.level
        return best

    def permissions_map(self):
        out = {}
        # Include both roles (many-to-many) and main_role
        roles_list = list(self.roles.all())
        if self.main_role_id:
            roles_list.append(self.main_role)
        for p in RolePermission.objects.filter(role__in=roles_list):
            if LEVEL_RANK[p.level] > LEVEL_RANK.get(out.get(p.code, "none"), 0):
                out[p.code] = p.level
        return out

    def locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())


class SessionToken(models.Model):
    """会话令牌：服务端存储（只存 SHA-256），可吊销，登出即失效。"""
    token_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tokens")
    audience = models.CharField(max_length=8, default="web")  # web / mp
    expires_at = models.DateTimeField()
    revoked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
