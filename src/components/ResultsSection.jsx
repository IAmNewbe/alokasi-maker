import { useMemo } from "react";
import { InfoIcon } from "./icons";

// Cari warna latar baris (hex tanpa #) sesuai tab aktif
function getRowHex(tab, row, locColors, boardColors) {
  if (tab === "fiber") {
    const loc = row["LOC"];
    return loc && locColors[loc] ? locColors[loc] : "";
  }
  if (tab === "board") {
    const subrack = String(row["Subrack Name"] ?? "").trim();
    const shelf = String(row["Shelf"] ?? "").trim();
    return boardColors[`${subrack}||${shelf}`] || "";
  }
  return "";
}

function Cell({ col, value, tab, rowHex }) {
  const str = String(value ?? "");
  let cls = "px-3 py-2 whitespace-nowrap text-slate-800";

  // Di tab fiber, kolom Remarks tidak diwarnai (badge sendiri yang berwarna)
  const colored = rowHex && !(tab === "fiber" && col === "Remarks");
  const style = colored ? { backgroundColor: `#${rowHex}` } : undefined;

  if (col === "Remarks" && str.includes("DAYTIME")) {
    return (
      <td className={cls} style={style}>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-100 text-emerald-800">{str}</span>
      </td>
    );
  }
  if (col === "Remarks" && str.includes("MIGRATION")) {
    return (
      <td className={cls} style={style}>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-100 text-amber-800">{str}</span>
      </td>
    );
  }
  if (col === "<--->") {
    cls += " text-slate-500 font-mono text-center";
  } else if (col === "LOC" && rowHex) {
    cls += " font-medium text-slate-900";
  }
  return (
    <td className={cls} style={style}>
      {str}
    </td>
  );
}

export default function ResultsSection({
  stats,
  data,
  locColors,
  boardColors,
  mode,
  devMode,
  activeTab,
  onTabChange,
  search,
  onSearchChange,
}) {
  const showBoard = mode !== "fiber";
  const showFiber = mode !== "cabinet";
  const showUnmatched = devMode && mode !== "cabinet";

  let kpiGridClass = "grid grid-cols-2 sm:grid-cols-4 gap-4";
  if (mode === "cabinet") kpiGridClass = "grid grid-cols-1 sm:grid-cols-2 gap-4";
  else if (devMode && mode === "full") kpiGridClass = "grid grid-cols-2 sm:grid-cols-5 gap-4";

  const kpis = [
    { show: showBoard, label: "Board Insert", value: stats.board_count, color: "text-slate-900" },
    { show: showFiber, label: "Total Internal Fibers", value: stats.fiber_count, color: "text-indigo-600" },
    { show: showFiber, label: "Connect Daytime", value: stats.daytime_count, color: "text-emerald-600" },
    { show: showFiber, label: "Connect Migration", value: stats.migration_count, color: "text-amber-600" },
    { show: showUnmatched, label: "Unmatched Connectors", value: stats.unmatched_count, color: "text-rose-600", rose: true },
  ].filter((k) => k.show);

  const tabs = [
    { id: "board", label: "Board Insert", count: stats.board_count, show: showBoard },
    { id: "fiber", label: "Internal Fibers", count: stats.fiber_count, show: showFiber },
    { id: "unmatched", label: "Unmatched", count: stats.unmatched_count, show: showUnmatched, rose: true },
  ].filter((t) => t.show);

  const filtered = useMemo(() => {
    const rows = data[activeTab] || [];
    const q = search.toLowerCase().trim();
    if (!q) return rows;
    return rows.filter((r) => Object.values(r).some((v) => String(v).toLowerCase().includes(q)));
  }, [data, activeTab, search]);

  const cols = filtered.length ? Object.keys(filtered[0]) : [];

  function tabClass(t) {
    const active = activeTab === t.id;
    if (t.rose) {
      return active
        ? "bg-rose-600 text-white"
        : "bg-white text-rose-600 border border-rose-200 hover:bg-rose-50";
    }
    return active
      ? "bg-indigo-600 text-white"
      : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50";
  }

  return (
    <div className="space-y-6">
      {/* KPI */}
      <div className={kpiGridClass}>
        {kpis.map((k) => (
          <div
            key={k.label}
            className={`bg-white p-4 rounded-xl border shadow-sm ${k.rose ? "border-rose-200" : "border-slate-200"}`}
          >
            <div className={`text-xs font-medium ${k.rose ? "text-rose-600" : "text-slate-500"}`}>{k.label}</div>
            <div className={`text-2xl font-bold mt-1 ${k.color}`}>{k.value}</div>
          </div>
        ))}
      </div>

      {/* Tabel */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-50/60">
          <div className="flex items-center gap-2">
            {tabs.map((t) => (
              <button
                key={t.id}
                onClick={() => onTabChange(t.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${tabClass(t)}`}
              >
                {t.label} ({t.count})
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-64">
            <input
              type="text"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Cari board, slot, port, LOC..."
              className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <InfoIcon className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
          </div>
        </div>

        <div className="overflow-x-auto max-h-[480px]">
          <table className="w-full text-left border-collapse text-xs">
            {filtered.length === 0 ? (
              <tbody>
                <tr>
                  <td className="p-8 text-center text-slate-400">Tidak ada data yang cocok untuk ditampilkan.</td>
                </tr>
              </tbody>
            ) : (
              <>
                <thead className="bg-slate-100 text-slate-700 sticky top-0 z-10 border-b border-slate-200">
                  <tr>
                    {cols.map((c) => (
                      <th key={c} className="px-3 py-2.5 font-semibold whitespace-nowrap">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((row, i) => {
                    const rowHex = getRowHex(activeTab, row, locColors, boardColors);
                    return (
                      <tr key={i} className="hover:opacity-90 transition">
                        {cols.map((c) => (
                          <Cell key={c} col={c} value={row[c]} tab={activeTab} rowHex={rowHex} />
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </>
            )}
          </table>
        </div>
      </div>
    </div>
  );
}