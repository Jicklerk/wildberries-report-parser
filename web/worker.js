import { loadPyodide } from "./runtime/pyodide.mjs";

async function init() {
  const [py, archive] = await Promise.all([
    loadPyodide({indexURL: new URL("./runtime/", self.location.href).href}),
    fetch("./parser.zip").then(res => {
      if (!res.ok) throw Error("runtime");
      return res.arrayBuffer();
    }),
  ]);
  py.unpackArchive(archive, "zip", {extractDir: "/home/pyodide"});
  py.runPython("import bridge");
  return py;
}

let python;
self.onmessage = async ({ data }) => {
  try {
    python ??= init();
    const py = await python;
    if (data.buffer) {
      const path = data.xlsx ? "input.xlsx" : "input.csv";
      py.FS.writeFile(path, new Uint8Array(data.buffer));
      py.globals.set("filename", path);
      py.globals.set("sheet_name", data.sheet);
      const summary = JSON.parse(py.runPython("bridge.load(filename, sheet_name)"));
      if (summary.error) return self.postMessage(summary);
      self.postMessage({summary});
    }
    py.globals.set("field_name", data.field);
    self.postMessage({table: JSON.parse(py.runPython("bridge.group(field_name)"))});
  } catch {
    self.postMessage({error: "runtime"});
  }
};
