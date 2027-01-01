"""Convert one WB detail row into signed movements without allocating fees."""

from __future__ import annotations

from decimal import Decimal

from .model import Entry, ReportError
from .values import as_date, currency, identifier, label, money, normalize

COSTS = {
    "delivery": ("услуги по доставке товара покупателю", "стоимость логистики", "логистика"),
    "storage": ("хранение", "стоимость хранения"),
    "deduction": ("удержания", "прочие удержания", "прочие удержания/выплаты"),
    "penalty": ("общая сумма штрафов", "штрафы", "сумма штрафов"),
    "acceptance": (
        "операции при приемке",
        "платная приемка",
        "приемка",
        "услуга по обработке товара",
        "стоимость приемки",
    ),
    "adjustment": (
        "корректировка вознаграждения вайлдберриз (вв)",
        "корректировка вознаграждения вайлдбериз (вв)",
        "корректировка вв",
        "корректировка вознаграждения wildberries (вв)",
    ),
    "payout_fee": (
        "разовое изменение срока перечисления денежных средств",
        "разовое изменение срока перечисления денежных средства",
    ),
}
LOYALTY = {
    "loyalty_fee": ("стоимость участия в программе лояльности",),
    "cashback": (
        "сумма, удержанная за начисленные баллы программы лояльности",
        "сумма удержанная за начисленные баллы программы лояльности",
    ),
}
AMOUNTS = {
    "transfer": (
        "к перечислению продавцу за реализованный товар",
        "k перечислению продавцу за реализованный товар",
    ),
    **COSTS,
    **LOYALTY,
    "compensation": ("компенсация скидки по программе лояльности",),
}
IDENTIFIERS = {
    "article": ("артикул поставщика", "артикул продавца"),
    "nm_id": ("код номенклатуры", "номенклатура", "артикул wb", "артикул вб", "nm id", "nmid"),
    "srid": ("srid", "sr id"),
    "brand": ("бренд",),
    "warehouse": ("склад", "название склада", "наименование склада"),
}
HEADERS = {
    "date": ("дата продажи", "дата операции"),
    "document": ("тип документа",),
    "operation": ("обоснование для оплаты", "обоснование оплаты"),
    "currency": ("валюта", "код валюты", "валюта отчета"),
    "control": ("итого к оплате",),
    **IDENTIFIERS,
    **AMOUNTS,
}
REQUIRED = {"date", "document", "operation", "transfer"}
_REASONS = {
    "логистика": "delivery",
    "хранение": "storage",
    "штраф": "penalty",
    "удержания": "deduction",
    "услуга по обработке товара": "acceptance",
    "платная приемка": "acceptance",
    "операции при приемке": "acceptance",
    "приемка": "acceptance",
    "штрафы": "penalty",
    "корректировка вознаграждения вайлдберриз (вв)": "adjustment",
    **{
        alias: name
        for name, aliases in {
            **LOYALTY,
            "compensation": AMOUNTS["compensation"],
            "payout_fee": COSTS["payout_fee"],
        }.items()
        for alias in aliases
    },
}


def entries(raw: dict[str, object], number: int) -> list[Entry]:
    """Preserve input precision, even when the caller has a low Decimal context."""
    currency(raw.get("currency"))
    operation = label(raw["operation"])
    day = as_date(raw["date"])
    doc = normalize(raw["document"])
    if doc not in ("продажа", "возврат", ""):
        raise ReportError("unknown document type")
    ids = {}
    for field in IDENTIFIERS:
        try:
            ids[field] = identifier(raw.get(field))
        except ReportError as error:
            raise ReportError(f"{field}: {error}") from error
    expected = _REASONS.get(normalize(operation))
    if expected and (expected not in raw or not normalize(raw[expected])):
        raise ReportError(f"missing {expected} amount for this operation")
    result = []

    def add(category: str, value: Decimal):
        result.append(
            Entry(number, day, operation, category, value, identifier(raw["document"]), **ids)
        )

    supplied = False
    for field in AMOUNTS:
        cell = raw.get(field)
        if cell is None or (isinstance(cell, str) and not cell.strip()):
            if field == "transfer" and normalize(operation) in ("продажа", "возврат"):
                raise ReportError("missing transfer amount")
            continue
        supplied = True
        try:
            value = money(cell)
        except ReportError as error:
            raise ReportError(f"{field}: {error}") from error
        if not value:
            continue
        if field in COSTS:
            # Expenses are positive in WB. A negative debit is a refund.
            add(field, value.copy_negate())
        elif field == "compensation":
            # The compensation column already carries its sign.
            add(field, value)
        else:
            if not doc or value < 0:
                raise ReportError(
                    f"{field}: expected an unsigned amount and a sale/return document"
                )
            returned = doc == "возврат"
            if field == "transfer":
                add("return" if returned else "sale", value.copy_negate() if returned else value)
            else:
                add(field, value if returned else value.copy_negate())
    if not supplied:
        raise ReportError("no recognized monetary value")
    if not result:
        add("no_amount", Decimal("0.00"))
    return result
