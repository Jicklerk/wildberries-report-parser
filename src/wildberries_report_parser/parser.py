"""Detect one tabular RUB report, then validate every operation."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator, Sequence
from itertools import islice
from pathlib import Path
from typing import TextIO
from zipfile import ZipFile

from openpyxl import load_workbook

from .ledger import AMOUNTS, HEADERS, REQUIRED, entries
from .model import Entry, Report, ReportError
from .values import money, normalize

MAX_HEADER = 30
MAX_COLUMNS = 256
MAX_ROWS = 500_000
MAX_BYTES = 64 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024

_FIELDS = {name: key for key, names in HEADERS.items() for name in names}
_FOOTERS = {"итого", "всего", "общий итог"}
_INVALID = object()
Row = Sequence[object]
Header = dict[str, int]


def _find(rows: Iterator[Row]) -> tuple[int, Header] | None:
    for number, cells in enumerate(islice(rows, MAX_HEADER), 1):
        header: Header = {}
        duplicates = set()
        for index, cell in enumerate(cells):
            key = _FIELDS.get(normalize(cell).lstrip("\ufeff").rstrip("."))
            if key is not None:
                if key in header:
                    duplicates.add(key)
                header[key] = index
        if REQUIRED <= header.keys():
            if duplicates:
                raise ReportError(f"row {number}: duplicate column {sorted(duplicates)[0]}")
            if len(cells) > MAX_COLUMNS:
                raise ReportError(f"row {number}: too many columns")
            return number, header
    return None


def _select(matches: list):
    if not matches:
        raise ReportError(
            "missing header in first 30 rows: Дата продажи, Тип документа, Обоснование для оплаты, К перечислению продавцу за реализованный товар"
        )
    if len(matches) > 1:
        raise ReportError("multiple matching tables; specify sheet or delimiter")
    return matches[0]


def _consume(rows: Iterable[Row], header_row: int, header: Header, sheet: str | None) -> Report:
    data: list[Entry] = []
    source_rows = 0
    declared = None
    for index, cells in enumerate(rows, header_row + 1):
        if index > MAX_ROWS or len(cells) > MAX_COLUMNS:
            raise ReportError(f"row {index}: table too large")
        if all(c is None or (isinstance(c, str) and not c.strip()) for c in cells):
            continue
        if declared is not None:
            raise ReportError(f"row {index}: unexpected content after total")
        raw = {k: cells[j] if j < len(cells) else None for k, j in header.items()}
        for key, value in raw.items():
            if value is _INVALID:
                raise ReportError(f"row {index}, {key}: Excel formula or error")
        first = next((normalize(c).rstrip(":") for c in cells if normalize(c)), "")
        if first in _FOOTERS and normalize(raw["date"]).rstrip(":") in _FOOTERS | {""}:
            if not normalize(raw.get("control")):
                raise ReportError(f"row {index}: footer needs a separate Итого к оплате field")
            declared = money(raw["control"])
            continue
        try:
            data.extend(entries(raw, index))
        except ReportError as error:
            raise ReportError(f"row {index}: {error}") from error
        source_rows += 1
    if not data:
        raise ReportError("no operations found")
    report = Report(
        tuple(data),
        header_row,
        sheet,
        declared,
        source_rows,
        tuple(field for field in AMOUNTS if field not in header),
    )
    if declared is not None and declared != report.total:
        raise ReportError(f"total mismatch: calculated {report.total}, declared {declared}")
    return report


def _csv(file: TextIO, delimiter: str | None) -> Report:
    choices = (";", ",", "\t")
    if delimiter is not None and delimiter not in choices:
        raise ReportError("delimiter must be semicolon, comma or tab")
    matches = []
    for sep in (delimiter,) if delimiter else choices:
        file.seek(0)
        try:
            candidate = _find(csv.reader(file, delimiter=sep, strict=True))
        except csv.Error:
            continue
        if candidate:
            matches.append((sep, *candidate))
    sep, number, header = _select(matches)
    file.seek(0)
    reader = csv.reader(file, delimiter=sep, strict=True)
    columns = len(next(islice(reader, number - 1, None)))

    def checked() -> Iterator[Row]:
        for index, row in enumerate(reader, number + 1):
            if len(row) != columns and any(cell.strip() for cell in row):
                raise ReportError(f"row {index}: CSV width differs from header; check CSV quoting")
            yield row

    return _consume(checked(), number, header, None)


def _excel_rows(sheet) -> Iterator[Row]:
    # Some exports declare a stale A1-only used range.
    sheet.reset_dimensions()
    for row in sheet.iter_rows():
        yield tuple(_INVALID if cell.data_type in {"f", "e"} else cell.value for cell in row)


def _xlsx(path: Path, sheet: str | None) -> Report:
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 4096 or sum(e.file_size for e in entries) > MAX_EXPANDED:
            raise ReportError("XLSX archive exceeds size limit")
    workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if sheet is not None and sheet not in workbook.sheetnames:
            raise ReportError("requested sheet was not found")
        matches = []
        for tab in workbook.worksheets:
            if (sheet is None and tab.sheet_state != "visible") or (
                sheet is not None and tab.title != sheet
            ):
                continue
            candidate = _find(_excel_rows(tab))
            if candidate:
                matches.append((tab, *candidate))
        tab, number, header = _select(matches)
        return _consume(islice(_excel_rows(tab), number, None), number, header, tab.title)
    finally:
        workbook.close()


def parse(
    path: str | Path,
    *,
    sheet: str | None = None,
    encoding: str = "utf-8-sig",
    delimiter: str | None = None,
) -> Report:
    """Load one local XLSX or CSV. Fail the entire report on invalid data."""
    path = Path(path)
    if not path.is_file():
        raise ReportError("input must be a local file")
    if path.stat().st_size > MAX_BYTES:
        raise ReportError("file exceeds 64 MiB")
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        if delimiter is not None or encoding != "utf-8-sig":
            raise ReportError("delimiter and encoding are CSV options")
        try:
            return _xlsx(path, sheet)
        except (ReportError, OSError, MemoryError):
            raise
        except Exception as error:
            # XML, ZIP and style decoding can fail through different backends.
            raise ReportError("cannot decode XLSX workbook") from error
    if suffix != ".csv":
        raise ReportError("expected .xlsx or .csv")
    if sheet is not None:
        raise ReportError("sheet is an XLSX option")
    try:
        with path.open(encoding=encoding, newline="") as file:
            return _csv(file, delimiter)
    except (LookupError, UnicodeError) as error:
        raise ReportError("check CSV encoding (utf-8-sig or cp1251)") from error
    except csv.Error as error:
        raise ReportError("malformed CSV") from error
