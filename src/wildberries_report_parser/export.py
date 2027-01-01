"""Stable serialization shared by the CLI and browser."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from dataclasses import fields
from typing import TextIO

from .model import Entry, Report, ReportError


def _record(row: Entry) -> dict:
    result = {field.name: getattr(row, field.name) for field in fields(row)}
    result["date"] = row.date.isoformat()
    result["amount"] = str(row.amount)
    return result


def _excel_text(value: object) -> object:
    if isinstance(value, str) and value.lstrip("\ufeff \r\n\t").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def grouped_records(report: Report, group_by: str) -> Iterator[dict]:
    """Yield exportable group records without rounding monetary values."""
    for key, item in report.group_by(group_by).items():
        yield {
            group_by: key,
            "count": item.count,
            "credits": str(item.credits),
            "debits": str(item.debits),
            "total": str(item.total),
        }


def write_report(report: Report, fmt: str, out: TextIO, *, group_by: str | None = None) -> None:
    """Write a JSON summary, JSON records or spreadsheet-friendly CSV to a text stream."""
    if fmt not in ("summary", "json", "csv"):
        raise ReportError("expected summary, json or csv")
    records = (
        grouped_records(report, group_by) if group_by else (_record(row) for row in report.rows)
    )
    if fmt == "csv":
        writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
        writer.writerow(
            [group_by, "count", "credits", "debits", "total"]
            if group_by
            else [field.name for field in fields(Entry)]
        )
        for record in records:
            writer.writerow(
                [
                    v if k in ("amount", "credits", "debits", "total") else _excel_text(v)
                    for k, v in record.items()
                ]
            )
        return
    if fmt == "json":
        out.write("[\n")
        for i, record in enumerate(records):
            if i:
                out.write(",\n")
            json.dump(record, out, ensure_ascii=False)
        out.write("\n]\n")
        return
    summary = {
        "entries": len(report.rows),
        "source_rows": report.source_rows,
        "missing_fields": report.missing_fields,
        "currency": "RUB",
        "total": str(report.total),
        "declared_total": str(report.declared_total) if report.declared_total is not None else None,
        "by_category": {key: str(total) for key, total in sorted(report.by_category().items())},
    }
    if group_by:
        summary["groups"] = list(records)
    print(json.dumps(summary, indent=2, ensure_ascii=False), file=out)
