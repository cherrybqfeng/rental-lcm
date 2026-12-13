import re
import secrets
from datetime import date, timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.core.signing import BadSignature
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, HttpResponseRedirect
from django.utils import timezone
from django.utils.html import escape
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.core.errors import ApiError, Conflict, Invalid
from apps.core.models import AuditLog

from . import wecom
from .auth import _hash, issue_token
from .models import Role, RolePermission, SessionToken, User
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


DATA_SCOPES = ("全部", "本部门及下属", "本部门", "仅本人")


def _role_item(r):
    # 成员数须与权限解析口径一致：main_role 与 roles(m2m) 取并集、按人去重。
    member_count = User.objects.filter(Q(main_role=r) | Q(roles__id=r.id)).distinct().count()
    return {"role_id": r.id, "name": r.name, "is_system": r.is_system,
            "description": r.description, "max_data_scope": r.max_data_scope,
            "member_count": member_count}


class RolesView(APIView):
    perm_map = {"GET": "user.view", "POST": "role.manage"}

    def get(self, request):
        return Response({"items": [_role_item(r) for r in Role.objects.all().order_by("id")]})

    @transaction.atomic
    def post(self, request):
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("请填写变更原因（写入审计）")
        name = str(request.data.get("name") or "").strip()
        if not name or len(name) > 32:
            raise Invalid("角色名称须为 1–32 字")
        if Role.objects.filter(name=name).exists():
            raise Conflict("角色名称已存在")
        scope = str(request.data.get("max_data_scope") or "全部")
        if scope not in DATA_SCOPES:
            raise Invalid("数据范围非法")
        role = Role.objects.create(name=name, description=str(request.data.get("description") or "")[:200],
                                   max_data_scope=scope, is_system=False)
        audit(request, "新建", "role", role.id, before_after={"name": name, "max_data_scope": scope}, note=reason)
        return Response(_role_item(role), status=201)


class RoleDetailView(APIView):
    perm_map = {"PUT": "role.manage", "DELETE": "role.manage"}

    def _role(self, role_id):
        role = Role.objects.filter(pk=role_id).first()
        if not role:
            raise ApiError("NOT_FOUND", "角色不存在", 404)
        return role

    @transaction.atomic
    def put(self, request, role_id):
        role = self._role(role_id)
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("请填写变更原因（写入审计）")
        before = {}
        if "name" in request.data:
            name = str(request.data.get("name") or "").strip()
            if not name or len(name) > 32:
                raise Invalid("角色名称须为 1–32 字")
            if name != role.name:
                if role.is_system:
                    raise Conflict("系统内置角色不可改名")
                if Role.objects.filter(name=name).exclude(pk=role.id).exists():
                    raise Conflict("角色名称已存在")
                before["name"] = role.name
                role.name = name
        if "description" in request.data:
            desc = str(request.data.get("description") or "")[:200]
            if desc != role.description:
                before["description"] = role.description
                role.description = desc
        if "max_data_scope" in request.data:
            scope = str(request.data.get("max_data_scope") or "")
            if scope not in DATA_SCOPES:
                raise Invalid("数据范围非法")
            if scope != role.max_data_scope:
                before["max_data_scope"] = role.max_data_scope
                role.max_data_scope = scope
        if before:
            role.save()
        audit(request, "修改", "role", role.id, before_after=before, note=reason)
        return Response(_role_item(role))

    @transaction.atomic
    def delete(self, request, role_id):
        role = self._role(role_id)
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise Invalid("请填写变更原因（写入审计）")
        if role.is_system:
            raise Conflict("系统内置角色不可删除")
        if User.objects.filter(Q(main_role=role) | Q(roles__id=role.id)).exists():
            raise Conflict("该角色下仍有成员，请先调整账号角色")
        name = role.name
        role.delete()
        audit(request, "删除", "role", role_id, before_after={"name": name}, note=reason)
        return Response(status=204)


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


# ───────────────────────── 企业微信单点登录 ─────────────────────────
def _wecom_error_page(message):
    html = ("<!doctype html><meta charset='utf-8'><title>企业微信登录失败</title>"
            "<div style='max-width:520px;margin:80px auto;font:14px/1.8 sans-serif'>"
            "<h3 style='font-size:16px'>企业微信登录失败</h3><p>%s</p>"
            "<a href='/#/login'>返回登录页</a></div>")
    return HttpResponse(html % escape(message), status=400, content_type="text/html; charset=utf-8")


