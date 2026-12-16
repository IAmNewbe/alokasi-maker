# Site Allocation Extractor (React)

Konversi dari `alokasi_maker_beta.html` ke project React (Vite + Tailwind v4).
Proses ekstraksi tetap berjalan 100% di browser lewat Pyodide.

## Menjalankan

```bash
npm install
npm run dev      # development
npm run build    # hasil build di dist/
npm run preview  # coba hasil build
```

## Struktur

- `src/python/extract.py` : logika ekstraksi Python (sama persis dengan versi HTML)
- `src/hooks/usePyodide.js` : load Pyodide + jalankan `run_extraction`
- `src/components/` : Header, FileDrop, AdvancedOptions, ResultsSection
- `src/App.jsx` : state utama & alur upload -> ekstraksi -> download

Pyodide, pandas, openpyxl, dan vsdx diunduh dari CDN saat halaman pertama dibuka (butuh internet).
