# LAPORAN PENGERJAAN

## Ringkasan status semua fase

| Fase | Nama | Status |
|---|---|---|
| 0 | Cek perlengkapan | SELESAI |
| 1 | Struktur proyek | SELESAI |
| 2 | Speech-to-text | SELESAI |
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

## Fase 2 — Speech-to-text   Status: SELESAI
Yang dibuat:
- `backend/app/audio.py`: pencarian ffmpeg dan konversi ke WAV PCM 16 kHz mono.
- `backend/app/stt.py`: Whisper lokal dengan urutan cadangan faster-whisper GPU → openai-whisper (PyTorch cu128) → faster-whisper CPU (`WHISPER_CPU_MODEL`, bawaan `small`). Model diuji dengan pemanasan 1 detik saat dimuat, supaya kegagalan kernel GPU langsung terdeteksi dan cadangan dipakai.
- `backend/app/jobs.py`: antrian latar belakang (1 worker), status `menunggu → transkripsi → menyusun_notulen → selesai/gagal` + progres 0–100%. Rapat yang terputus saat server mati diantrekan ulang ketika server hidup lagi.
- `backend/app/routes_rapat.py`: `POST /api/rapat` (unggah mp3/wav/m4a/webm + judul, tanggal, jenis), `GET /api/rapat`, `GET /api/rapat/{id}`, `GET /api/rapat/{id}/transkrip`, `GET /api/rapat/{id}/audio` (mendukung HTTP Range untuk lompat detik), `POST /api/rapat/{id}/ulang`, `DELETE /api/rapat/{id}`.
- Segmen `{id, mulai_detik, selesai_detik, teks, bahasa}` disimpan ke tabel `segmen` (SQLite) **dan** `data/transkrip/{id}.json`.
- Frontend: halaman daftar rapat + form unggah, halaman detail dengan progres tahap, pemutar audio, dan transkrip bertanda waktu + bahasa per segmen.
- `backend/tests/buat_audio_dummy.py`: pembuat rekaman rapat **dummy** (TTS, naskah karangan) → `data/dummy/dummy_rapat_pendek.mp3` + naskah JSON.
- `backend/tests/test_stt_pipeline.py`: 5 unit test (konversi audio, bahasa dominan, alur unggah→transkrip dengan STT palsu, tolak format salah, status gagal untuk audio rusak).

Cara mencoba:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q             # unit test
.\.venv\Scripts\python.exe -m tests.buat_audio_dummy  # buat audio dummy (butuh internet)
cd ..; powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# buka http://localhost:5173 → unggah data\dummy\dummy_rapat_pendek.mp3 → klik rapat untuk melihat progres dan transkrip
```

Hasil uji:
- `pytest`: **5 passed**.
- Audio uji: `dummy_rapat_pendek.mp3` (**dummy**, 129,07 detik, 12 giliran bicara, 3 suara TTS: 2 Indonesia + 1 Inggris, dibuat dengan edge-tts).
- Mesin yang terpakai: **faster-whisper `large-v3-turbo` di GPU (`cuda/float16`)** — pilihan pertama langsung berhasil di RTX 5060 (Blackwell), cadangan tidak diperlukan. VRAM terpakai ±1,5 GB untuk model.
- Hasil transkrip: 25 segmen. Isi hampir sama persis dengan naskah; satu salah dengar: "dilaksanakan" → "di lasanakan". Angka ditulis sebagai digit ("27 Februari", "Rp6.500.000", "jam 3 sore").
- Deteksi bahasa per segmen: 4 segmen berbahasa Inggris terdeteksi `en`, 21 segmen lainnya `id` → **sesuai naskah 25/25**. Bahasa dominan rapat: `id`.
- Waktu proses (audio 129,07 detik, model sudah termuat di memori):

| Tahap | Waktu |
|---|---|
| Total di job (konversi + transkripsi + deteksi bahasa + simpan) | **7,67 detik** → ±16,8× lebih cepat dari durasi audio (RTF ≈ 0,06) |
| Transkripsi saja | 3,21 detik |
| Deteksi bahasa per segmen (25 segmen) | 3,92 detik |
| Memuat model dari cache disk (sekali per server hidup) | 11,3 detik |
| Run pertama kali (termasuk unduh model ±1,6 GB dari Hugging Face) | 348,6 detik — tidak dipakai sebagai angka kinerja |

Keputusan:
- `vad_filter=True` (Silero VAD) untuk membuang bagian hening (mengurangi halusinasi Whisper), `condition_on_previous_text=False` untuk mengurangi pengulangan teks, `beam_size=5`.
- Bahasa: `multilingual=True` (deteksi ulang per potongan 30 detik saat decoding). faster-whisper **tidak** mengembalikan bahasa per segmen, jadi bahasa per segmen dideteksi terpisah dengan `detect_language` pada potongan audio tiap segmen (segmen < 1 detik memakai bahasa utama). Bahasa dominan = bahasa dengan total durasi bicara terbesar. Bisa dimatikan dengan `WHISPER_LANG_PER_SEGMENT=false` bila ingin lebih cepat (perkiraan rapat 30 menit ±350 segmen → tambahan ±1 menit). `WHISPER_LANGUAGE=id` bisa dipakai untuk memaksa bahasa.
- Audio yang diputar di UI adalah WAV 16 kHz hasil konversi (lompat detik akurat untuk semua format asal).
- Satu worker saja agar GPU 8 GB tidak memuat dua model Whisper sekaligus.
- Audio dummy dibuat dengan edge-tts (layanan TTS Microsoft, butuh internet) karena Windows ini hanya punya suara TTS bahasa Inggris (David, Zira, Mark). Yang dikirim ke layanan itu hanya naskah karangan, bukan data rapat. Cadangan: suara SAPI lokal (bahasa Inggris saja).

### Masalah
- Gejala: `POST /api/rapat` → 500, `ValueError: Datetime values must have timezone information`.
- Penyebab (pasti): SQLModel 0.0.50 mewajibkan datetime ber-zona waktu.
- Sudah dicoba: 1) `default_factory=lambda: datetime.now(timezone.utc)` → berhasil.
- Solusi yang dipakai: waktu disimpan dalam UTC.

- Gejala: peringatan `huggingface_hub ... your machine does not support them (symlinks)`.
- Penyebab (pasti): Windows tanpa Developer Mode tidak mengizinkan symlink. Cache tetap berfungsi, hanya makan sedikit ruang lebih.
- Solusi yang dipakai: peringatan disenyapkan (`HF_HUB_DISABLE_SYMLINKS_WARNING=1`). Tidak perlu tindakan.
