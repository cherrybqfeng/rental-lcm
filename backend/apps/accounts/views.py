import re
import secrets
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Conflict, Invalid
from apps.core.models import AuditLog

from .auth import issue_token
from .models import Role, RolePermission, User
from .rbac import MATRIX, ROLES, SENSITIVE, SYSTEM_ROLE

PW_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,}$")


def mask_phone(p):
    return p[:3] + "****" + p[-4:] if p and len(p) >= 7 else p


def user_dict(u, full=False):
    return {
        "user_id": u.id, "emp_no": u.emp_no, "username": u.username, "name": u.name, "dept": u.dept,
        "post": u.post, "phone": u.phone if full else mask_phone(u.phone),
        "email": u.email if full else (u.email[:1] + "***" if u.email else ""),
        "role": u.main_role_name, "role_ids": [r.id for r in u.roles.all()],
        "main_role_id": u.main_role_id, "data_scope": u.data_scope, "status": u.status,
        "is_active": u.is_active, "failed_count": u.failed_count,
        "locked_until": timezone.localtime(u.locked_until).strftime("%Y-%m-%d %H:%M") if u.locked_until else None,
        "mfa_type": u.mfa_type, "must_change_password": u.must_change_password,
        "valid_to": u.valid_to.isoformat() if u.valid_to else None,
        "last_login_at": timezone.localtime(u.last_login_at).strftime("%Y-%m-%d %H:%M") if u.last_login_at else None,
    }


