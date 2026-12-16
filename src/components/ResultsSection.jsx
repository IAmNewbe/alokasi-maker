import { useMemo } from "react";
import { SearchIcon } from "./icons";

const TABS = [
  { id: "board", label: "Board Insert", countKey: "board_count" },
  { id: "fiber", label: "Internal Fibers", countKey: "fiber_count" },
  { id: "unmatched", label: "Unmatched", countKey: "unmatched_count" },
];

const KPIS = [
  { label: "Board Insert", key: "board_count", color: "text-slate-900" },
  { label: "Total Internal Fibers", key: "fiber_count", color: "text-indigo-600" },
  { label: "Connect Daytime", key: "daytime_count", color: "text-emerald-600" },
  { label: "Connect Migration", key: "migration_count", color: "text-amber-600" },
  { label: "Unmatched Connectors", key: "unmatched_count", color: "text-rose-600", wide: true },
];

function Cell({ col, value }) {
  const val = value ?? "";
  const str = String(val);
  let cls = "px-3 py-2 whitespace-nowrap text-slate-700";

  if (col === "Remarks" && str.includes("DAYTIME")) {
    return (
      <td className={cls}>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-100 text-emerald-800">{str}</span>
      </td>
    );
  }
  if (col === "Remarks" && str.includes("MIGRATION")) {
    return (
      <td className={cls}>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-100 text-amber-800">{str}</span>
      </td>
    );
  }
  if (col === "<--->") cls += " text-slate-400 font-mono text-center";
  return <td className={cls}>{str}</td>;
}

export default function ResultsSection({ stats, data, activeTab, onTabChange, search, onSearchChange }) {
  const filtered = useMemo(() => {
    const rows = data[activeTab] || [];
    const q = search.toLowerCase().trim();
    if (!q) return rows;
    return rows.filter((r) => Object.values(r).some((v) => String(v).toLowerCase().includes(q)));
  }, [data, activeTab, search]);

  const cols = filtered.length ? Object.keys(filtered[0]) : [];

  return (
    <div className="space-y-6">
      {/* KPI */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        {KPIS.map((k) => (
          <div
            key={k.key}
            className={`bg-white p-4 rounded-xl border border-slate-200 shadow-sm ${
              k.wide ? "col-span-2 sm:col-span-1" : ""
            }`}
          >
            <div className="text-xs font-medium text-slate-500">{k.label}</div>
            <div className={`text-2xl font-bold mt-1 ${k.color}`}>{stats[k.key]}</div>
          </div>
        ))}
      </div>

      {/* Tabel */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-50/60">
          <div className="flex items-center gap-2">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => onTabChange(t.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  activeTab === t.id
                    ? "bg-indigo-600 text-white"
                    : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                }`}
              >
                {t.label} ({stats[t.countKey]})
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
            <SearchIcon className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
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
                  {filtered.map((row, i) => (
                    <tr key={i} className="hover:bg-slate-50/80 transition">
                      {cols.map((c) => (
                        <Cell key={c} col={c} value={row[c]} />
                      ))}
                    </tr>
                  ))}
                </tbody>
              </>
            )}
          </table>
        </div>
      </div>
    </div>
  );
}
