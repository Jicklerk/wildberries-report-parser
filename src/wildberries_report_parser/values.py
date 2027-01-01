"""Normalization rules for the RUB WB detail layout."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, localcontext

from .model import ReportError

_SPACES = re.compile(r"\s+")
_MONEY = re.compile(r"[+-]?(?:[0-9]{1,18}|[0-9]{1,3}(?: [0-9]{3}){1,5})(?:[.,][0-9]{1,6})?")
_RUB = re.compile(r"\s*(?:₽|руб\.?|rub)$", re.IGNORECASE)


def normalize(value: object) -> str:
    return (
        _SPACES.sub(" ", ("" if value is None else str(value)).strip()).casefold().replace("ё", "е")
    )


def money(value: object) -> Decimal:
    """Reject invalid grouping, non-finite values and more than six decimal places."""
    raw = str(value).strip()
    if len(raw) > 48:
        raise ReportError("amount too long")
    raw = _RUB.sub("", raw).replace("−", "-")
    raw = raw.replace("\u00a0", " ").replace("\u202f", " ")
    if raw.startswith("(") and raw.endswith(")"):
        raw = "-" + raw[1:-1].strip()
    if not _MONEY.fullmatch(raw):
        raise ReportError("expected a RUB amount with at most six decimal places")
    with localcontext() as ctx:
        ctx.prec = 40
        value = Decimal(raw.replace(" ", "").replace(",", "."))
        return value if value.as_tuple().exponent < -2 else value.quantize(Decimal("0.01"))


def as_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    for pattern in (
        "%d.%m.%Y",
        "%Y-%m-%d",
        "%d.%m.%Y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%Y-%m-%d %H:%M",
    ):
        try:
            return datetime.strptime(raw, pattern).date()
        except ValueError:
            continue
    raise ReportError("invalid sale date")


def identifier(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if type(value) in (int, float) and abs(value) < 10**15 and value == int(value):
        return str(int(value))
    raise ReportError("store long or non-integer identifiers as text")


def label(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReportError("expected non-empty text")
    return value.strip()


def currency(value: object) -> None:
    if normalize(value) not in ("", "643", "rub", "руб", "руб.", "₽"):
        raise ReportError("only RUB is supported")
