import csv
from datetime import date, datetime
from decimal import Decimal, localcontext

import pytest
from openpyxl import Workbook

from wildberries_report_parser import ReportError, parse

D = "15.12.2026"
HEAD = [
    "Дата продажи",
    "Тип документа",
    "Обоснование для оплаты",
    "К перечислению продавцу за реализованный товар",
]
COSTS = [
    "Услуги по доставке товара покупателю",
    "Хранение",
    "Удержания",
    "Общая сумма штрафов",
    "Операции при приёмке",
    "Корректировка Вознаграждения Вайлдберриз (ВВ)",
    "Разовое изменение срока перечисления денежных средств",
]
LOYALTY = [
    "Стоимость участия в программе лояльности",
    "Сумма, удержанная за начисленные баллы программы лояльности",
    "Компенсация скидки по программе лояльности",
]


def csv_file(tmp_path, rows, sep=";", encoding="utf-8-sig"):
    file = tmp_path / "report.csv"
    with file.open("w", encoding=encoding, newline="") as output:
        csv.writer(output, delimiter=sep).writerows(rows)
    return file


def xlsx(tmp_path, rows, extra=False):
    book = Workbook()
    book.active.title = "Описание"
    sheet = book.create_sheet("Детализация")
    for row in rows:
        sheet.append(row)
    if extra:
        book.copy_worksheet(sheet)
    file = tmp_path / "report.xlsx"
    book.save(file)
    return file


def test_full_report(tmp_path):
    header = (
        HEAD
        + COSTS
        + LOYALTY
        + [
            "Артикул поставщика",
            "Код номенклатуры",
            "Srid",
            "Бренд",
            "Склад",
            "Вайлдберриз реализовал товар (Пр)",
            "Кол-во",
            "Вознаграждение Вайлдберриз (ВВ)",
        ]
    )
    path = xlsx(
        tmp_path,
        [
            ["Недельная детализация"],
            [],
            header,
            [
                datetime(2026, 12, 15),
                "Продажа",
                "Продажа",
                900,
                50,
                None,
                None,
                None,
                None,
                None,
                None,
                10,
                20,
                30,
                "001",
                "008",
                "AB-001",
                "Tea",
                "Москва",
                1350,
                2,
                150,
            ],
            [
                D,
                "Возврат",
                "Возврат",
                900,
                70,
                None,
                None,
                None,
                None,
                None,
                None,
                10,
                20,
                -30,
                "001",
                "008",
                "AB-001",
                "Tea",
                "Москва",
                1350,
                2,
                150,
            ],
            [D, None, "Удержания", 0, 0, 0, -12],
            [D, None, "Хранение", None, 0, 10],
            [D, None, "Возмещение издержек", 0],
        ],
    )
    report = parse(path)
    assert report.sheet == "Детализация" and report.header_row == 3
    assert report.total == Decimal("-118.00")
    assert report.source_rows == 5 and not report.missing_fields
    assert report.by_category() == {
        "sale": 900,
        "return": -900,
        "delivery": -120,
        "loyalty_fee": 0,
        "cashback": 0,
        "compensation": 0,
        "deduction": 12,
        "storage": -10,
        "no_amount": 0,
    }
    first = report.rows[0]
    assert (first.date, first.article, first.nm_id, first.srid, first.source_row) == (
        date(2026, 12, 15),
        "001",
        "008",
        "AB-001",
        4,
    )
    assert report.group_by("article")[""].total == 2
    assert report.group_by("srid")["AB-001"].total == -120
    assert len(report.rows) == 13


@pytest.mark.parametrize(
    "col", COSTS + ["Платная приемка", "Услуга по обработке товара", "Стоимость логистики"]
)
def test_costs_keep_reversals(tmp_path, col):
    r = parse(
        csv_file(
            tmp_path,
            [
                HEAD + [col],
                [D, "", "Списание", None, "9,10"],
                [D, "Возврат", "Коррекция", 0, "-0.09"],
            ],
        )
    )
    assert r.total == Decimal("-9.01")
    assert r.rows[1].amount == Decimal("0.09")


