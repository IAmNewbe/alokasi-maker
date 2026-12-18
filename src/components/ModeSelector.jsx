const MODES = [
  { id: "full", label: "Full Alokasi" },
  { id: "cabinet", label: "Board Insert" },
  { id: "fiber", label: "Fiber Connection" },
];

export default function ModeSelector({ mode, onChange }) {
  return (
    <div className="inline-flex p-1 rounded-xl bg-slate-100 border border-slate-200/80 self-start sm:self-auto">
      {MODES.map((m) => (
        <button
          key={m.id}
          type="button"
          onClick={() => onChange(m.id)}
          className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
            mode === m.id
              ? "bg-white text-indigo-600 shadow-sm"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          {m.label}
        </button>
      ))}
    </div>
  );
}