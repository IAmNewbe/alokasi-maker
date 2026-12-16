import { useCallback, useEffect, useRef, useState } from "react";
import pyCode from "../python/extract.py?raw";

// Singleton supaya tidak load dua kali (React StrictMode menjalankan effect 2x di dev)
let pyodidePromise = null;

function initPyodide(onProgress) {
  if (!pyodidePromise) {
    pyodidePromise = (async () => {
      const pyodide = await window.loadPyodide();
      onProgress("Menginstal pandas, openpyxl & vsdx...");
      await pyodide.loadPackage(["pandas", "micropip"]);
      const micropip = pyodide.pyimport("micropip");
      await micropip.install(["openpyxl", "vsdx"]);
      await pyodide.runPythonAsync(pyCode.replace(/^\uFEFF/, ""));
      return pyodide;
    })().catch((err) => {
      pyodidePromise = null;
      throw err;
    });
  }
  return pyodidePromise;
}

export function usePyodide() {
  const pyodideRef = useRef(null);
  const [status, setStatus] = useState("loading"); // loading | ready | error
  const [statusText, setStatusText] = useState("Memuat Engine Python & Library...");
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    initPyodide((txt) => !cancelled && setStatusText(txt))
      .then((pyodide) => {
        if (cancelled) return;
        pyodideRef.current = pyodide;
        setStatus("ready");
        setStatusText("Runtime Python Siap (Lokal)");
      })
      .catch((err) => {
        if (cancelled) return;
        setStatus("error");
        setStatusText("Gagal Memuat Runtime");
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const runExtraction = useCallback(({ cabinetBytes, fiberBytes, outName, options }) => {
    const pyodide = pyodideRef.current;
    const cabFile = "input_cabinet.vsdx";
    const fibFile = "input_fiber.vsdx";

    pyodide.FS.writeFile(cabFile, cabinetBytes);
    pyodide.FS.writeFile(fibFile, fiberBytes);

    const runFunc = pyodide.globals.get("run_extraction");
    try {
      const resJsonStr = runFunc(
        cabFile,
        fibFile,
        outName,
        options.stripTm,
        options.zeroPad,
        options.onlyColoredBoard,
        options.onlyColoredFiber,
        options.sameBoardLoop,
        options.dedupWss
      );
      const result = JSON.parse(resJsonStr);
      const excelBytes = pyodide.FS.readFile(outName);
      return { result, excelBytes };
    } finally {
      runFunc.destroy?.();
    }
  }, []);

  return { status, statusText, error, runExtraction };
}
