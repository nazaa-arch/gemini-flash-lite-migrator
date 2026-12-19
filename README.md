# gemini-flash-lite-migrator

[![CI](https://github.com/nazaa-arch/gemini-flash-lite-migrator/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/gemini-flash-lite-migrator/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Perkakas **Python + TypeScript** untuk memindai repositori kode, mengganti referensi model Gemini yang *deprecated* per 1 Desember 2026 (`gemini-2.5-flash`, `gemini-2.0-flash`, dll.) ke **`gemini-3.5-flash-lite`**, menghasilkan *unified diff*, serta mengukur latensi (min / p50 / p95 / max).

## Tujuan

Efektif 1 Desember 2026, model `gemini-2.5-flash` berstatus *deprecated* dan dialihkan ke `gemini-3.5-flash-lite`. Repositori ini menyediakan CLI otomatis untuk mengaudit kode sumber lintas bahasa (`.py`, `.ts`, `.tsx`, `.js`, `.json`, `.yaml`, `.env`, `.md`), melakukan migrasi aman (*dry-run* maupun *apply*), dan memverifikasi performa latensi endpoint baru.

## Fitur Utama

- **Scanner & Migrator Lintas Ekstensi**: Mendeteksi string model lama (termasuk varian prefix `models/`) dan mengabaikan folder seperti `node_modules/`, `.venv/`, `.next/`, dan `dist/`.
- **Dry-Run Unified Diff & CI Gate**: Mode `scan --fail-on-findings` untuk memblokir PR yang masih memakai model usang, serta `migrate` untuk pratinjau diff sebelum menulis ke disk.
- **Latency Benchmarker (`mock` & `live`)**: Menghitung metrik `min`, `p50`, `p95`, `max`, dan `avg` dalam milidetik (mendukung `GEMINI_API_KEY` untuk uji live atau mode `mock` di CI).
- **Modul TypeScript (`ts/`)**: Fungsi utilitas `scanAndMigrateSource` siap pakai untuk proyek Node.js/TypeScript.

## Instalasi

```bash
git clone https://github.com/nazaa-arch/gemini-flash-lite-migrator.git
cd gemini-flash-lite-migrator
```

## Contoh Penggunaan

```bash
# 1. Pindai direktori proyek untuk mencari model Gemini deprecated
python -m gemini_migrator.cli scan ./src --fail-on-findings

# 2. Pratinjau perubahan (dry-run unified diff)
python -m gemini_migrator.cli migrate ./src

# 3. Terapkan migrasi ke gemini-3.5-flash-lite
python -m gemini_migrator.cli migrate ./src --apply

# 4. Uji latensi model (mode mock atau --mode live dengan GEMINI_API_KEY)
python -m gemini_migrator.cli benchmark --model gemini-3.5-flash-lite --iterations 5 --mode mock

# 5. Jalankan unit tests
python -m unittest discover -s tests -v
```

## Lisensi

MIT License — lihat [LICENSE](LICENSE).