@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def wecom_status(request):
    """公开状态：前端据此决定是否展示企微登录入口；不暴露任何凭据。"""
    return Response({"enabled": wecom.enabled()})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def wecom_authorize(request):
    """工作台/PC 入口：302 到企微授权页；state 签名并写 httpOnly Cookie。"""
    try:
        wecom.require_enabled()
        state = wecom.make_state(wecom.safe_next(request.query_params.get("next", "")))
        resp = HttpResponseRedirect(wecom.authorize_url(state))
    except ApiError as exc:
        return _wecom_error_page(str(exc.detail))
    resp.set_cookie(wecom.STATE_COOKIE, state, max_age=wecom.STATE_TTL,
                    httponly=True, samesite="Lax", secure=request.is_secure(),
                    path="/api/v1/auth/wecom/")
    return resp


@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def wecom_callback(request):
    """企微回调：校验 state → code 换 userid → 绑定 → 签发令牌 → 一次性桥接 Cookie。"""
    try:
        wecom.require_enabled()
        state = request.query_params.get("state", "")
        cookie_state = request.COOKIES.get(wecom.STATE_COOKIE, "")
        if not state or state != cookie_state or not wecom.verify_state(state):
            raise ApiError("WECOM_STATE_INVALID", "授权状态校验失败，请重新从系统内发起登录", 400)
        code = (request.query_params.get("code") or "").strip()
        if not code:
            raise ApiError("WECOM_CODE_MISSING", "缺少授权 code", 400)
        userid = wecom.userid_from_code(code)
        user = wecom.resolve_user(userid)
        if not user.is_active or user.status in ("停用", "锁定"):
            raise ApiError("WECOM_USER_DISABLED", "账号已停用或锁定", 403)
        if user.must_change_password:
            raise ApiError("PASSWORD_CHANGE_REQUIRED", "请先用账号口令完成首次改密", 403)
        token, _exp = issue_token(user, settings.WECOM_TOKEN_AUDIENCE, request.META.get("REMOTE_ADDR"))
        request.user = user
        audit(request, "登录", "user", user.id, actor=user.name, source="wecom")
        bridge = signing.dumps({"t": token, "uid": user.id}, salt=wecom.BRIDGE_SALT)
        target = "/#/wecom/callback"
        if nxt := wecom.state_next(state):
            target += "?" + urlencode({"next": nxt})
        resp = HttpResponseRedirect(target)
        resp.delete_cookie(wecom.STATE_COOKIE, path="/api/v1/auth/wecom/")
        resp.set_cookie(wecom.BRIDGE_COOKIE, bridge, max_age=60, httponly=True,
                        samesite="Lax", secure=request.is_secure(), path="/")
        return resp
    except ApiError as exc:
        return _wecom_error_page(str(exc.detail))


@api_view(["POST"])
@authentication_classes([])
@permission_classes([])
def wecom_session(request):
    """前端回调页调用：用一次性桥接 Cookie 换取新的 Bearer 令牌。"""
    raw = request.COOKIES.get(wecom.BRIDGE_COOKIE, "")
    if not raw:
        raise ApiError("WECOM_BRIDGE_MISSING", "授权已过期，请重新登录", 401)
    try:
        data = signing.loads(raw, salt=wecom.BRIDGE_SALT, max_age=60)
    except BadSignature:
        raise ApiError("WECOM_BRIDGE_INVALID", "授权已失效，请重新登录", 401)
    token, uid = data.get("t", ""), data.get("uid")
    st = SessionToken.objects.select_related("user").filter(
        token_hash=_hash(token), revoked=False, expires_at__gt=timezone.now()).first()
    if not st or st.user_id != uid:
        raise ApiError("WECOM_BRIDGE_INVALID", "授权已失效，请重新登录", 401)
    user = st.user
    if not user.is_active or user.status in ("停用", "锁定") or user.must_change_password:
        raise ApiError("WECOM_USER_DISABLED", "账号不可用，请联系管理员", 403)
    # 一次性：吊销桥接令牌再签发新令牌，避免 Cookie 被重放
    st.revoked = True
    st.save(update_fields=["revoked"])
    fresh, exp = issue_token(user, settings.WECOM_TOKEN_AUDIENCE, request.META.get("REMOTE_ADDR"))
    resp = Response({"token": fresh,
                     "expires_at": timezone.localtime(exp).strftime("%Y-%m-%d %H:%M:%S"),
                     "user": user_dict(user)})
    resp.delete_cookie(wecom.BRIDGE_COOKIE, path="/")
    return resp
