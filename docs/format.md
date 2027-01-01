# Как проверить расчёт / Column guide

Программа читает **детализацию** из WB Partners. В первой версии поддерживается
одна рублёвая таблица с заголовками в одной из первых 30 строк. Порядок
столбцов, регистр, переносы строк и различие е/ё не влияют на поиск.
Когда подходит несколько листов, передайте точное название через `--sheet`.

## Правила расчёта

Обязательны четыре столбца. Используются дата продажи, тип документа,
обоснование для оплаты и сумма к перечислению продавцу за реализованный товар.
[Полный список вариантов заголовков](../src/wildberries_report_parser/ledger.py)
определён в модуле `ledger`.

| Поле | Правило |
| --- | --- |
| `transfer` | Перечисление по документу продажи увеличивает сумму, по возврату уменьшает. Значение должно быть неотрицательным. |
| `delivery`, `storage`, `acceptance` | Стоимость доставки, хранения и приёмки вычитается. |
| `deduction`, `penalty`, `adjustment` | Вычитаются удержания, штрафы и корректировка вознаграждения. Отрицательное удержание даёт зачисление. |
| `payout_fee` | Комиссия за досрочный вывод учитывается как отдельный расход. |
| `loyalty_fee`, `cashback` | Списания за участие в программе лояльности и баллы вычитаются при продаже и возвращаются при возврате. |
| `compensation` | Компенсация скидки прибавляется с исходным знаком. |

Это правила версии 0.1.0. Сверьте нестандартные корректировки, в том числе
плату за вывод и выплаты по программе лояльности, с конкретным отчётом WB.
Если выгрузка использует другую систему знаков или содержит дополнительные
услуги, результат может отличаться.

Обычная комиссия, эквайринг, розничная стоимость, НДС и количество не прибавляются
к перечислению и не вычитаются повторно. Итог не умножается на количество.
Для логистики и хранения тип документа может быть пустым. Для ненулевого
перечисления и списаний за баллы нужен тип документа. Значение с отрицательным
знаком в этих полях останавливает разбор, чтобы не инвертировать знак дважды.

## Сверка и точность

Одна строка исходника может дать несколько операций. Например, сумма к перечислению
900 ₽ и логистика 50 ₽ дают две записи с общим полем `source_row` и итогом 850 ₽.
Строка с явно указанными нулями остаётся как `no_amount`. Одинаковые Srid не
объединяются до группировки. Пустой артикул остаётся отдельной группой.

Учитываются только [описанные поля](../src/wildberries_report_parser/ledger.py).
Программа не угадывает назначение нового столбца. Отсутствующие денежные поля
видны в `report.missing_fields` и сводке CLI. При выборе JSON или CSV команда
пишет предупреждение в stderr. В таблице могут быть нулевые операции, для
которых сумма отражена только в неподдерживаемом поле. Проверьте их вручную.

Если есть строка «Итого», контрольная сумма должна быть в отдельном столбце
«Итого к оплате». Такая строка добавлена в демонстрационную книгу для проверки.
При её отсутствии передайте известную сумму через `--expect` либо введите её
на странице. Сумма к перечислению по товарам сама по себе не является итогом
с учётом логистики и прочих расходов.

## Input and output

- Russian RUB detail exports only. XLSX or UTF-8 CSV with optional BOM. Specify
  `--encoding cp1251` for legacy CSV. The browser also retries CP1251 after a
  UTF-8 decoding error. Supported delimiters are tab, comma and semicolon.
- Dates accept native Excel dates, `DD.MM.YYYY` and `YYYY-MM-DD`, optionally with
  a space and time. Text amounts accept a decimal comma or point, grouped spaces
  and accounting parentheses. Up to six decimal places are retained. No business
  rounding or tolerance is applied.
- Keep identifiers with leading zeros and long numbers in text cells. Numeric
  Excel display formatting cannot restore lost digits. Formula cells and Excel
  errors in recognized data columns are rejected. Use trusted files.
- Up to 256 columns, 4,096 ZIP entries and 256 MiB expanded XLSX. Browser limit
  for expanded workbooks is 96 MiB. Parsed entries remain in memory.
- `report.source_rows` counts data rows. `report.rows` contains signed entries,
  so `Balance.count` counts entries. Credits are positive and debits are negative.
  JSON amounts are decimal strings and dates use ISO format. CSV uses semicolons
  and a decimal point. File output has a UTF-8 BOM for CSV. Formula-like text
  starts with a protective apostrophe in CSV. Use JSON for unchanged text.
- CLI file output uses a temporary file and a hard link. Choose a local filesystem
  that supports hard links.

## Материалы WB Partners

Названия и назначение столбцов можно сверить с [описанием детализации](https://seller.wildberries.ru/instructions/ru/ru/material/how-to-read-fimancial-reports-detalization).
Порядок сверки итоговой суммы описан в [инструкции по еженедельному отчёту](https://seller.wildberries.ru/instructions/ru/ru/material/how-to-read-general-financial-report).
Демонстрационный набор вымышлен.
