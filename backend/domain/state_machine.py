"""合同八态状态机（见 架构与设计 7.4）。"""
from __future__ import annotations

STATES = ["draft", "pending_sign", "signed", "leasing", "amended", "expired", "vacating", "terminated"]

# (from, to) -> 触发
TRANSITIONS = {
    ("draft", "pending_sign"): "submit",
    ("pending_sign", "signed"): "sign",
    ("signed", "leasing"): "start",
    ("leasing", "expired"): "expire",
    ("leasing", "vacating"): "exit_early_or_breach",
    ("expired", "vacating"): "exit_expiry",
    ("vacating", "terminated"): "exit_close",
    ("leasing", "amended"): "supplement_effective",
    ("amended", "leasing"): "amend_period_end",
}


class IllegalTransition(Exception):
    pass


def check(frm: str, to: str, prev_lc: str | None = None) -> None:
    if frm not in STATES or to not in STATES:
        raise IllegalTransition(f"未知状态：{frm} → {to}")
    if frm == "vacating" and prev_lc and to == prev_lc:  # 取消退租
        return
    if (frm, to) not in TRANSITIONS:
        raise IllegalTransition(f"非法状态流转：{frm} → {to}")


def room_occupied(lc: str) -> bool:
    return lc in {"signed", "leasing", "amended", "expired", "vacating"}


def can_bill(lc: str) -> bool:
    return lc in {"leasing", "amended"}
