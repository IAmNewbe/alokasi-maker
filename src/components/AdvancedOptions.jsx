import { ChevronIcon } from "./icons";

const OPTION_LIST = [
  {
    key: "onlyColoredBoard",
    title: "Hanya Board Baru (Berwarna)",
    desc: "Hanya memasukkan board yang diberi warna di Cabinet Layout (mengabaikan board existing berwarna hitam).",
  },
  {
    key: "onlyColoredFiber",
    title: "Hanya Fiber Board Baru",
    desc: "Menyaring tarikan patchcord agar hanya menampilkan koneksi yang terhubung ke minimal satu board baru.",
  },
  {
    key: "stripTm",
    title: "Hapus Suffix Info TM1/TM2",
    desc: "Membersihkan teks tambahan TM1/TM2 pada nama board agar sesuai dengan penamaan standar material.",
  },
  {
    key: "zeroPad",
    title: "Zero-Pad Nomor Slot (01, 02)",
    desc: "Menambahkan angka 0 di depan nomor slot satuan (misal slot 1 menjadi 01) agar urutan di Excel tetap rapi.",
  },
  {
    key: "sameBoardLoop",
    title: "Sertakan Jumper Board Sama (Loop)",
    desc: "Tetap mencatat tarikan patchcord internal yang pangkal dan ujungnya berada pada satu board yang sama.",
  },
  {
    key: "dedupWss",
    title: "Deduplikasi WSS Working/Protection",
    desc: "Mencegah duplikasi baris koneksi WSS (WSMD) yang sama pada halaman Working dan Protection di arah yang sama.",
  },
];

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
          <p className="text-[11px] text-slate-500 mb-3">
            Pengaturan standar sudah disesuaikan untuk ekstraksi alokasi instalasi baru. Ubah opsi di bawah ini hanya
            jika dibutuhkan kasus khusus:
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
            {OPTION_LIST.map((opt) => (
              <label
                key={opt.key}
                className="flex items-start justify-between gap-3 p-2.5 bg-white rounded-lg border border-slate-200/70 hover:border-indigo-300 cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold text-slate-800">{opt.title}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5 leading-snug">{opt.desc}</div>
                </div>
                <input
                  type="checkbox"
                  checked={options[opt.key]}
                  onChange={(e) => onChange(opt.key, e.target.checked)}
                  className="mt-0.5 w-4 h-4 text-indigo-600 rounded border-slate-300 focus:ring-indigo-500 shrink-0"
                />
              </label>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
