"""企业微信通讯录只读同步：可见范围内部门/成员 → 绑定、调岗与离职停用。

普通自建应用只能拉取「可见范围内」的部门与成员，所以离职停用带安全阈值：
首次同步、空结果或离职比例异常时只记台账不执行停用，避免误伤。
"""
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.audit import audit
from apps.core.errors import ApiError

from . import wecom
from .models import User, WecomDirectoryMember, WecomDirectorySync, WecomIdentity

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("启用", "待激活")


def enabled():
    return bool(settings.WECOM_DIRECTORY_SYNC and wecom.enabled())


def fetch_departments():
    """拉取可见范围内部门，返回 {部门ID: 原始记录}。"""
    data = wecom._api_get("department/list", {"access_token": wecom.access_token()})
    out = {}
    for d in data.get("department") or []:
        try:
            did = int(d.get("id"))
        except (TypeError, ValueError):
            continue
        out[did] = d
    return out


def fetch_members(departments):
    """逐个部门拉成员（接口不支持一次拉子部门），按 userid 去重。"""
    token = wecom.access_token()
    members = {}
    for did in sorted(departments):
        data = wecom._api_get("user/simplelist", {"access_token": token, "department_id": did})
        for m in data.get("userlist") or []:
            userid = str(m.get("userid") or "").strip()
            if userid:
                members[userid] = m
    return members


def dept_text(member, departments):
    """部门 ID 转名称，用 / 连接；未知部门保留 ID 以便对账。"""
    names = []
    for raw in member.get("department") or []:
        try:
            did = int(raw)
        except (TypeError, ValueError):
            continue
        names.append((departments.get(did) or {}).get("name") or str(did))
    return "/".join(names)[:128]


def _match_user(userid):
    """按工号/账号唯一匹配本地账号；不自动建号（沿用 SSO 的绑定入口）。"""
    matches = list(User.objects.filter(emp_no=userid)[:2]) or list(User.objects.filter(username=userid)[:2])
    return matches[0] if len(matches) == 1 else None


def _can_disable(previous, current):
    """返回 (是否允许停用, 原因)。"""
    if not settings.WECOM_DIRECTORY_DISABLE_DEPARTED:
        return False, "离职停用开关关闭"
    if not previous:
        return False, "首次同步，仅建立快照"
    if not current:
        return False, "企微返回空成员列表，疑似权限异常"
    ratio = len(previous - current) / len(previous)
    if ratio > settings.WECOM_DIRECTORY_MAX_DEPART_RATIO:
        return False, f"离职比例 {ratio:.0%} 超过阈值，疑似可见范围变更"
    return True, ""


def sync_directory(dry_run=False):
    """全量同步；返回统计与明细。dry_run 只读、不写库。"""
    stats = {"enabled": enabled(), "departments": 0, "members": 0, "linked": 0,
             "updated": 0, "departed": 0, "unmatched": 0, "status": "skipped"}
    if not stats["enabled"]:
        return {**stats, "detail": {}}

    corp = settings.WECOM_CORP_ID
    sync_row = None if dry_run else WecomDirectorySync.objects.create(corp_id=corp)
    detail = {}
    try:
        departments = fetch_departments()
        if not departments:
            raise ApiError("WECOM_DEPT_EMPTY", "企微部门列表为空，请检查应用可见范围", 502)
        members = fetch_members(departments)
        if not members:
            raise ApiError("WECOM_MEMBER_EMPTY", "企微成员列表为空，请检查应用可见范围", 502)
        stats["departments"] = len(departments)
        stats["members"] = len(members)

        previous = set(WecomDirectoryMember.objects.filter(corp_id=corp, active=True)
                       .values_list("userid", flat=True))
        current = set(members)
        unmatched = []
        for userid, raw in members.items():
            text = dept_text(raw, departments)
            ident = WecomIdentity.objects.select_related("user").filter(corp_id=corp, userid=userid).first()
            if ident:
                u = ident.user
                if u.dept != text and u.status in ACTIVE_STATUSES:
                    stats["updated"] += 1
                    detail.setdefault("changed_dept", []).append(userid)
                    if not dry_run:
                        before = u.dept
                        u.dept = text
                        u.save(update_fields=["dept"])
                        audit(None, "修改", "user", u.id, before_after={"dept": [before, text]},
                              note="企微通讯录调岗", source="wecom")
                continue
            match = _match_user(userid)
            if match:
                stats["linked"] += 1
                if not dry_run:
                    WecomIdentity.objects.get_or_create(
                        corp_id=corp, userid=userid,
                        defaults={"user": match, "bound_by": "directory"})
                    if match.dept != text and match.status in ACTIVE_STATUSES:
                        before = match.dept
                        match.dept = text
                        match.save(update_fields=["dept"])
                        audit(None, "修改", "user", match.id,
                              before_after={"dept": [before, text]},
                              note="企微通讯录绑定同步部门", source="wecom")
            else:
                stats["unmatched"] += 1
                unmatched.append(userid)
        detail["unmatched"] = unmatched[:50]

        can_disable, reason = _can_disable(previous, current)
        if not can_disable:
            detail["depart_skipped_reason"] = reason
        else:
            departed = previous - current
            detail["departed"] = sorted(departed)[:50]
            for userid in sorted(departed):
                ident = WecomIdentity.objects.select_related("user").filter(corp_id=corp, userid=userid).first()
                if not ident or ident.user.status == "停用":
                    continue
                stats["departed"] += 1
                if not dry_run:
                    u = ident.user
                    before = u.status
                    u.status = "停用"
                    u.save(update_fields=["status"])
                    u.tokens.update(revoked=True)  # 与人工停用一致：立即踢出全部会话
                    audit(None, "修改", "user", u.id, before_after={"status": [before, "停用"]},
                          note="企微通讯录成员离职/移出可见范围", source="wecom")

        if not dry_run:
            with transaction.atomic():
                for userid, raw in members.items():
                    WecomDirectoryMember.objects.update_or_create(
                        corp_id=corp, userid=userid,
                        defaults={"name": str(raw.get("name") or "")[:64],
                                  "dept": dept_text(raw, departments),
                                  "departments": raw.get("department") or [],
                                  "active": True, "last_seen_at": timezone.now()})
                # 阈值拒绝时不标记 inactive，保留下次重试机会
                if can_disable:
                    WecomDirectoryMember.objects.filter(corp_id=corp, active=True) \
                        .exclude(userid__in=current).update(active=False)
        stats["status"] = "success"
    except Exception as exc:
        stats["status"] = "failed"
        detail["error"] = str(exc)[:300]
        logger.exception("企微通讯录同步失败")

    if sync_row:
        sync_row.status = stats["status"]
        sync_row.departments = stats["departments"]
        sync_row.members = stats["members"]
        sync_row.linked = stats["linked"]
        sync_row.updated = stats["updated"]
        sync_row.departed = stats["departed"]
        sync_row.unmatched = stats["unmatched"]
        sync_row.detail = detail
        sync_row.finished_at = timezone.now()
        sync_row.save(update_fields=["status", "departments", "members", "linked", "updated",
                                     "departed", "unmatched", "detail", "finished_at"])
    return {**stats, "detail": detail}
