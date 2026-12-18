import { useEffect, useState } from "react";
import Header from "./components/Header";
import FileDrop from "./components/FileDrop";
import ModeSelector from "./components/ModeSelector";
import AdvancedOptions from "./components/AdvancedOptions";
import ResultsSection from "./components/ResultsSection";
import { CabinetIcon, FiberIcon, DownloadIcon, InfoIcon, Spinner } from "./components/icons";
import { usePyodide } from "./hooks/usePyodide";

const DEFAULT_OPTIONS = {
  onlyColoredBoard: true,
  onlyColoredFiber: true,
  developerMode: false,
};

const FILE_PREFIX = {
  full: "Alokasi_Site",
  cabinet: "Board_Insert",
  fiber: "Internal_Fibers",
};

async function readVsdx(file) {
  if (!file || !file.name.toLowerCase().endsWith(".vsdx")) {
    alert("Harap pilih file berekstensi .vsdx");
    return null;
  }
  return { name: file.name, bytes: new Uint8Array(await file.arrayBuffer()) };
}

export default function App() {
  const { status, info, error, runExtraction } = usePyodide();

  const [mode, setMode] = useState("full"); // full | cabinet | fiber
  const [cabinet, setCabinet] = useState(null); // { name, bytes }
  const [fiber, setFiber] = useState(null);
  const [outputFilename, setOutputFilename] = useState("Alokasi_Site.xlsx");
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const [running, setRunning] = useState(false);
  const [log, setLog] = useState(null); // { msg, isError }
  const [results, setResults] = useState(null); // { stats, data, mode, devMode }
  const [excel, setExcel] = useState(null); // { bytes, name }
  const [activeTab, setActiveTab] = useState("board");
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (error) setLog({ msg: "Error Inisialisasi Runtime: " + error, isError: true });
  }, [error]);

  const ready = status === "ready";
  const hasInput = mode === "full" ? cabinet && fiber : mode === "cabinet" ? cabinet : fiber;
  const canRun = ready && !!hasInput && !running;

  let runLabel = "Jalankan Ekstraksi";
  if (status === "error") runLabel = "Sistem Gagal Dimuat";
  else if (status === "loading") runLabel = "Loading...";
  else if (running) runLabel = "Memproses Diagram...";

  async function handleFile(type, file) {
    const f = await readVsdx(file);
    if (!f) return;
    if (type === "cabinet") setCabinet(f);
    else setFiber(f);

    // Auto-suggest nama output dari nama file yang diunggah
    const m = f.name.match(/Diagram_(.+)\.vsdx$/i);
    if (m && m[1]) {
      const cleanSite = m[1].replace(/[^a-zA-Z0-9_-]/g, "_").replace(/^_+|_+$/g, "");
      setOutputFilename(`${FILE_PREFIX[mode]}_${cleanSite}.xlsx`);
    }
  }

  async function handleRun() {
    if (!canRun) return;

    setRunning(true);
    setExcel(null);
    setLog({ msg: "Membaca struktur XML Visio & mencocokkan koordinat...", isError: false });

    // beri kesempatan browser merender state "Memproses..." sebelum Python memblok main thread
    await new Promise((r) => setTimeout(r, 50));

    try {
      let outName = outputFilename.trim() || "Alokasi_Site.xlsx";
      if (!outName.toLowerCase().endsWith(".xlsx")) outName += ".xlsx";

      const { result, excelBytes } = runExtraction({
        mode,
        cabinetBytes: cabinet?.bytes,
        fiberBytes: fiber?.bytes,
        outName,
        options,
      });

      setExcel({ bytes: excelBytes, name: outName });
      setResults({
        stats: result.stats,
        data: {
          board: result.board_insert,
          fiber: result.internal_fibers,
          unmatched: result.unmatched,
        },
        locColors: result.loc_colors || {},
        boardColors: result.board_colors || {},
        mode, // snapshot mode & dev option saat ekstraksi dijalankan
        devMode: options.developerMode,
      });
      setActiveTab(mode === "fiber" ? "fiber" : "board");

      const parts = [];
      if (result.site_name) parts.push(`Site: ${result.site_name}`);
      if (mode !== "fiber") parts.push(`Board Insert: ${result.stats.board_count} baris`);
      if (mode !== "cabinet") parts.push(`Internal Fibers: ${result.stats.fiber_count} baris`);

      let msg = `Selesai! ${parts.join(" | ")}.`;
      if (result.logs && result.logs.length > 0) msg += "\n" + result.logs.join("\n");
      setLog({ msg, isError: false });
    } catch (err) {
      setLog({ msg: "Terjadi kesalahan saat eksekusi:\n" + err.message, isError: true });
    } finally {
      setRunning(false);
    }
  }

  function handleDownload() {
    if (!excel) return;
    const blob = new Blob([excel.bytes], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = excel.name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <Header status={status} info={info} />

      <main className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        <div
          className={`${
            ready ? "" : "opacity-50 pointer-events-none select-none"
          } transition-opacity duration-300 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5`}
        >
          {/* Mode selector */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 uppercase tracking-wider">Upload File Visio</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Pastikan Cabinet layout dan Fiber Connection tidak tertukar.
              </p>
            </div>
            <ModeSelector mode={mode} onChange={setMode} />
          </div>

          {/* Banner khusus mode Fiber */}
          {mode === "fiber" && (
            <div className="rounded-lg px-3.5 py-2.5 bg-blue-50 border border-blue-200 text-xs text-blue-800 flex items-start gap-2.5">
              <InfoIcon className="w-4 h-4 text-blue-600 mt-0.5 shrink-0" />
              <span>
                <strong>Mode Fiber Connection Saja:</strong> Tanpa file Cabinet Layout, penomoran Shelf menggunakan
                pemetaan standar otomatis (A=Shelf0, B=Shelf1, C=Shelf2). Untuk akurasi nama NE/Shelf kustom, gunakan
                mode <em>Full Alokasi</em>.
              </span>
            </div>
          )}

          {/* Dropzones */}
          <div className={mode === "full" ? "grid grid-cols-1 sm:grid-cols-2 gap-4" : "grid grid-cols-1 gap-4"}>
            {mode !== "fiber" && (
              <FileDrop
                title="Cabinet Layout Diagram"
                placeholder="Klik atau tarik file CabinetLayoutDiagram (.vsdx)"
                icon={<CabinetIcon />}
                fileName={cabinet?.name}
                onFile={(f) => handleFile("cabinet", f)}
              />
            )}
            {mode !== "cabinet" && (
              <FileDrop
                title="Fiber Connection Diagram"
                placeholder="Klik atau tarik file FiberConnectionDiagram (.vsdx)"
                icon={<FiberIcon />}
                fileName={fiber?.name}
                onFile={(f) => handleFile("fiber", f)}
              />
            )}
          </div>

          <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row items-stretch sm:items-end gap-3">
            <div className="flex-1">
              <label className="block text-xs font-medium text-slate-600 mb-1">Nama File Output Excel (.xlsx)</label>
              <input
                type="text"
                value={outputFilename}
                onChange={(e) => setOutputFilename(e.target.value)}
                className="w-full px-3.5 py-2 text-sm bg-slate-50 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
              />
            </div>
            <div className="flex items-center gap-2.5">
              <button
                onClick={handleRun}
                disabled={!canRun}
                className="flex-1 sm:flex-none px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold shadow-sm transition flex items-center justify-center gap-2"
              >
                {running && <Spinner />}
                <span>{runLabel}</span>
              </button>

              {excel && (
                <button
                  onClick={handleDownload}
                  className="px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold shadow-sm transition flex items-center justify-center gap-1.5"
                >
                  <DownloadIcon />
                  <span>Download Excel</span>
                </button>
              )}
            </div>
          </div>

          <AdvancedOptions
            open={advancedOpen}
            onToggle={() => setAdvancedOpen((v) => !v)}
            options={options}
            onChange={(key, val) => setOptions((o) => ({ ...o, [key]: val }))}
          />

          {log && (
            <div
              className={`rounded-lg p-3 text-xs font-mono overflow-x-auto whitespace-pre-wrap ${
                log.isError
                  ? "bg-rose-950 text-rose-200 border border-rose-800"
                  : "bg-slate-900 text-emerald-300"
              }`}
            >
              {log.msg}
            </div>
          )}
        </div>

                {results && (
          <ResultsSection
            stats={results.stats}
            data={results.data}
            locColors={results.locColors}
            boardColors={results.boardColors}
            mode={results.mode}
            devMode={results.devMode}
            activeTab={activeTab}
            onTabChange={setActiveTab}
            search={search}
            onSearchChange={setSearch}
          />
        )}
      </main>
    </>
  );
}