"""Small, immutable public data model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext


class ReportError(ValueError):
    """The input cannot be interpreted as a complete weekly sales report."""


@dataclass(frozen=True, slots=True)
class Entry:
    source_row: int
    date: date
    operation: str
    category: str
    amount: Decimal
    document: str = ""
    article: str = ""
    nm_id: str = ""
    srid: str = ""
    brand: str = ""
    warehouse: str = ""


GROUP_FIELDS = ("category", "date", "article", "nm_id", "srid", "operation", "brand", "warehouse")
_ZERO = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class Balance:
    """Signed postings for one key. A zero-value row still counts."""

    count: int
    credits: Decimal
    debits: Decimal

    @property
    def total(self) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = 40
            return self.credits + self.debits


@dataclass(frozen=True, slots=True)
class Report:
    rows: tuple[Entry, ...]
    header_row: int
    sheet: str | None
    declared_total: Decimal | None
    source_rows: int
    missing_fields: tuple[str, ...]

    @property
    def total(self) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = 40
            return sum((row.amount for row in self.rows), Decimal("0.00"))

    def by_category(self) -> dict[str, Decimal]:
        """Return signed subtotals. Categories do not change the source sign."""
        return {k: item.total for k, item in self.group_by("category").items()}

    def group_by(self, field: str) -> dict[str, Balance]:
        """Keep first-seen order, including an empty key for unassigned rows."""
        if field not in GROUP_FIELDS:
            raise ReportError("unsupported group field")
        result: dict[str, Balance] = {}
        empty = Balance(0, _ZERO, _ZERO)
        with localcontext() as ctx:
            ctx.prec = 40
            for row in self.rows:
                key = str(getattr(row, field))
                old = result.get(key, empty)
                result[key] = Balance(
                    old.count + 1,
                    old.credits + max(row.amount, _ZERO),
                    old.debits + min(row.amount, _ZERO),
                )
        return result
