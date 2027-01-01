# Wildberries Report Parser

[![Tests](https://github.com/Jicklerk/wildberries-report-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Jicklerk/wildberries-report-parser/actions/workflows/tests.yml)
[Проверить отчёт](https://jicklerk.github.io/wildberries-report-parser/) · [По-русски](README.ru.md) · [Column guide](docs/format.md)

Read the **weekly sales report detail** from WB Partners in Python, the terminal or a
browser. The parser converts Russian XLSX and CSV files into signed RUB entries
and shows how sales, returns and service charges affect the total. No seller API
credentials are required.

## Try the example

[Open the browser tool](https://jicklerk.github.io/wildberries-report-parser/) and
group by seller article. A returned item still has two delivery charges. Unassigned
costs appear separately so the product subtotals reconcile with the file.

| Fictional example | Credits, RUB | Debits, RUB | Net, RUB |
| --- | ---: | ---: | ---: |
| TEA-01 | 4,600.00 | −240.00 | 4,360.00 |
| CUP-02 | 2,100.00 | −2,251.00 | −151.00 |
| Unassigned | 30.00 | −300.00 | −270.00 |
| **Total** | **6,730.00** | **−2,791.00** | **3,939.00** |

The browser downloads the Python runtime from GitHub Pages on first use.
A Web Worker processes reports in memory. There is no report upload or analytics
beacon. The browser accepts files up to 12 MiB and 80,000 rows. Use the CLI
for larger reports or if you need to run offline.

## Install and run

Use Python 3.10+ in a virtual environment. Clone the repository to generate
the example workbook locally.

```sh
git clone https://github.com/Jicklerk/wildberries-report-parser.git
cd wildberries-report-parser
python -m pip install .
python examples/make_demo.py
wb-report demo.xlsx --expect=3939.00
wb-report demo.xlsx --group-by article --format csv -o products.csv
wb-report demo.xlsx --format json -o entries.json
```

To install the tagged package directly, run
`python -m pip install "git+https://github.com/Jicklerk/wildberries-report-parser.git@v0.1.0"`.
A Python wheel is also available under [Releases](https://github.com/Jicklerk/wildberries-report-parser/releases).

## Python

```python
from decimal import Decimal
from wildberries_report_parser import parse, write_report

report = parse("demo.xlsx")
assert report.total == Decimal("3939.00")
print(report.source_rows, len(report.rows))  # 11 source rows, 14 entries
print(report.missing_fields)
for article, balance in report.group_by("article").items():
    print(article or "Unassigned", balance.credits, balance.debits, balance.total)

with open("by_day.csv", "x", encoding="utf-8-sig", newline="") as output:
    write_report(report, "csv", output, group_by="date")
```

## What gets checked

- Group by `category`, `date`, `article`, `nm_id`, `srid`, `operation`, `brand` or `warehouse`.
  Ungrouped entries carry the original one-based row number.
- The transfer column already reflects marketplace remuneration. Fees are not
  subtracted again from the retail price. Each recognized charge gets its own entry.
- The default JSON summary lists missing amount columns. An absent optional field,
  a changed header or an unsupported charge can affect the result. Check the total
  against the corresponding weekly report. This is a reconciliation tool, not a profit
  calculation or a bank statement.
- A malformed row or a mismatch with a supplied control total raises `ReportError`.
  The CLI exits with code 2 and refuses to overwrite an output file.

Version 0.1.0 was tested on fictional workbooks and CSV fixtures. Real exports
may vary. [Report compatibility](https://github.com/Jicklerk/wildberries-report-parser/issues/new?template=compatibility.yml)
without attaching any seller data.

Independent project, unaffiliated with Wildberries. Shared reader, export and browser
infrastructure adapted from [Ozon Report Parser](https://github.com/Jicklerk/ozon-report-parser/tree/v0.2.0)
under MIT. [License](LICENSE) · [Contributing](CONTRIBUTING.md)
