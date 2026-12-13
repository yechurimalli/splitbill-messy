import re
from decimal import Decimal, InvalidOperation


def to_float(value):
    if not is_valid_amount(value):
        raise ValueError("amount")
    return float(value)


def round_rupees(value):
    if not is_valid_amount(value):
        raise ValueError("amount")
    return round(to_float(value), 2)


def as_money(value):
    if isinstance(value, str):
        if not is_valid_amount(value):
            raise ValueError("amount")
        value = Decimal(value)
    elif not isinstance(value, (int, float, Decimal)):
        raise ValueError("amount")

    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError("amount")
    if not amount.is_finite():
        raise ValueError("amount")
    return f"{amount:.2f}"


def is_valid_amount(value):
    if not isinstance(value, str):
        return False
    if not re.fullmatch(r"[0-9]+\.[0-9]{2}", value):
        return False
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return False
    return amount.is_finite() and amount > 0
