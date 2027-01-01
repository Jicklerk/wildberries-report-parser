"""Build a self-contained GitHub Pages artifact. No remote scripts at runtime."""

import argparse
import importlib.metadata as metadata
import json
import runpy
import shutil
import zipfile
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from bridge import read_local, summary, table

from wildberries_report_parser.model import GROUP_FIELDS

HERE = Path(__file__).resolve().parent


def demo(path: Path):
    make_demo = runpy.run_path(str(HERE.parent / "examples" / "make_demo.py"))["make_demo"]
    with TemporaryDirectory() as folder:
        example = Path(folder) / "example.xlsx"
        make_demo(example)
        shutil.copyfile(example, path)
    report = read_local(str(path))
    assert report.total == Decimal("3939.00")
    return {"summary": summary(report), **{key: table(report, key) for key in GROUP_FIELDS}}


def build(runtime: Path, target: Path):
    target.mkdir(parents=True, exist_ok=True)
    for f in ("index.html", "style.css", "app.js", "worker.js", "icon.svg"):
        shutil.copyfile(HERE / f, target / f)
    runtime_dir = target / "runtime"
    runtime_dir.mkdir(exist_ok=True)
    for f in (
        "pyodide.mjs",
        "pyodide.asm.mjs",
        "pyodide.asm.wasm",
        "python_stdlib.zip",
        "pyodide-lock.json",
    ):
        shutil.copyfile(runtime / f, runtime_dir / f)
    notices = [
        "Pyodide 314.0.8 (MPL-2.0). Source and license at https://github.com/pyodide/pyodide/tree/314.0.8",
        "CPython source and license at https://github.com/python/cpython/tree/3.14",
        (HERE.parent / "LICENSE").read_text(encoding="utf-8"),
    ]
    with zipfile.ZipFile(target / "parser.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for package in ("openpyxl", "et_xmlfile", "defusedxml"):
            dist = metadata.distribution(package)
            for entry in dist.files or ():
                if entry.parts[0] == package and entry.suffix == ".py":
                    z.write(entry.locate(), str(entry))
                if entry.name.upper().startswith(("LICENSE", "LICENCE")):
                    notices.append(package + " " + dist.version + "\n" + entry.read_text())
        for path in sorted((HERE.parent / "src/wildberries_report_parser").glob("*.py")):
            z.write(path, "wildberries_report_parser/" + path.name)
        z.write(HERE / "bridge.py", "bridge.py")
    (target / "licenses.txt").write_text("\n\n".join(notices), encoding="utf-8")
    data = demo(target / "example.xlsx")
    (target / "demo.js").write_text(
        "const example = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8"
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("runtime", type=Path)
    args.add_argument("target", type=Path)
    options = args.parse_args()
    build(options.runtime, options.target)
