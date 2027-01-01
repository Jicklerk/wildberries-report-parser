"""Run the same Python parser and exports in a disposable browser worker."""

from __future__ import annotations

import io
import json
from decimal import Decimal, localcontext
from pathlib import Path

from wildberries_report_parser import Report, ReportError, parse, write_report
from wildberries_report_parser.export import grouped_records


def read_local(path: str, sheet: str = "") -> Report:
    if path.endswith(".xlsx"):
        return parse(path, sheet=sheet or None)
    try:
        return parse(path)
    except ReportError as error:
        if isinstance(error.__cause__, UnicodeDecodeError):
            return parse(path, encoding="cp1251")
        raise


def summary(report: Report) -> dict:
    with localcontext() as ctx:
        ctx.prec = 40
        credits = sum((r.amount for r in report.rows if r.amount > 0), Decimal("0.00"))
        return {
            "rows": len(report.rows),
            "source_rows": report.source_rows,
            "missing": report.missing_fields,
            "credits": str(credits),
            "debits": str(report.total - credits),
            "total": str(report.total),
            "checked": report.declared_total is not None,
        }


def table(report: Report, field: str) -> dict:
    stream = io.StringIO(newline="")
    write_report(report, "csv", stream, group_by=field)
    return {
        "field": field,
        "groups": list(grouped_records(report, field)),
        "csv": stream.getvalue(),
    }


def load(path: str, sheet: str) -> str:
    from wildberries_report_parser import parser

    global current
    parser.MAX_ROWS = 80000
    parser.MAX_EXPANDED = 96 * 1024 * 1024
    try:
        current = read_local(path, sheet)
        return json.dumps(summary(current))
    except ReportError as error:
        return json.dumps({"error": str(error)})
    finally:
        Path(path).unlink(missing_ok=True)


def group(field: str) -> str:
    return json.dumps(table(current, field), ensure_ascii=False)
