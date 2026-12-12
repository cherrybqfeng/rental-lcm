"""企业微信应用消息推送：提醒规则 → 收件人 → textcard → 投递台账。

推送失败只落台账、不影响站内提醒生成；token 失效自动刷新并重试一次。
"""
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.core.errors import ApiError
from apps.lcm.models import Reminder, ReminderRule

from . import wecom
from .models import User, WecomIdentity, WecomPush

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
TOKEN_INVALID_CODES = {40014, 42001, 42009}  # access_token 无效 / 过期
ACTIVE_STATUSES = ("启用", "待激活")
PUSH_CHANNEL = "企微"


def enabled():
    return bool(settings.WECOM_PUSH_ENABLED and wecom.enabled())


def app_url():
    """站点根地址：优先显式配置，否则从 OAuth 回调地址推导。"""
    if settings.WECOM_APP_URL:
        return settings.WECOM_APP_URL.rstrip("/")
    return settings.WECOM_REDIRECT_URI.rsplit("/api/v1/", 1)[0].rstrip("/")


def reminder_url():
    """卡片链接走 SSO 入口；next 随签名 state 传递，登录后直达提醒页。"""
    return f"{app_url()}/api/v1/auth/wecom/authorize?{urlencode({'next': '/reminders'})}"


def channel_enabled(rule):
    """规则 channels 中移除「企微」即可单独关闭该规则的推送。"""
    return PUSH_CHANNEL in (rule.channels or [])


def recipients(rule):
    """按规则角色 × 企微绑定解析收件人。

    排除停用/锁定、未改密（SSO 会拒绝）以及未绑定企微的成员。
    """
    names = list(rule.roles or [])
    if not names or not wecom.enabled():
        return []
    users = User.objects.filter(
        Q(roles__name__in=names) | Q(main_role__name__in=names),
        status__in=ACTIVE_STATUSES,
        must_change_password=False,
    ).distinct()
    uids = list(users.values_list("id", flat=True))
    bound = dict(WecomIdentity.objects.filter(
        corp_id=settings.WECOM_CORP_ID, user_id__in=uids,
    ).values_list("user_id", "userid"))
    return [(uid, bound[uid]) for uid in uids if uid in bound]


def _card(reminder, rule):
    title = f"{rule.name}·{reminder.category}"[:26]
    description = (f"{reminder.title}\n"
                   f"提醒日期：{reminder.fire_date:%Y-%m-%d}\n"
                   "请进入系统查看详情并处理。")
    return title, description[:512]


def send_card(userid, title, description, url):
    """发送 textcard，成功返回 msgid；token 失效时刷新一次再试。"""
    body = {
        "touser": userid,
        "msgtype": "textcard",
        "agentid": int(settings.WECOM_AGENT_ID),
        "textcard": {"title": title, "description": description, "url": url, "btntxt": "查看详情"},
        "safe": 0,
    }
    for attempt in range(2):
        data = wecom._api_post("message/send", {"access_token": wecom.access_token()}, body)
        code = data.get("errcode", 0)
        if code == 0:
            return str(data.get("msgid", ""))
        if code in TOKEN_INVALID_CODES and attempt == 0:
            wecom.invalidate_token()
            continue
        raise ApiError("WECOM_SEND_FAILED", f"企微消息发送失败（errcode={code}）", 502)
    return ""


def _deliver(row, reminder, rule, url):
    """投递单条台账；返回是否成功。所有异常在此收敛，不向上抛。"""
    row.attempts += 1
    row.last_attempt_at = timezone.now()
    try:
        msgid = send_card(row.userid, *_card(reminder, rule), url)
    except Exception as exc:
        row.status = "failed"
        row.error = str(exc)[:300]
        row.save(update_fields=["status", "error", "attempts", "last_attempt_at"])
        log.warning("企微提醒推送失败: reminder=%s userid=%s err=%s", reminder.id, row.userid, row.error)
        return False
    row.status = "sent"
    row.msgid = msgid
    row.error = ""
    row.sent_at = timezone.now()
    row.save(update_fields=["status", "msgid", "error", "attempts", "last_attempt_at", "sent_at"])
    return True


def _rules_map():
    return {r.code: r for r in ReminderRule.objects.filter(enabled=True)}


def push(reminder_ids):
    """把新生成的站内提醒推送给对应角色；已发送/超限的台账自动跳过。"""
    stats = {"enabled": enabled(), "sent": 0, "failed": 0, "skipped": 0}
    if not stats["enabled"]:
        return stats
    rules = _rules_map()
    url = reminder_url()
    for reminder in Reminder.objects.filter(id__in=reminder_ids):
        rule = rules.get(reminder.rule_code)
        if not rule or not channel_enabled(rule):
            stats["skipped"] += 1
            continue
        for _uid, userid in recipients(rule):
            row, _created = WecomPush.objects.get_or_create(reminder=reminder, userid=userid)
            if row.status == "sent" or row.attempts >= MAX_ATTEMPTS:
                stats["skipped"] += 1
                continue
            if _deliver(row, reminder, rule, url):
                stats["sent"] += 1
            else:
                stats["failed"] += 1
    return stats


def retry_failed(limit=50):
    """重投失败的台账（未达最大次数）；可由定时任务或管理命令调用。"""
    stats = {"enabled": enabled(), "sent": 0, "failed": 0, "skipped": 0}
    if not stats["enabled"]:
        return stats
    rules = _rules_map()
    url = reminder_url()
    rows = WecomPush.objects.filter(status="failed", attempts__lt=MAX_ATTEMPTS) \
        .select_related("reminder").order_by("last_attempt_at")[:limit]
    for row in rows:
        rule = rules.get(row.reminder.rule_code)
        if not rule or not channel_enabled(rule):
            stats["skipped"] += 1
            continue
        if _deliver(row, row.reminder, rule, url):
            stats["sent"] += 1
        else:
            stats["failed"] += 1
    return stats
