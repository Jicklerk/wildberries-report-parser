"""Create fictional WB weekly detail, including one explicit control total."""

import argparse
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def make_demo(path: Path):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Детализация"
    ws.append(["Условный пример • все данные вымышлены"])
    ws.append(
        [
            "Дата продажи",
            "Тип документа",
            "Обоснование для оплаты",
            "Артикул поставщика",
            "Артикул WB",
            "Srid",
            "Бренд",
            "Склад",
            "К перечислению продавцу за реализованный товар",
            "Услуги по доставке товара покупателю",
            "Хранение",
            "Удержания",
            "Общая сумма штрафов",
            "Операции при приёмке",
            "Корректировка вознаграждения Вайлдберриз (ВВ)",
            "Разовое изменение срока перечисления денежных средств",
            "Стоимость участия в программе лояльности",
            "Сумма, удержанная за начисленные баллы программы лояльности",
            "Компенсация скидки по программе лояльности",
            "Итого к оплате",
        ]
    )
    tea = ["TEA-01", "0001", "DEMO-A", "Чайная", "Склад А"]
    cup = ["CUP-02", "0002", "DEMO-B", "Керамика", "Склад Б"]
    empty = [""] * 5

    def row(day, doc, reason, product, *amounts):
        ws.append([date(2026, 12, day), doc, reason, *product, *amounts])

    row(1, "Продажа", "Продажа", tea, 4500, 0, 0, 0, 0, 0, 0, 0, 20, 80, 100)
    row(1, "", "Логистика", tea, 0, 140)
    row(2, "Продажа", "Продажа", cup, 2100)
    row(2, "", "Логистика", cup, 0, 95.50)
    row(3, "Возврат", "Возврат", cup, 2100)
    row(3, "", "Логистика", cup, 0, 55.50)
    row(4, "", "Хранение", empty, 0, 0, 80)
    row(4, "", "Удержания", empty, 0, 0, 0, 180)
    row(5, "", "Удержания", empty, 0, 0, 0, -30)
    row(5, "", "Операции при приёмке", empty, 0, 0, 0, 0, 0, 25)
    row(6, "", "Штраф", empty, 0, 0, 0, 0, 15)
    ws.append(["Итого", *[None] * 18, 3939])
    ws.freeze_panes = "D3"
    for c in ws[2]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="51286A")
        ws.column_dimensions[get_column_letter(c.column)].width = max(16, len(c.value) + 5)
    with path.open("xb") as stream:
        workbook.save(stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path, default=Path("demo.xlsx"))
    make_demo(parser.parse_args().path)
