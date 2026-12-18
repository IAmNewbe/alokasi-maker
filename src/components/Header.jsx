const BADGE = {
  loading: {
    box: "bg-amber-50 text-amber-700 border-amber-200 cursor-help",
    dot: "bg-amber-500 animate-ping",
  },
  ready: {
    box: "bg-emerald-50 text-emerald-700 border-emerald-200 cursor-help",
    dot: "bg-emerald-500",
  },
  error: {
    box: "bg-rose-50 text-rose-700 border-rose-200",
    dot: "bg-rose-500",
  },
};

export default function Header({ status, info }) {
  const b = BADGE[status];
  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold shadow-sm">
            VX
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900 leading-tight">Site Allocation Extractor</h1>
            <p className="text-xs text-slate-500">Developed by XLS DWDM Engineer Team</p>
          </div>
        </div>

        <div
          title={info.title}
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border transition-all ${b.box}`}
        >
          <span className={`w-2 h-2 rounded-full ${b.dot}`} />
          <div className="flex flex-col sm:flex-row sm:items-center sm:gap-1.5">
            <span className="font-semibold">{info.text}</span>
            {info.subText && <span className="text-[11px] opacity-80 hidden md:inline">{info.subText}</span>}
          </div>
        </div>
      </div>
    </header>
  );
}