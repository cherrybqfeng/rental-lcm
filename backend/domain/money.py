from decimal import ROUND_HALF_UP, Decimal

D = Decimal


def q2(x) -> Decimal:
    """金额：2 位小数，四舍五入（禁止浮点）。"""
    return D(str(x)).quantize(D("0.01"), ROUND_HALF_UP)


def q4(x) -> Decimal:
    """单价（元/㎡/天）：4 位小数。"""
    return D(str(x)).quantize(D("0.0001"), ROUND_HALF_UP)
