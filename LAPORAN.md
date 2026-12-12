# LAPORAN PENGERJAAN

## Ringkasan status semua fase

| Fase | Nama | Status |
|---|---|---|
| 0 | Cek perlengkapan | SELESAI |
| 1 | Struktur proyek | SELESAI |
| 2 | Speech-to-text | BELUM |
| 3 | Notulen berbukti | BELUM |
| 4 | Halaman notulen dan koreksi | BELUM |
| 5 | Chatbot tanya jawab | BELUM |
| 6 | Integrasi dan perapian | BELUM |
| 7 | Alat pengujian | BELUM |
| 8 | Laporan akhir teknis | BELUM |

## BUTUH TINDAKAN HANIF

1. **Isi `.env`** di root proyek (sudah saya buat dari `.env.example`, nilainya masih kosong):
   - `GEMINI_API_KEY=` → API key dari https://aistudio.google.com/apikey
   - `GEMINI_MODEL=` → nama model Gemini yang mau dipakai (misalnya model Flash terbaru yang tersedia di akun Anda)
   Ini dibutuhkan mulai Fase 3. Fase 0–2 tidak butuh Gemini.

---

## Fase 0 — Cek perlengkapan   Status: SELESAI
Yang dibuat: `CLAUDE.md` (salinan prompt), `backend/.venv` (Python 3.11.9), PyTorch cu128, ffmpeg.
Cara mencoba:
```powershell
backend\.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
ffmpeg -version   # di terminal baru (PATH baru aktif setelah terminal dibuka ulang)
```
Hasil uji:

| Alat | Versi / hasil |
|---|---|
| python (default) | 3.14.3 — **tidak dipakai**; venv memakai `py -3.11` → 3.11.9 |
| node | v24.14.0 |
| npm | 11.9.0 |
| git | 2.52.0.windows.1 |
| ffmpeg | awalnya **tidak ada** → dipasang sendiri: `winget install --id Gyan.FFmpeg -e --scope user` → ffmpeg 9.1 (full build) |
| nvidia-smi | Driver 617.42, CUDA UMD 13.4, NVIDIA GeForce RTX 5060, 8151 MiB |
| PyTorch | 2.11.0+cu128, CUDA 12.8, `torch.cuda.is_available() = True`, `NVIDIA GeForce RTX 5060`, perkalian matriks di GPU berhasil |
| CTranslate2 (faster-whisper) | 4.9.2, 1 perangkat CUDA terdeteksi, compute type `float16`/`int8_float16`/`bfloat16` didukung |
| `.env` | belum ada → dibuat dari `.env.example`, `GEMINI_API_KEY` dan `GEMINI_MODEL` kosong (lihat BUTUH TINDAKAN HANIF) |

Keputusan:
- Python default di mesin ini 3.14, tetapi prompt meminta 3.11 dan banyak paket ML belum punya wheel 3.14 → venv dibuat dengan `py -3.11`.
- ffmpeg dipasang di scope user (tanpa admin). Karena PATH baru baru aktif di terminal baru, backend mencari ffmpeg secara otomatis: `FFMPEG_PATH` di `.env` → PATH → folder paket winget.
- Semua paket Python untuk fase berikutnya (faster-whisper, google-genai, rapidfuzz, sentence-transformers, chromadb, python-docx, reportlab, pytest) langsung dipasang sekarang; versinya dikunci di `backend/requirements.txt`.

### Masalah
- Gejala: `ffmpeg: command not found`.
- Penyebab (pasti): ffmpeg belum terpasang.
- Sudah dicoba: 1) `winget install Gyan.FFmpeg --scope user` → berhasil.
- Solusi yang dipakai: winget + pencarian path otomatis di backend.

## Fase 1 — Struktur proyek   Status: SELESAI
Yang dibuat: `.gitignore`, `.env.example`, `.env` (kosong, tidak di-commit), `README.md`, `CLAUDE.md`, `LAPORAN.md`, `run_dev.ps1`,
`backend/` (FastAPI + SQLModel, `app/config.py`, `app/db.py`, `app/main.py`, `requirements.txt`),
`frontend/` (React 19 + Vite 8 + Tailwind 4, proxy `/api` ke port 8000), `data/` (diabaikan git), `eval/`.
Cara mencoba:
```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# buka http://localhost:5173 → tertulis "Status backend: ok"
```
Hasil uji: `run_dev.ps1` dijalankan → `GET http://127.0.0.1:8000/api/health` = 200, dan `GET http://localhost:5173/api/health` (lewat proxy Vite) mengembalikan JSON yang sama. `vite build` berhasil.
Keputusan:
- `data/`, `.env`, semua file audio, dan `eval/hasil/` di-`.gitignore` karena berisi rekaman/hasil rapat pribadi.
- Frontend memanggil backend lewat proxy Vite (`/api`) supaya tidak perlu pengaturan CORS.