@pytest.mark.parametrize(("doc", "expected"), [("Продажа", "87.00"), ("Возврат", "-87.00")])
def test_loyalty_signs(tmp_path, doc, expected):
    r = parse(csv_file(tmp_path, [HEAD + LOYALTY, [D, doc, doc, 100, 3, 10, 0]]))
    assert str(r.total) == expected


@pytest.mark.parametrize("sep", [";", ",", "\t"])
def test_csv_headers(tmp_path, sep):
    r = parse(
        csv_file(
            tmp_path,
            [
                ["Отчёт"],
                [
                    "K перечислению\nПродавцу за реализованный Товар",
                    "ТИП документа",
                    "Обоснование для оплаты",
                    "Дата продажи",
                    "Артикул WB",
                ],
                ["1 500,025", "Продажа", "Коррекция продаж", "2026-01-01", "00017"],
            ],
            sep,
        )
    )
    assert r.total == Decimal("1500.025") and r.rows[0].nm_id == "00017"
    assert "delivery" in r.missing_fields


def test_cp1251(tmp_path):
    p = csv_file(tmp_path, [HEAD, [D, "Продажа", "Продажа", 1]], encoding="cp1251")
    with pytest.raises(ReportError, match="encoding"):
        parse(p)
    assert parse(p, encoding="cp1251", delimiter=";").total == 1


@pytest.mark.parametrize(
    "amount", ["NaN", "2e5", "10 50", "1,203.50", "∞", "0.0000001", "18 USD", "9" * 60, "--10", ""]
)
def test_bad_money(tmp_path, amount):
    with pytest.raises(ReportError, match="row 2"):
        parse(csv_file(tmp_path, [HEAD, [D, "Продажа", "Продажа", amount]]))


@pytest.mark.parametrize(
    "row",
    [
        [D, None, "Продажа", 1],
        [D, "Неизвестно", "Продажа", 1],
        [D, "Возврат", "Возврат", -5],
        ["31.02.2026", "Продажа", "Продажа", 1],
        [D, "Продажа", None, 10],
        [D, "", "Хранение", 0],
        [D, "", "Оплата", 0, "USD"],
        [D, None, "Услуга", 0, None, 1],
    ],
)
def test_missing_or_ambiguous(tmp_path, row):
    with pytest.raises(ReportError, match="row 2"):
        parse(xlsx(tmp_path, [HEAD + ["Валюта", LOYALTY[0]], row]))


@pytest.mark.parametrize("bad", ["=900-45", "#N/A", True])
def test_excel_error(tmp_path, bad):
    with pytest.raises(ReportError, match="row 2"):
        parse(xlsx(tmp_path, [HEAD, [D, "Продажа", "Продажа", bad]]))


def test_long_id(tmp_path):
    with pytest.raises(ReportError, match="nm_id"):
        parse(
            xlsx(tmp_path, [HEAD + ["Артикул WB"], [D, "Продажа", "Продажа", 2, 9876543210123456]])
        )


def test_multiple_sheets(tmp_path):
    p = xlsx(tmp_path, [HEAD, [D, "Продажа", "Продажа", 12]], True)
    with pytest.raises(ReportError, match="multiple"):
        parse(p)
    assert parse(p, sheet="Детализация").total == 12
    with pytest.raises(ReportError, match="sheet"):
        parse(p, sheet="Absent")


def test_headers(tmp_path):
    for rows, reason in [
        ([HEAD[:3]], "header"),
        ([HEAD + ["Дата продажи"]], "duplicate"),
        ([HEAD], "no operations"),
    ]:
        with pytest.raises(ReportError, match=reason):
            parse(csv_file(tmp_path, rows))


