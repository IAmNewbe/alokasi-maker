import { useEffect, useState } from "react";
import Header from "./components/Header";
import FileDrop from "./components/FileDrop";
import AdvancedOptions from "./components/AdvancedOptions";
import ResultsSection from "./components/ResultsSection";
import { CabinetIcon, FiberIcon, LockIcon, DownloadIcon, Spinner } from "./components/icons";
import { usePyodide } from "./hooks/usePyodide";

const DEFAULT_OPTIONS = {
  onlyColoredBoard: true,
  onlyColoredFiber: false,
  stripTm: true,
  zeroPad: true,
  sameBoardLoop: true,
  dedupWss: true,
};

async function readVsdx(file) {
  if (!file || !file.name.toLowerCase().endsWith(".vsdx")) {
    alert("Harap pilih file berekstensi .vsdx");
    return null;
  }
  return { name: file.name, bytes: new Uint8Array(await file.arrayBuffer()) };
}

export default function App() {
  const { status, statusText, error, runExtraction } = usePyodide();

  const [cabinet, setCabinet] = useState(null); // { name, bytes }
  const [fiber, setFiber] = useState(null);
  const [outputFilename, setOutputFilename] = useState("Alokasi_Site.xlsx");
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const [running, setRunning] = useState(false);
  const [log, setLog] = useState(null); // { msg, isError }
  const [results, setResults] = useState(null); // { stats, data }
  const [excel, setExcel] = useState(null); // { bytes, name }
  const [activeTab, setActiveTab] = useState("board");
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (error) setLog({ msg: "Error Inisialisasi: " + error, isError: true });
  }, [error]);

  const canRun = status === "ready" && cabinet && fiber && !running;

  async function handleCabinet(file) {
    const f = await readVsdx(file);
    if (!f) return;
    setCabinet(f);
    const m = f.name.match(/Diagram_(.+)\.vsdx$/i);
    if (m && m[1]) {
      const cleanSite = m[1].replace(/[^a-zA-Z0-9_-]/g, "_").replace(/^_+|_+$/g, "");
      setOutputFilename(`Alokasi_Site_${cleanSite}.xlsx`);
    }
  }

  async function handleFiber(file) {
    const f = await readVsdx(file);
    if (f) setFiber(f);
  }

  async function handleRun() {
    if (!canRun) return;

    setRunning(true);
    setExcel(null);
    setLog({ msg: "Membaca struktur XML Visio & mencocokkan koordinat port...", isError: false });

    // beri kesempatan browser merender state "Memproses..." sebelum Python memblok main thread
    await new Promise((r) => setTimeout(r, 50));

    try {
      let outName = outputFilename.trim() || "Alokasi_Site.xlsx";
      if (!outName.toLowerCase().endsWith(".xlsx")) outName += ".xlsx";

      const { result, excelBytes } = runExtraction({
        cabinetBytes: cabinet.bytes,
        fiberBytes: fiber.bytes,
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
      });

      let msg = `Selesai! Site: ${result.site_name || "-"} | Board Insert: ${result.stats.board_count} baris | Internal Fibers: ${result.stats.fiber_count} baris.`;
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
      <Header status={status} statusText={statusText} />

      <main className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 uppercase tracking-wider">
                Unggah File Diagram Visio (.vsdx)
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Seluruh proses berjalan 100% di browser lokal—dokumen internal tidak dikirim ke server.
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-md self-start sm:self-auto">
              <LockIcon />
              Local Offline Mode
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <FileDrop
              title="1. Cabinet Layout Diagram"
              placeholder="Klik atau tarik file CabinetLayoutDiagram (.vsdx)"
              icon={<CabinetIcon />}
              fileName={cabinet?.name}
              onFile={handleCabinet}
            />
            <FileDrop
              title="2. Fiber Connection Diagram"
              placeholder="Klik atau tarik file FiberConnectionDiagram (.vsdx)"
              icon={<FiberIcon />}
              fileName={fiber?.name}
              onFile={handleFiber}
            />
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
                <span>{running ? "Memproses Diagram..." : "Jalankan Ekstraksi"}</span>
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
