import { useState } from "react";

export default function FileDrop({ title, placeholder, icon, fileName, onFile }) {
  const [dragging, setDragging] = useState(false);

  const state = dragging
    ? "border-indigo-500 bg-indigo-50"
    : fileName
    ? "border-indigo-400 bg-indigo-50/30"
    : "border-slate-300";

  return (
    <label
      className={`group relative flex flex-col items-center justify-center p-6 border-2 border-dashed rounded-xl hover:border-indigo-500 hover:bg-indigo-50/40 transition cursor-pointer text-center ${state}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (e.dataTransfer.files.length) onFile(e.dataTransfer.files[0]);
      }}
    >
      <input
        type="file"
        accept=".vsdx"
        className="hidden"
        onChange={(e) => {
          onFile(e.target.files[0]);
          e.target.value = ""; // supaya file yang sama bisa dipilih ulang
        }}
      />
      <div className="w-11 h-11 rounded-full bg-slate-100 group-hover:bg-indigo-100 text-slate-500 group-hover:text-indigo-600 flex items-center justify-center mb-2.5 transition">
        {icon}
      </div>
      <span className="text-xs font-semibold text-slate-800">{title}</span>
      <span
        className={`text-[11px] mt-1 line-clamp-1 ${
          fileName ? "font-medium text-indigo-600" : "text-slate-400"
        }`}
      >
        {fileName || placeholder}
      </span>
    </label>
  );
}