def test_explicit_total(tmp_path):
    h = HEAD + ["Итого к оплате"]
    rows = [h, [D, "Продажа", "Продажа", 25, None], ["Итого", None, None, 50, 25]]
    assert parse(csv_file(tmp_path, rows)).declared_total == 25
    with pytest.raises(ReportError, match="after total"):
        parse(csv_file(tmp_path, rows + [rows[1]]))
    rows[-1][-1] = 24
    with pytest.raises(ReportError, match="mismatch"):
        parse(csv_file(tmp_path, rows))


def test_penny_and_repeated_ids(tmp_path):
    p = csv_file(tmp_path, [HEAD + ["Srid"]] + [[D, "Продажа", "Продажа", "0,01", "001"]] * 10000)
    with localcontext() as ctx:
        ctx.prec = 3
        r = parse(p)
        assert r.total == 100 and r.group_by("srid")["001"].count == 10000
        assert r.group_by("srid")["001"].total == 100
        with pytest.raises(ReportError):
            r.group_by("not-a-field")


def test_guarded_inputs(tmp_path):
    p = csv_file(tmp_path, [HEAD, [], [D, "Продажа", "Продажа", 1]])
    assert parse(p).rows[0].source_row == 3
    with pytest.raises(ReportError, match="local file"):
        parse(tmp_path / "missing.xlsx")
    with pytest.raises(ReportError, match="delimiter"):
        parse(p, delimiter="|")
    with pytest.raises(ReportError, match="sheet"):
        parse(p, sheet="1")
    with pytest.raises(ReportError, match="xlsx or .csv"):
        parse(p.rename(tmp_path / "bad.xls"))
    bad = tmp_path / "bad.xlsx"
    bad.write_bytes(b"invalid file")
    with pytest.raises(ReportError, match="XLSX"):
        parse(bad)
    with pytest.raises(ReportError, match="CSV options"):
        parse(bad, delimiter=";")


def test_file_limits(tmp_path, monkeypatch):
    from wildberries_report_parser import parser

    p = csv_file(tmp_path, [HEAD, [D, "Продажа", "Продажа", 1]])
    monkeypatch.setattr(parser, "MAX_ROWS", 1)
    with pytest.raises(ReportError, match="too large"):
        parse(p)
    monkeypatch.setattr(parser, "MAX_COLUMNS", 2)
    with pytest.raises(ReportError, match="too many columns"):
        parse(p)
    monkeypatch.setattr(parser, "MAX_EXPANDED", 10)
    with pytest.raises(ReportError, match="archive"):
        parse(xlsx(tmp_path, [HEAD]))
    monkeypatch.setattr(parser, "MAX_BYTES", 10)
    with pytest.raises(ReportError, match="64 MiB"):
        parse(p)


def test_broken_csv(tmp_path):
    p = csv_file(tmp_path, [HEAD, [D, "Продажа", "Продажа", 1, "extra"]])
    with pytest.raises(ReportError, match="width"):
        parse(p)
    p = csv_file(tmp_path, [HEAD])
    with p.open("a", encoding="utf-8") as f:
        f.write('05.12.2026;"bad;example\n')
    with pytest.raises(ReportError, match="malformed CSV"):
        parse(p)


def test_empty_money_is_not_zero(tmp_path):
    with pytest.raises(ReportError, match="no recognized"):
        parse(csv_file(tmp_path, [HEAD, [D, "", "Неизвестно", ""]]))


def test_subtotal_is_not_a_control(tmp_path):
    with pytest.raises(ReportError, match="footer"):
        parse(csv_file(tmp_path, [HEAD, [D, "Продажа", "Продажа", 1], ["Всего", "", "", 1]]))


def test_numeric_article_date_and_accounting_parentheses(tmp_path):
    from wildberries_report_parser.values import as_date

    day = date(2026, 12, 1)
    assert as_date(day) == day
    p = xlsx(
        tmp_path, [HEAD + ["Артикул WB", "Хранение"], [day, None, "Хранение", 0, 431, "(4,50)"]]
    )
    r = parse(p)
    assert r.rows[0].nm_id == "431" and r.total == Decimal("4.50")
