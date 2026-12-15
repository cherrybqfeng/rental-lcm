"""四级单价（元/㎡·天，全部不含税）：合同 → 让利 → 成本 → 实际。

① 合同单价 = 标准公式推算 = 季度租金÷3×12÷365÷合同面积（等价 price_day / list_price）
② 让利单价 = 扣免租折让后的净有效单价（等价 NER = (租金总额−折让)/(面积×总天数)）
③ 成本单价 = 让利单价 − (中介费+招商服务费)/(合同面积×合同总天数)
④ 实际单价 = (房租实收 − 佣金 + 违约金 − 退租扣款)/(合同面积×实际占用天数)

约定：
- 分母面积统一用「合同面积」（contract_area，手动录入）；历史合同无合同面积时兼容回退计租面积（area）。
  ①/② 由 rent_engine 按计租面积算出，写入前乘「计租面积/合同面积」系数换算到合同面积口径。
  分母面积不采用物业计算面积（prop_area）。
- 合同总天数 = 到期日 − 生效日 + 1；实际占用天数 = 实际退租日 − 生效日 + 1。
- 生效日缺省时兼容旧数据退回起租日（历史合同未存生效日的情形）。
- 佣金为「中介费 + 招商服务费」合计；红冲单金额为负，直接相加即自动抵减。
- 单价均按 4 位小数（q4）；分母 ≤ 0 时返回 0，不抛异常。
"""
from __future__ import annotations

from datetime import date

from .money import D, q4


def total_days(rent_start: date, end_date: date) -> int:
    """合同总天数（含首尾）。"""
    return max((end_date - rent_start).days + 1, 0) if rent_start and end_date else 0


def occupied_days(rent_start: date, actual_exit: date) -> int:
    """实际占用天数（含首尾）。"""
    return max((actual_exit - rent_start).days + 1, 0) if rent_start and actual_exit else 0


def cost_unit_price(ner, area, days, commission_total=0):
    """③ 成本单价 = 让利单价 − 佣金/(合同面积×合同总天数)。"""
    denom = D(str(area or 0)) * D(str(days or 0))
    if denom <= 0:
        return D(0)
    return q4(D(str(ner or 0)) - D(str(commission_total or 0)) / denom)


def actual_unit_price(*, rent_received, commission_total, penalty, deduct, area, days):
    """④ 实际单价 = (房租实收 − 佣金 + 违约金 − 退租扣款)/(合同面积×实际占用天数)。

    penalty 为违约金（收入项，加），deduct 为退租扣款（支出项，减）。
    """
    denom = D(str(area or 0)) * D(str(days or 0))
    if denom <= 0:
        return D(0)
    net = (D(str(rent_received or 0)) - D(str(commission_total or 0))
           + D(str(penalty or 0)) - D(str(deduct or 0)))
    return q4(net / denom)
