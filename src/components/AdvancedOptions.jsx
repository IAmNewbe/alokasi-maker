import { ChevronIcon } from "./icons";

export default function AdvancedOptions({ open, onToggle, options, onChange }) {
  return (
    <div className="pt-1">
      <button
        type="button"
        onClick={onToggle}
        className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-indigo-600 transition focus:outline-none"
      >
        <ChevronIcon className={`w-4 h-4 transition-transform duration-200 ${open ? "rotate-90" : ""}`} />
        <span>Pengaturan Lanjutan (Advanced Filter)</span>
      </button>

      {open && (
        <div className="mt-3 p-4 rounded-xl bg-slate-50 border border-slate-200/80">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
            {/* Opsi 1: Hanya Board Baru */}
            <label className="flex items-start justify-between gap-3 p-3 bg-white rounded-lg border border-slate-200/80 hover:border-indigo-300 cursor-pointer">
              <div>
                <div className="text-xs font-semibold text-slate-800">Hanya Board Baru</div>
                <div className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  Hanya memasukkan perangkat board baru yang akan dipasang
                </div>
              </div>
              <input
                type="checkbox"
                checked={options.onlyColoredBoard}
                onChange={(e) => onChange("onlyColoredBoard", e.target.checked)}
                className="mt-0.5 w-4 h-4 text-indigo-600 rounded border-slate-300 focus:ring-indigo-500 shrink-0"
              />
            </label>

            {/* Opsi 2: Hanya Koneksi Board Baru */}
            <label className="flex items-start justify-between gap-3 p-3 bg-white rounded-lg border border-slate-200/80 hover:border-indigo-300 cursor-pointer">
              <div>
                <div className="text-xs font-semibold text-slate-800">Hanya Koneksi Board Baru</div>
                <div className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  Hanya menampilkan koneksi dari / ke board baru (atau konektor berwarna)
                </div>
              </div>
              <input
                type="checkbox"
                checked={options.onlyColoredFiber}
                onChange={(e) => onChange("onlyColoredFiber", e.target.checked)}
                className="mt-0.5 w-4 h-4 text-indigo-600 rounded border-slate-300 focus:ring-indigo-500 shrink-0"
              />
            </label>

            {/* Opsi 3: Developer Option */}
            <label className="flex items-start justify-between gap-3 p-3 bg-white rounded-lg border border-slate-200/80 hover:border-amber-400 cursor-pointer">
              <div>
                <div className="text-xs font-semibold text-slate-800 flex items-center gap-1.5">
                  <span>Developer Option</span>
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-600">
                    Debug
                  </span>
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  Untuk keperluan debugging dan development
                </div>
              </div>
              <input
                type="checkbox"
                checked={options.developerMode}
                onChange={(e) => onChange("developerMode", e.target.checked)}
                className="mt-0.5 w-4 h-4 text-indigo-600 rounded border-slate-300 focus:ring-indigo-500 shrink-0"
              />
            </label>
          </div>
        </div>
      )}
    </div>
  );
}