@api_view(["POST"])
@authentication_classes([])
@permission_classes([])
@throttle_classes([ScopedRateThrottle])
def login(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    ip = request.META.get("REMOTE_ADDR")
    try:
        u = User.objects.get(username=username)
    except User.DoesNotExist:
        audit(request, "登录失败", "user", username, note="账号不存在", result="被拒", actor=username)
        raise ApiError("UNAUTHORIZED", "账号或口令错误", 401)
    if u.locked():
        raise ApiError("LOCKED", f"账号已锁定，请 {settings.LOGIN_LOCK_MINUTES} 分钟后重试", 423)
    if not u.is_active:
        raise ApiError("UNAUTHORIZED", "账号已停用", 401)
    if not u.check_password(password):
        u.failed_count += 1
        if u.failed_count >= settings.LOGIN_MAX_FAILS:
            u.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            u.status = "锁定"
            u.save(update_fields=["failed_count", "locked_until", "status"])
            audit(request, "锁定", "user", u.id, note="失败 5 次锁定", result="被拒", actor=u.name)
            raise ApiError("LOCKED", f"失败 {settings.LOGIN_MAX_FAILS} 次，已锁定 {settings.LOGIN_LOCK_MINUTES} 分钟", 423)
        u.save(update_fields=["failed_count"])
        audit(request, "登录失败", "user", u.id, note=f"第 {u.failed_count} 次失败", result="被拒", actor=u.name)
        raise ApiError("UNAUTHORIZED", "账号或口令错误", 401)
    if u.status == "锁定":  # 锁定期已过
        u.status = "启用"
    u.failed_count, u.locked_until = 0, None
    u.last_login_at, u.last_login_ip = timezone.now(), ip
    u.save(update_fields=["failed_count", "locked_until", "last_login_at", "last_login_ip", "status"])
    aud = "mp" if request.data.get("client") == "mp" else "web"
    token, exp = issue_token(u, aud, ip)
    request.user = u
    audit(request, "登录", "user", u.id, actor=u.name, source=aud)
    return Response({"token": token, "expires_at": timezone.localtime(exp).strftime("%Y-%m-%d %H:%M:%S"), "user": user_dict(u)})


login.cls.throttle_scope = "login"  # 登录限流（按 IP）：缓解口令喷洒


@api_view(["POST"])
def logout(request):
    request.session_token.revoked = True
    request.session_token.save(update_fields=["revoked"])
    audit(request, "登出", "user", request.user.id)
    return Response(status=204)


@api_view(["GET"])
def me(request):
    perms = [f"{c}:{lv}" for c, lv in request.user.permissions_map().items() if lv != "none"]
    return Response({"user": user_dict(request.user), "permissions": perms})
me.mp_allowed = True


@api_view(["POST"])
def change_password(request):
    old, new = request.data.get("old_password", ""), request.data.get("new_password", "")
    if not request.user.check_password(old):
        raise ApiError("VALIDATION_FAILED", "原口令错误", 400)
    if not PW_RE.match(new):
        raise ApiError("VALIDATION_FAILED", "新口令至少 8 位且含字母与数字", 400)
    request.user.set_password(new)
    request.user.must_change_password = False
    request.user.status = "启用"
    request.user.save()
    request.session_token.__class__.objects.filter(user=request.user).exclude(pk=request.session_token.pk).update(revoked=True)
    audit(request, "修改", "user", request.user.id, note="修改口令")
    return Response(status=204)


class UsersView(APIView):
    perm_map = {"GET": "user.view", "POST": "user.manage"}

    def get(self, request):
        qs = User.objects.all().order_by("id")
        if kw := request.query_params.get("keyword"):
            qs = qs.filter(name__icontains=kw) | qs.filter(username__icontains=kw)
        if st := request.query_params.get("status"):
            qs = qs.filter(status=st)
        full = request.user.level("user.manage") == "full"
        items = [user_dict(u, full) for u in qs.distinct()]
        return Response({"items": items, "total": len(items)})

    @transaction.atomic
    def post(self, request):
        d = request.data
        for f in ("username", "name", "role"):
            if not d.get(f) and not (f == "role" and d.get("role_ids")):
                raise Invalid(f"缺少必填字段 {f}")
        if User.objects.filter(username=d["username"]).exists():
            raise Conflict("账号已存在")
        role = Role.objects.filter(name=d.get("role")).first() if d.get("role") else Role.objects.filter(id=(d.get("main_role_id") or (d.get("role_ids") or [0])[0])).first()
        if not role:
            raise Invalid("角色不存在")
        temp = secrets.token_urlsafe(9)  # 一次性口令：首次登录强制改密；仅在创建响应中返回一次
        u = User.objects.create_user(d["username"], password=temp, name=d["name"], dept=d.get("dept", ""),
                                     post=d.get("post", ""), emp_no=d.get("emp_no", ""),
                                     data_scope=d.get("data_scope", "全部"), main_role=role,
                                     must_change_password=True, status="待激活")
        u.roles.add(role)
        audit(request, "新建", "user", u.id, before_after={"username": u.username, "role": role.name})
        return Response({**user_dict(u, True), "temp_password": temp}, status=201)


@api_view(["POST"])
def user_status(request, user_id):
    if request.user.level("user.manage") != "full":
        audit(request, "越权拒绝", "user", user_id, result="被拒")
        raise ApiError("FORBIDDEN", "缺少权限 user.manage", 403)
    try:
        u = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        raise ApiError("NOT_FOUND", "账号不存在", 404)
    action = request.data.get("action")
    if u.id == request.user.id and action in ("disable", "leave"):
        raise Conflict("不能停用自己的账号")
    mapping = {"enable": "启用", "disable": "停用", "unlock": "启用", "leave": "停用"}
    if action not in mapping:
        raise Invalid("action 须为 enable / disable / unlock / leave")
    before = u.status
    u.status = mapping[action]
    if action == "unlock":
        u.failed_count, u.locked_until = 0, None
    u.save()
    if u.status == "停用":
        u.tokens.update(revoked=True)  # 停用踢除全部会话
    audit(request, "修改", "user", u.id, before_after={"status": [before, u.status]}, note=request.data.get("reason", ""))
    return Response(user_dict(u, True))


@api_view(["PUT"])
def user_update(request, user_id):
    """编辑账号档案：仅「系统管理员」(user.manage=full)。
    可改：姓名 / 工号 / 手机 / 邮箱 / 部门 / 岗位 / 主角色 / 数据范围 / 有效期至。
    不可改：登录账号（身份）、状态（走停用/启用）、口令（走重置）。"""
    if request.user.level("user.manage") != "full":
        audit(request, "越权拒绝", "user", user_id, result="被拒")
        raise ApiError("FORBIDDEN", "缺少权限 user.manage", 403)
    u = User.objects.filter(pk=user_id).first()
    if not u:
        raise ApiError("NOT_FOUND", "账号不存在", 404)
    d = request.data
    before = {"name": u.name, "emp_no": u.emp_no, "phone": u.phone, "email": u.email,
              "dept": u.dept, "post": u.post, "role": u.main_role_name,
              "data_scope": u.data_scope, "valid_to": u.valid_to.isoformat() if u.valid_to else None}

    name = (d.get("name") or "").strip()
    if not name:
        raise Invalid("姓名必填")

    scope = d.get("data_scope") or u.data_scope
    if scope not in ("全部", "本部门及下属", "本部门", "仅本人"):
        raise Invalid("数据范围取值不合法")

    valid_to = u.valid_to
    if "valid_to" in d:
        raw = (d.get("valid_to") or "").strip()
        if raw:
            try:
                valid_to = date.fromisoformat(raw)
            except ValueError:
                raise Invalid("有效期须为 YYYY-MM-DD")
        else:
            valid_to = None

    u.name = name
    u.emp_no = (d.get("emp_no") or "").strip()
    u.phone = (d.get("phone") or "").strip()
    u.email = (d.get("email") or "").strip()
    u.dept = (d.get("dept") or "").strip()
    u.post = (d.get("post") or "").strip()
    u.data_scope = scope
    u.valid_to = valid_to

    role_name = (d.get("role") or "").strip()
    if role_name and role_name != u.main_role_name:
        if u.id == request.user.id:
            raise Conflict("不能修改自己的主角色；如需变更请由其他系统管理员操作")
        role = Role.objects.filter(name=role_name).first()
        if not role:
            raise Invalid("角色不存在")
        u.main_role = role
        u.roles.set([role])
    u.save()

    after = {"name": u.name, "emp_no": u.emp_no, "phone": u.phone, "email": u.email,
             "dept": u.dept, "post": u.post, "role": u.main_role_name,
             "data_scope": u.data_scope, "valid_to": u.valid_to.isoformat() if u.valid_to else None}
    changed = {k: [before[k], after[k]] for k in before if before[k] != after[k]}
    audit(request, "修改", "user", u.id, before_after=changed or {"note": "无字段变更"},
          note=d.get("reason", ""))
    return Response(user_dict(u, True))


@api_view(["POST"])
def user_reset_password(request, user_id):
    """重置账号口令：仅「系统管理员」(user.manage=full) 可用。
    生成新的一次性口令仅在本次响应返回，库里只存哈希；旧会话全部失效，下次登录强制改密。"""
    if request.user.level("user.manage") != "full":
        audit(request, "越权拒绝", "user", user_id, result="被拒")
        raise ApiError("FORBIDDEN", "缺少权限 user.manage", 403)
    try:
        u = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        raise ApiError("NOT_FOUND", "账号不存在", 404)
    temp = secrets.token_urlsafe(9)
    u.set_password(temp)
    u.must_change_password = True
    u.failed_count, u.locked_until = 0, None
    if u.status == "锁定":
        u.status = "启用"
    u.save()
    u.tokens.update(revoked=True)  # 旧会话立即失效
    audit(request, "重置密码", "user", u.id, before_after={"username": u.username},
          note=request.data.get("reason", ""))
    return Response({"user_id": u.id, "username": u.username, "temp_password": temp}, status=200)


class RolesView(APIView):
    perm_map = {"GET": "user.view"}

    def get(self, request):
        # 成员数须与权限解析口径一致：main_role 与 roles(m2m) 取并集、按人去重。
        # 只数 m2m 会漏掉「仅设了主角色」的账号（如初始化脚本建的 admin），导致与账号总数不一致。
        items = []
        for r in Role.objects.all().order_by("id"):
            member_count = User.objects.filter(Q(main_role=r) | Q(roles__id=r.id)).distinct().count()
            items.append({"role_id": r.id, "name": r.name, "is_system": r.is_system,
                          "description": r.description, "member_count": member_count})
        return Response({"items": items})


class RolePermsView(APIView):
    perm_map = {"GET": "user.view", "PUT": "role.manage"}

    def get(self, request, role_id):
        role = Role.objects.filter(pk=role_id).first()
        if not role:
            raise ApiError("NOT_FOUND", "角色不存在", 404)
        # 从数据库获取已设置的权限
        db_perms = {p.code: p for p in RolePermission.objects.filter(role_id=role_id)}
        # 返回 MATRIX 中定义的所有权限项（包括数据库中没有的）
        items = []
        for code, (name, levels) in MATRIX.items():
            db_perm = db_perms.get(code)
            level = db_perm.level if db_perm else "none"
            need_2fa = db_perm.need_2fa if db_perm else (code in SENSITIVE)
            items.append({"code": code, "name": name, "level": level,
                         "need_2fa": need_2fa, "sensitive": code in SENSITIVE})
        return Response({"items": items})

    @transaction.atomic
    def put(self, request, role_id):
        role = Role.objects.filter(pk=role_id).first()
        if not role:
            raise ApiError("NOT_FOUND", "角色不存在", 404)
        if not request.data.get("reason"):
            raise Invalid("请填写变更原因（写入审计）")
        changes = {}
        for item in request.data.get("items", []):
            if item.get("level") not in ("full", "read", "none") or item.get("code") not in MATRIX:
                raise Invalid(f"非法权限项：{item}")
            p, _ = RolePermission.objects.get_or_create(role=role, code=item["code"])
            if p.level != item["level"]:
                changes[item["code"]] = [p.level, item["level"]]
                p.level = item["level"]
                p.save()
        if role.name == SYSTEM_ROLE and any(v[1] != "full" for k, v in changes.items() if k in ("role.manage", "user.manage")):
            raise Conflict("不能收回系统管理员的账号/角色管理权限")
        audit(request, "授权", "role", role.id, before_after=changes, note=request.data["reason"])
        return Response({"effective_from": timezone.localtime().strftime("%Y-%m-%d %H:%M"), "diff": changes})


class AuditLogsView(APIView):
    perm_map = {"GET": "audit.read"}

    def get(self, request):
        q = request.query_params
        qs = AuditLog.objects.all()
        for f, col in (("ref_type", "ref_type"), ("ref_id", "ref_id"), ("actor", "actor"), ("event_type", "action")):
            if q.get(f):
                qs = qs.filter(**{col: q[f]})
        page, size = int(q.get("page", 1)), min(int(q.get("page_size", 20)), 200)
        total = qs.count()
        rows = qs[(page - 1) * size: page * size]
        return Response({"items": [{
            "log_id": a.log_id, "ref_type": a.ref_type, "ref_id": a.ref_id, "action": a.action,
            "actor": a.actor, "actor_role": a.actor_role, "acted_at": timezone.localtime(a.acted_at).strftime("%Y-%m-%d %H:%M:%S"),
            "before_after": a.before_after, "note": a.note, "source": a.source, "result": a.result,
            "source_ip": a.source_ip} for a in rows], "total": total, "page": page, "page_size": size})
