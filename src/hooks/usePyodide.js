import { useCallback, useEffect, useRef, useState } from "react";
import pyCode from "../python/extract.py?raw";

// Singleton supaya Pyodide tidak dimuat dua kali (React StrictMode menjalankan effect 2x di dev)
let pyodidePromise = null;
let stage = "loading"; // loading | installing
let stageListener = null;

function setStageGlobal(next) {
  stage = next;
  stageListener?.(next);
}

function initPyodide() {
  if (!pyodidePromise) {
    pyodidePromise = (async () => {
      const pyodide = await window.loadPyodide();
      setStageGlobal("installing");
      await pyodide.loadPackage(["pandas", "micropip"]);
      const micropip = pyodide.pyimport("micropip");
      await micropip.install(["openpyxl", "vsdx"]);
      await pyodide.runPythonAsync(pyCode.replace(/^\uFEFF/, ""));
      return pyodide;
    })().catch((err) => {
      pyodidePromise = null;
      stage = "loading";
      throw err;
    });
  }
  return pyodidePromise;
}

const INFO = {
  loading: {
    text: "Memuat Sistem...",
    subText: "(Inisialisasi Python Engine)",
    title: "Engine: Pyodide WebAssembly (Lokal)",
  },
  installing: {
    text: "Memuat Sistem...",
    subText: "(Menginstal pandas, openpyxl & vsdx)",
    title: "Sedang menginstal paket Python: pandas, openpyxl, vsdx di memori lokal",
  },
  ready: {
    text: "Sistem Siap Digunakan",
    subText: "• Python Wasm (Lokal)",
    title: "Runtime Python (Pyodide) siap. Paket terpasang: pandas, openpyxl, vsdx. 100% berjalan lokal.",
  },
  error: {
    text: "Gagal Memuat Sistem",
    subText: "",
    title: "Engine: Pyodide WebAssembly (Lokal)",
  },
};

export function usePyodide() {
  const pyodideRef = useRef(null);
  const [status, setStatus] = useState("loading"); // loading | ready | error
  const [curStage, setCurStage] = useState(stage);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setCurStage(stage);
    stageListener = (s) => !cancelled && setCurStage(s);

    initPyodide()
      .then((pyodide) => {
        if (cancelled) return;
        pyodideRef.current = pyodide;
        setStatus("ready");
      })
      .catch((err) => {
        if (cancelled) return;
        setStatus("error");
        setError(err.message);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const info = status === "loading" ? INFO[curStage] : INFO[status];

  const runExtraction = useCallback(({ mode, cabinetBytes, fiberBytes, outName, options }) => {
    const pyodide = pyodideRef.current;
    const cabFile = cabinetBytes ? "input_cabinet.vsdx" : "";
    const fibFile = fiberBytes ? "input_fiber.vsdx" : "";

    if (cabinetBytes) pyodide.FS.writeFile(cabFile, cabinetBytes);
    if (fiberBytes) pyodide.FS.writeFile(fibFile, fiberBytes);

    const runFunc = pyodide.globals.get("run_extraction");
    try {
      const resJsonStr = runFunc(
        mode,
        cabFile,
        fibFile,
        outName,
        options.onlyColoredBoard,
        options.onlyColoredFiber,
        options.developerMode
      );
      const result = JSON.parse(resJsonStr);
      const excelBytes = pyodide.FS.readFile(outName);
      return { result, excelBytes };
    } finally {
      runFunc.destroy?.();
    }
  }, []);

  return { status, info, error, runExtraction };
}