"""五角色 RBAC 矩阵 —— 逐字取自高保真原型「角色与权限」页（20+ 项）。
● = full（可查看并可编辑）  ○ = read（只读）  — = none（不可见）。
服务端强制：菜单隐藏 ≠ 无权限，越权一律 403 + 留痕。"""

ROLES = ["决策人", "招商", "财务", "物业", "系统管理员"]
SYSTEM_ROLE = "系统管理员"

# 权限码 -> (名称, [决策人, 招商, 财务, 物业, 系统管理员])
_F, _R, _N = "full", "read", "none"
MATRIX = {
    "contract.view": ("合同 · 查看", [_F, _F, _F, _F, _F]),
    "contract.create": ("合同 · 新建", [_N, _F, _N, _N, _F]),
    "contract.edit_all": ("合同 · 编辑（整本合同）", [_N, _N, _N, _N, _F]),
    "contract.quote": ("报价测算（NER）", [_R, _F, _R, _N, _F]),
    "receivable.manage": ("收款 / 对账 / 佣金", [_R, _N, _F, _N, _F]),
    "commission.view": ("佣金计提 · 查看", [_R, _R, _F, _N, _F]),
    "commission.feedback": ("佣金计提 · 金额异议反馈", [_N, _F, _F, _N, _F]),
    "agent.add": ("中介 · 新增", [_N, _F, _N, _N, _F]),
    "agent.edit": ("中介 · 编辑", [_N, _F, _N, _N, _F]),
    "agent.delete": ("中介 · 删除", [_N, _N, _N, _N, _F]),
    "agent.status": ("中介 · 合作状态变更", [_N, _F, _N, _N, _F]),
    "plan.edit_unreconciled": ("收款计划 · 编辑（未核销期次）", [_N, _N, _F, _N, _F]),
    "unit.view": ("房源 · 查看", [_R, _R, _N, _F, _F]),
    "unit.add": ("房源 · 新增", [_N, _N, _N, _N, _F]),
    "unit.edit": ("房源 · 编辑（面积/房号/状态）", [_N, _N, _N, _N, _F]),
    "unit.delete": ("房源 · 删除", [_N, _N, _N, _N, _F]),
    "unit.split": ("房源 · 拆分", [_N, _N, _N, _N, _F]),
    "unit.merge": ("房源 · 合并", [_N, _N, _N, _N, _F]),
    "unit.manage": ("房源 · 全权管理", [_N, _N, _N, _N, _F]),
    "exit.manage": ("退租 · 发起 / 结算", [_R, _F, _F, _R, _F]),
    "reminder.rule_manage": ("提醒规则配置", [_R, _R, _R, _R, _F]),
    "approval.execute": ("审批记录执行", [_N, _N, _N, _N, _F]),
    "master.manage": ("基础数据 · 查看 / 维护", [_R, _R, _R, _R, _F]),
    "admin.manage": ("用户 / 备份", [_N, _N, _N, _N, _F]),
    "integration.manage": ("财务系统对接（集成中心）", [_N, _N, _N, _N, _F]),
    "user.view": ("账号 · 查看", [_R, _R, _R, _R, _F]),
    "user.manage": ("账号 · 创建 / 停用 / 移交", [_N, _N, _N, _N, _F]),
    "role.manage": ("角色与权限配置", [_N, _N, _N, _N, _F]),
    "audit.read": ("审计日志 / 留痕导出", [_R, _N, _R, _N, _F]),
}

# 敏感权限：须二次验证并强制留痕（原型「权限项」页）
SENSITIVE = {"contract.edit_all", "receivable.manage", "plan.edit_unreconciled", "user.manage",
             "role.manage", "audit.read", "integration.manage", "admin.manage", "master.manage", "unit.delete",
             "unit.merge", "agent.delete"}

LEVEL_RANK = {_N: 0, _R: 1, _F: 2}


def level_for(role: str, code: str) -> str:
    row = MATRIX.get(code)
    if not row or role not in ROLES:
        return _N
    return row[1][ROLES.index(role)]
