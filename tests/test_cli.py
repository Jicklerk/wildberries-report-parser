import csv
import json
import runpy
import sys
from io import StringIO
from pathlib import Path

import pytest

from wildberries_report_parser import ReportError, parse, write_report
from wildberries_report_parser.cli import main


@pytest.fixture
def sample(tmp_path):
    file = tmp_path / "report.csv"
    file.write_text(
        "Дата продажи;Тип документа;Обоснование для оплаты;Артикул поставщика;К перечислению продавцу за реализованный товар;Удержания\n"
        "01.02.2026;Продажа;Продажа;=1+1;900,90;90,90\n"
        "01.02.2026;Возврат;Возврат;0002;800;\n"
        "01.02.2026;;Удержания;;;1,10\n",
        encoding="utf-8",
    )
    return str(file)


def test_summary_and_expected(sample, capsys):
    assert main([sample, "--expect=8.90"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["entries"], result["source_rows"], result["total"]) == (4, 3, "8.90")
    assert result["by_category"] == {"deduction": "-92.00", "return": "-800.00", "sale": "900.90"}
    assert "delivery" in result["missing_fields"]


@pytest.mark.parametrize(
    "group", ["category", "date", "article", "nm_id", "warehouse", "srid", "operation", "brand"]
)
def test_group_by(sample, group, capsys):
    assert main([sample, "--group-by", group]) == 0
    data = json.loads(capsys.readouterr().out)["groups"]
    assert sum(i["count"] for i in data) == 4
    assert main([sample, "--group-by", group, "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == data


def test_json(sample, capsys):
    assert main([sample, "--format", "json"]) == 0
    records = json.loads(capsys.readouterr().out)
    assert records[0]["article"] == "=1+1"
    assert records[0]["source_row"] == records[1]["source_row"] == 2
    assert records[2]["date"] == "2026-02-01"
    assert records[2]["article"] == "0002" and records[2]["amount"] == "-800.00"


@pytest.mark.parametrize("args", [[], ["--group-by", "article"]])
def test_csv_file(sample, tmp_path, args):
    dest = tmp_path / "test.csv"
    assert main([sample, "--format", "csv", "-o", str(dest), *args]) == 0
    with dest.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream, delimiter=";"))
    assert records[0]["article"] == "'=1+1"
    assert records[-1]["article"] == ""
    assert records[-1].get("amount", records[-1].get("total")) == "-1.10"


def test_no_overwrite(sample, capsys):
    before = Path(sample).read_bytes()
    assert main([sample, "-o", sample]) == 2
    assert "exists" in capsys.readouterr().err
    assert Path(sample).read_bytes() == before


@pytest.mark.parametrize("check", ["8.91", "bad"])
def test_fail_before_export(sample, tmp_path, check):
    output = tmp_path / "report.json"
    assert main([sample, "--expect", check, "-o", str(output)]) == 2
    assert not output.exists()


def test_failure_does_not_emit_input(sample, capsys):
    p = Path(sample)
    p.write_text(p.read_text().replace("900,90", "sensitive-demo"))
    assert main([sample, "--format", "json"]) == 2
    result = capsys.readouterr()
    assert "sensitive-demo" not in result.err and "row 2" in result.err
    assert result.out == ""


def test_module(sample, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wb-report", sample])
    with pytest.raises(SystemExit) as result:
        runpy.run_module("wildberries_report_parser", run_name="__main__")
    assert result.value.code == 0 and json.loads(capsys.readouterr().out)["total"] == "8.90"


def test_invalid_format(sample):
    with pytest.raises(ReportError):
        write_report(parse(sample), "txt", StringIO())


def test_demo(tmp_path):
    script = Path(__file__).resolve().parents[1] / "examples" / "make_demo.py"
    file = tmp_path / "demo.xlsx"
    runpy.run_path(str(script))["make_demo"](file)
    report = parse(file)
    assert report.total == report.declared_total == 3939
    assert report.source_rows == 11 and len(report.rows) == 14
    assert not report.missing_fields
    assert report.group_by("article")[""].total == -270
