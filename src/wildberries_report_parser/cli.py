"""Command line interface and deterministic exports."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from .export import write_report
from .model import GROUP_FIELDS, Report, ReportError
from .parser import parse
from .values import money


def _export(report: Report, fmt: str, path: Path, group_by: str | None) -> None:
    # Publish only a complete file. link() fails if the destination already exists.
    encoding = "utf-8-sig" if fmt == "csv" else "utf-8"
    with NamedTemporaryFile(
        mode="w", encoding=encoding, dir=path.parent, newline="", delete=False
    ) as output:
        temp = Path(output.name)
        try:
            write_report(report, fmt, output, group_by=group_by)
            output.close()
            os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wb-report", description="Validate a local Wildberries weekly sales report (RUB)."
    )
    parser.add_argument("file", type=Path, help="input.xlsx or input.csv")
    parser.add_argument("--sheet", help="exact Excel worksheet name")
    parser.add_argument(
        "--encoding",
        choices=["utf-8-sig", "cp1251"],
        default="utf-8-sig",
        help="CSV input encoding",
    )
    parser.add_argument(
        "--delimiter", choices=[";", ",", "tab"], help="CSV input separator (auto by default)"
    )
    parser.add_argument("--format", choices=["summary", "json", "csv"], default="summary")
    parser.add_argument(
        "--group-by", choices=GROUP_FIELDS, help="sum signed operations by this field"
    )
    parser.add_argument("--expect", help="fail if the signed total differs from this RUB amount")
    parser.add_argument("-o", "--output", type=Path, help="write a new file instead of stdout")
    args = parser.parse_args(argv)
    try:
        report = parse(
            args.file,
            sheet=args.sheet,
            encoding=args.encoding,
            delimiter="\t" if args.delimiter == "tab" else args.delimiter,
        )
        if report.missing_fields and args.format != "summary":
            print(
                "warning: missing amount columns: " + ", ".join(report.missing_fields),
                file=sys.stderr,
            )
        if args.expect is not None and report.total != money(args.expect):
            raise ReportError(f"expected total mismatch: calculated {report.total}")
        if args.output is None:
            write_report(report, args.format, sys.stdout, group_by=args.group_by)
        else:
            _export(report, args.format, args.output, args.group_by)
    except FileExistsError:
        print("error: output already exists; choose a new name", file=sys.stderr)
        return 2
    except (OSError, ReportError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0
