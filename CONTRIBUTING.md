# Contributing

Bug reports in Russian or English are welcome. Please include the package version,
Python version, exact error, header row and a **fictional** row that reproduces it.
Do not attach real seller exports, order IDs, customer data, credentials or screenshots
of a seller account. Replace sensitive column values before posting.

For a new header or operation type, include a small regression test that checks the
original sign and the resulting category. Keep the parser offline. Preserve unknown
operations even if their category cannot be inferred.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q --cov=wildberries_report_parser --cov-report=term-missing
ruff check .
ruff format --check .
python -m build
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

## По-русски

Укажите версию Python и пакета, текст ошибки, названия столбцов и вымышленную
строку, на которой ошибка повторяется. Не прикладывайте выгрузку из кабинета.
Если предлагаете новый вариант заголовка или тип операции, добавьте тест с
проверкой знака суммы и категории. Команды для проверки приведены выше.

## Browser development

The browser uses the same Python package as the CLI. Build from the repository
root with the virtual environment active after the editable install above.

```sh
npm install --no-save --ignore-scripts pyodide@314.0.8 playwright-core@1.66.1
python web/build_site.py node_modules/pyodide _site
python -m http.server 8011 --bind 127.0.0.1 --directory _site
```

Open [the local site](http://127.0.0.1:8011/) or run `node web/smoke.mjs` from
a second terminal. Set `CHROME_BIN` to the Chrome executable if it is outside
`/usr/bin/google-chrome`. Keep the demo synthetic. Only the generated static
site is deployed. The build copies the runtime, selected Python modules and
their license notices. Never put user files in the site directory.
