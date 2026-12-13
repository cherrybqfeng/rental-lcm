"""账单生成辅助：每条房租账单按合同税率快照生成对应「税金」账单。

金额口径：房租账单仍为不含税金额；税金账单 = 房租金额 × 税率快照，单独入账。
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from domain.money import D, q2

from .models import Receivable


def tax_amount(amount: Decimal, tax_point: Decimal | None) -> Decimal:
    """按不含税金额计算税金；税率为 0 / 空时不生成税金。"""
    if tax_point is None or D(str(tax_point)) <= 0:
        return D(0)
    return q2(D(str(amount)) * D(str(tax_point)))


def unique_bill_no(candidate: str) -> str:
    """避免重新生成计划时与已作废账单的账单号冲突。"""
    base, suffix = candidate, 1
    while Receivable.objects.filter(bill_no=candidate).exists():
        candidate = f"{base}-{suffix:02d}"
        suffix += 1
    return candidate


def rent_bill_no(contract_id: int, period_from: date, seq: int) -> str:
    return unique_bill_no(f"BL-{period_from:%Y%m}-{contract_id:04d}{seq:02d}")


def tax_bill_no(rent_no: str) -> str:
    return unique_bill_no(f"BL-T{rent_no[3:]}")


def create_tax_bill(rent: Receivable) -> Receivable | None:
    """为一条房租账单生成对应税金账单；税率为空 / 为 0 时不生成。"""
    amount = tax_amount(rent.amount, rent.tax_point)
    if rent.cat != "房租" or amount <= 0:
        return None
    exists = rent.tax_bills.filter(void=False).first()
    if exists:
        return exists
    return Receivable.objects.create(
        bill_no=tax_bill_no(rent.bill_no), contract=rent.contract, seq=rent.seq,
        period_from=rent.period_from, period_to=rent.period_to, due_date=rent.due_date,
        grace_days=rent.grace_days, cat="税金", amount=amount, tax_point=rent.tax_point,
        account_tail=rent.account_tail, entity_name=rent.entity_name,
        entity_credit_code=rent.entity_credit_code, source_bill=rent)


def sync_tax_bill(rent: Receivable) -> Receivable | None:
    """房租账单被改价 / 改期 / 改科目后，同步对应税金账单。"""
    tax = rent.tax_bills.filter(void=False).first()
    amount = tax_amount(rent.amount, rent.tax_point)
    if rent.cat != "房租" or amount <= 0:
        if tax:
            tax.void = True
            tax.save(update_fields=["void"])
        return None
    if not tax:
        return create_tax_bill(rent)
    tax.seq = rent.seq
    tax.period_from = rent.period_from
    tax.period_to = rent.period_to
    tax.due_date = rent.due_date
    tax.grace_days = rent.grace_days
    tax.amount = amount
    tax.tax_point = rent.tax_point
    tax.account_tail = rent.account_tail
    tax.entity_name = rent.entity_name
    tax.entity_credit_code = rent.entity_credit_code
    tax.save(update_fields=["seq", "period_from", "period_to", "due_date", "grace_days",
                            "amount", "tax_point", "account_tail", "entity_name", "entity_credit_code"])
    return tax


def void_tax_bills(rent: Receivable) -> None:
    """作废房租账单时一并作废对应税金账单。"""
    rent.tax_bills.filter(void=False).update(void=True)
