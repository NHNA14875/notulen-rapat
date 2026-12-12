# LAPORAN PENGERJAAN

## Ringkasan status semua fase

| Fase | Nama | Status |
|---|---|---|
| 0 | Cek perlengkapan | SELESAI |
| 1 | Struktur proyek | SELESAI |
| 2 | Speech-to-text | SELESAI |
| 3 | Notulen berbukti | SELESAI |
| 4 | Halaman notulen dan koreksi | SELESAI |
| 5 | Chatbot tanya jawab | BELUM |
| 6 | Integrasi dan perapian | BELUM |
| 6b | Fleksibel untuk di-deploy | PERSIAPAN (struktur disiapkan sejak Fase 4) |
| 7 | Alat pengujian | BELUM |
| 8 | Laporan akhir teknis | BELUM |

## BUTUH TINDAKAN HANIF

1. ~~Isi `.env` (GEMINI_API_KEY, GEMINI_MODEL)~~: **sudah diisi** (model `gemini-3.8-flash`).
2. (Untuk Fase 6, opsional tetapi sangat disarankan) Taruh 1–3 **rekaman latihan** rapat asli (bukan rekaman uji) di `data/latihan/`. Rekaman ini dipakai untuk memperbaiki prompt dan memilih `GEMINI_THINKING_LEVEL`. Rekaman di `data/uji/` tidak akan pernah dipakai untuk itu.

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

## Fase 3 — Notulen berbukti   Status: SELESAI
Yang dibuat:
- `backend/app/llm.py`: interface `LLMProvider` (`generate_json`, `generate_text`) dengan `GeminiProvider` (SDK resmi `google-genai`, structured output lewat `response_json_schema`) dan `OllamaProvider` (HTTP `/api/chat` dengan `format` = JSON schema). Dipilih lewat `LLM_PROVIDER`. `.env` dibaca ulang setiap kali notulen disusun, jadi mengganti key/model tidak perlu restart server.
- Retry sendiri dengan jeda eksponensial + jitter (bawaan 5 percobaan, mulai 5 detik) untuk 429/5xx/timeout/JSON rusak. Error yang tidak akan berhasil bila diulang (key salah, model tidak ada, 400) langsung dihentikan. Semua error diterjemahkan ke pesan Indonesia untuk UI.
- `backend/app/notulen.py`: skema Pydantic (`ringkasan`, `keputusan[] {isi,kutipan,detik}`, `tugas[] {penanggung_jawab,isi,tenggat,kutipan,detik}`, `poin_penting[] {isi,kutipan,detik}`), prompt sistem, pemecahan transkrip panjang per batas segmen (+ tumpang tindih 30 detik), penggabungan antarbagian (poin ganda dibuang dengan `token_set_ratio ≥ 90`), dan ringkasan gabungan lewat satu panggilan LLM tambahan.
- `backend/app/bukti.py`: **verifikasi bukti di kode**. Kutipan dan transkrip dinormalisasi (huruf kecil, tanda baca dibuang), lalu dicari dengan `rapidfuzz.fuzz.partial_ratio_alignment` pada gabungan segmen di jendela ±60 detik dari detik yang disebut LLM, sehingga kecocokan bisa melintasi dua segmen.
  - skor ≥ ambang **dan** semua angka di kutipan ada persis di bagian transkrip itu → `terbukti`, `detik` dikoreksi ke awal segmen tempat kutipan dimulai (`detik_llm` asli tetap disimpan)
  - selain itu → `perlu_diperiksa` dengan `alasan` untuk notulis. Bila kutipan ternyata ada di bagian lain rekaman, diberi `saran_detik` (statusnya tetap perlu diperiksa)
- Tabel `notulen`: `draf_json` (hasil asli sistem, tidak pernah diubah, untuk evaluasi B) dan `isi_json` (versi yang nanti diedit notulis). Ditambah migrasi kolom otomatis untuk database lama.
- Antrian diperbarui menjadi tahap `transkripsi → notulen`. Bila LLM gagal, status menjadi `gagal` dengan pesan "Transkrip sudah tersimpan, tetapi notulen gagal dibuat. <alasan>". Tombol "Proses ulang" **melanjutkan dari tahap notulen tanpa transkripsi ulang**.
- Endpoint: `GET /api/rapat/{id}/notulen`, `POST /api/rapat/{id}/notulen/buat-ulang`.
- Frontend: notulen per bagian dengan label `terbukti` (hijau) / `perlu diperiksa` (merah), kutipan, alasan, dan tombol menit (memutar audio dan menggulir transkrip ke segmen itu). Pemutar audio menempel di atas layar. Sudah dicek dengan screenshot di lebar desktop dan 390 px.
- Unit test: `tests/test_bukti.py` (18 test) dan `tests/test_notulen.py` (16 test) memakai LLM palsu berlabel dummy. `conftest.py` memastikan unit test tidak pernah memanggil Gemini sungguhan.

Cara mencoba:
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -q
cd ..; powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# Unggah rekaman → tunggu status Selesai → notulen tampil dengan label bukti. Klik ▶ menit untuk lompat.
```

Hasil uji:
- `pytest`: **38 passed** (5 dari Fase 2 + 33 dari Fase 3).
- Kasus verifikasi bukti yang diuji (skor terhadap transkrip dummy, ambang 80):

| Kasus | Skor | Status |
|---|---|---|
| Kutipan persis | 100 | terbukti, detik dikoreksi |
| Tanpa tanda baca / huruf besar berbeda | 100 | terbukti |
| Sedikit salah ketik ("angaran", "maksimall", "dikurangin") | ±97 | terbukti |
| Kutipan melintasi dua segmen | 100 | terbukti, detik = segmen pertama |
| Kutipan karangan | 50 | perlu diperiksa |
| Terjemahan Indonesia dari ucapan berbahasa Inggris | 56 | perlu diperiksa (kutipan wajib bahasa asli) |
| Kalimat asli + tambahan karangan | 56 | perlu diperiksa |
| Tanggal diubah ("27 Februari" → "28 Februari") | ±98 | **perlu diperiksa** (pemeriksaan angka) |
| Kutipan asli, tetapi detik meleset > 60 detik | – | perlu diperiksa + `saran_detik` |
| Kutipan < 3 kata ("Setuju") / kosong | – | perlu diperiksa |

- **Uji nyata dengan Gemini (`gemini-3.8-flash`) pada transkrip rapat dummy dari Fase 2** (129 detik):
  - 3 keputusan, 2 tugas, 3 poin penting. **8/8 terbukti** (semua kutipan skor 100). Notulen berbahasa Indonesia, kutipan tetap dalam bahasa asli. Tidak ada informasi tambahan di luar transkrip.
  - Dibandingkan naskah dummy: semua keputusan (tanggal/tempat, anggaran maksimal Rp6,5 juta, Google Form) dan tugas (Jenny – surat undangan – Jumat; revisi anggaran – Rabu depan) tercatat. Penanggung jawab revisi anggaran ditulis "tidak disebut" karena transkrip tidak memuat nama pembicara (Whisper tidak memisahkan pembicara). Ini jujur, tetapi menjadi keterbatasan. "Rapat berikutnya Senin jam 3" dan "publikasi oleh Budi" dimasukkan sebagai poin penting, bukan keputusan/tugas; pengelompokan seperti ini memang bisa diperdebatkan.
  - Uji pemecahan transkrip dengan Gemini (batas dipaksa 900 karakter → 2 bagian + 1 panggilan ringkasan): 4 keputusan, 2 tugas, 3 poin penting, **9/9 terbukti**, tanpa poin ganda.
  - Uji error sungguhan: nama model salah → "Model '…' tidak ditemukan (404). Periksa GEMINI_MODEL di .env." (tanpa retry). API key salah → "GEMINI_API_KEY ditolak (400)…" (tanpa retry). 503 "high demand" → diulang otomatis dan berhasil pada percobaan ke-2.
- Waktu Gemini (satu panggilan, transkrip 129 detik ≈ 2.100 karakter):

| Pengaturan | Waktu | Hasil |
|---|---|---|
| thinking bawaan model (run 1, termasuk 1× retry 503) | 73,8 detik | 8 poin, 8 terbukti |
| thinking bawaan model (run 2) | 152,8 detik | 8 poin, 8 terbukti |
| thinking bawaan model (lewat antrian server) | 153,7 detik | 8 poin, 8 terbukti |
| `GEMINI_THINKING_LEVEL=LOW` | **8,8 detik** | 8 poin, 8 terbukti |

Keputusan:
- **Ambang bukti = 80** (`AMBANG_BUKTI`), jendela ±60 detik (`JENDELA_BUKTI_DETIK`), minimal 3 kata (`MIN_KATA_KUTIPAN`). Alasannya: salah ketik/salah dengar kecil masih mendapat skor ≥ 90, sedangkan kutipan karangan, terjemahan, dan kalimat asli + tambahan karangan berada di 50–60. Angka 80 memberi jarak aman di kedua sisi.
- **Pemeriksaan angka persis** ditambahkan karena fuzzy per karakter tidak peka terhadap satu digit yang berubah ("27" vs "28" tetap ±98), padahal angka dan tanggal adalah bagian terpenting dari keputusan dan tugas.
- Bila kutipan lebih panjang dari teks jendela, dipakai `fuzz.ratio` utuh, bukan `partial_ratio`. Alasannya, `partial_ratio` membalik arah pencarian sehingga kutipan karangan yang memuat potongan asli bisa mendapat skor 100.
- Kutipan yang hanya ditemukan di luar jendela ±60 detik tetap `perlu_diperiksa` sesuai aturan, tetapi diberi `saran_detik` agar notulis cepat memeriksanya.
- `temperature` tidak diatur (memakai bawaan model), karena dokumentasi Gemini generasi baru menyarankan suhu bawaan. Bisa diubah lewat `LLM_TEMPERATURE`.
- **Thinking**: bawaan model tetap dipakai sebagai default karena kualitasnya di rapat sungguhan belum diuji. Pada rapat dummy, `LOW` 8–17× lebih cepat dengan hasil yang sama. Pilihan akhir akan ditentukan di Fase 6 memakai rekaman latihan (lihat BUTUH TINDAKAN HANIF no. 2).
- Batas pemecahan 120.000 karakter (±30 ribu token). Rapat 30 menit ±25–30 ribu karakter, jadi biasanya cukup 1 panggilan. Batas ini sengaja jauh di bawah batas konteks model supaya model tetap fokus.
- Retry bawaan SDK dimatikan (`attempts=1`) supaya tidak terjadi retry berlapis dan pesan error tetap jelas.

### Masalah
- Gejala: `503 UNAVAILABLE. This model is currently experiencing high demand.` pada panggilan pertama ke Gemini.
- Penyebab (pasti): server Gemini sedang ramai, bukan kesalahan kode atau konfigurasi.
- Sudah dicoba: 1) ulangi manual setelah 20 detik → berhasil; 2) retry otomatis di `llm.py` → berhasil pada percobaan ke-2.
- Solusi yang dipakai: retry eksponensial (5×) + pesan jelas di UI + tombol "Proses ulang" yang tidak mentranskripsi ulang.

- Gejala: latensi Gemini tinggi dan berubah-ubah (54 detik untuk prompt sangat kecil, 74–154 detik untuk transkrip 2 menit).
- Penyebab (dugaan kuat): kombinasi beban server dan "thinking" bawaan model. Dengan `thinking_level=LOW` turun ke 8,8 detik.
- Solusi yang dipakai: opsi `GEMINI_THINKING_LEVEL` di `.env` dan batas waktu panggilan 300 detik. Keputusan default ditunda ke Fase 6.

- Gejala: `POST .../ulang` dan `.../notulen/buat-ulang` mengembalikan `{}`.
- Penyebab (pasti): objek SQLModel kedaluwarsa setelah `commit()`.
- Solusi yang dipakai: `session.refresh(r)` sebelum objek dikembalikan.

## Persiapan Fase 6b (dikerjakan sebelum Fase 4)   Status: PERSIAPAN
Permintaan baru: aplikasi harus fleksibel untuk di-deploy. Persyaratannya sudah ditulis di `CLAUDE.md` sebagai Fase 6b. Yang **sudah** disiapkan supaya kode Fase 4–5 tidak terkunci ke laptop ini:
- `STT_PROVIDER` + interface `STTProvider` (`backend/app/stt.py`). Whisper lokal dipindah ke `backend/app/stt_local.py` (`LocalWhisperProvider`). `rapikan_segmen()` menegakkan format segmen `{id, mulai_detik, selesai_detik, teks, bahasa}` untuk semua provider. `gemini`/`groq` saat ini memberi pesan "belum tersedia (Fase 6b)". Sudah diuji ulang dengan GPU: tetap `faster-whisper/large-v3-turbo cuda/float16`, 25 segmen, bahasa per segmen benar.
- `DATABASE_URL` dari `.env` (kosong = SQLite di `DATA_DIR`). `DATA_DIR` sudah dibaca dari `.env` sejak Fase 1.
- `backend/app/auth.py` → dependency `wajib_login` sudah dipasang di **semua** router data dan audio (`/api/rapat/...`, `/api/rapat/{id}/notulen/...`). **Saat ini belum memeriksa apa pun.** Isinya dikerjakan di Fase 6b. **Jangan deploy ke internet sebelum Fase 6b selesai.**
- Catatan untuk Fase 6b: sesi login akan memakai **cookie** (HttpOnly). Alasannya, elemen `<audio src>` dan `navigator.sendBeacon` (pencatatan waktu notulis) tidak bisa mengirim header Authorization.
- Test baru: `tests/test_stt_provider.py` (kontrak format segmen, pemilihan provider).

## Fase 4 — Halaman notulen dan koreksi notulis   Status: SELESAI
Yang dibuat:
- **Backend** `backend/app/routes_notulen.py`:
  - `GET /notulen`: isi + status + waktu + `statistik_koreksi` (perbandingan draf asli sistem vs versi notulis: dipertahankan / diedit / dihapus / ditambah notulis / ringkasan diedit). Data ini berguna untuk pembahasan RQ1.
  - `PUT /notulen`: simpan suntingan notulis. Poin dicocokkan lewat `id`. Poin yang kutipan/menitnya diubah **diverifikasi ulang** memakai menit baru dari notulis. Poin yang diubah ditandai `diedit`, poin baru ditandai `sumber: notulis`. Poin bisa pindah kategori. Poin dengan isi kosong dibuang.
  - `POST /notulen/setujui`, `POST /notulen/buka-kembali` ("Edit lagi"), `GET /notulen/ekspor?format=docx|pdf` (hanya untuk notulen yang sudah disetujui).
  - `POST /notulen/buka` dan `POST /notulen/waktu`: pencatatan waktu notulis.
- **Ekspor** `backend/app/ekspor.py`: DOCX (python-docx) dan PDF (reportlab). Isinya judul, info rapat, ringkasan, keputusan bernomor, tabel tugas, poin penting. Setiap poin disertai baris "Bukti (menit m:ss): “kutipan”". Poin yang kutipannya tidak terverifikasi atau ditambah notulis diberi keterangan. PDF memakai font TTF Unicode (Arial di Windows, DejaVu di Linux/Docker; cadangan Helvetica) supaya kutipan non-Latin tidak hilang.
- **Pencatatan waktu otomatis (RQ2)**:
  - Waktu proses sistem: `rapat.waktu_transkripsi_detik` + `rapat.waktu_notulen_detik` (sudah ada sejak Fase 2–3), ditambah `rapat.selesai_pada` (jam dinding sejak unggah, termasuk antrian).
  - Waktu notulis: `notulen.dibuka_pertama_pada` (pertama kali halaman draf dibuka), `disetujui_pada`, `durasi_total_detik` (dibuka pertama → Setujui, jam dinding), dan `durasi_aktif_detik` (detik ketika tab terlihat **dan** notulis aktif).
  - Hook `frontend/src/hooks/useWaktuKoreksi.js` menghitung per detik, mengirim tiap 15 detik, saat tab disembunyikan/ditutup (`sendBeacon`), saat keluar halaman, dan sisanya ikut tombol Setujui.
- **Frontend**:
  - `NotulenPanel` (draf → editor + tombol Setujui/Susun ulang; disetujui → banner waktu + statistik + Unduh DOCX/PDF + Edit lagi).
  - `NotulenEditor` (edit/hapus/tambah poin, edit ringkasan, pindah kategori, input menit `m:ss` + tombol "Pakai posisi audio saat ini", setiap simpan langsung ke server).
  - `PoinUI` (label `terbukti` hijau / `perlu diperiksa` merah, chip `diedit` / `ditambah notulis`, tombol ▶ menit).
  - Klik menit → audio lompat ke detik itu **dan** transkrip di samping menggulir + menyorot segmennya.
- **Test**: `tests/test_koreksi.py` (5 test, termasuk alur API lengkap dan pembacaan isi DOCX/PDF) + `tests/e2e/uji_ui_notulen.py` (uji UI sungguhan dengan Playwright + Microsoft Edge).

Cara mencoba:
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -q
cd ..; powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# Buka rapat yang notulennya sudah jadi → klik ▶ menit, Edit/Hapus/+ Tambah, lalu Setujui → Unduh DOCX/PDF
# Uji UI otomatis (butuh run_dev.ps1 berjalan dan rapat dummy dengan notulen draf):
cd backend; .\.venv\Scripts\python.exe -m tests.e2e.uji_ui_notulen --rapat 1 --keluar ..\data\e2e
```

Hasil uji:
- `pytest`: **45 passed**. `pyflakes` bersih, `vite build` sukses.
- Database lama (dari Fase 2–3) otomatis mendapat kolom baru lewat migrasi saat server dinyalakan.
- **Uji UI ujung ke ujung (Playwright + Edge headless)** pada **salinan** data rapat dummy (folder data asli tidak diubah): **12/12 pemeriksaan lulus**:
  - halaman dibuka → `dibuka_pertama_pada` tercatat
  - klik ▶ 1:16 → `audio.currentTime` = 77,3 detik, transkrip menyorot segmen "Kita sepakati anggaran…"
  - edit penanggung jawab tugas → tersimpan, berlabel `diedit`, bukti tetap `terbukti`
  - hapus poin penting "Budi…" → hilang
  - tambah keputusan dengan kutipan asli + menit dari posisi audio → otomatis `terbukti`, chip `ditambah notulis`
  - edit ringkasan → tersimpan
  - ±25 detik aktivitas (gerak mouse) lalu Setujui → `durasi_aktif_detik` = 26,0 detik, `durasi_total_detik` = 38,6 detik
  - statistik: 8 poin sistem → 6 dipertahankan, 1 diedit, 1 dihapus, 1 ditambah notulis, ringkasan diedit
  - unduh DOCX (37.891 byte) dan PDF (103.886 byte) berhasil
- Pemeriksaan visual: PDF dirender ke gambar (pypdfium2), DOCX dibuka dengan Microsoft Word lalu dirender. Keduanya rapi setelah perbaikan lebar kolom (lihat Masalah).
- Tampilan lebar ponsel 390 px (Playwright, viewport 390): editor dan notulen tanpa geser horizontal (`scrollWidth` = 390).

Keputusan:
- **Waktu aktif vs total.** Keduanya dicatat. `durasi_aktif_detik` dipakai sebagai angka utama RQ2 karena paling adil dibanding stopwatch notulis manual. `durasi_total_detik` ikut dicatat karena notulis bisa membuka halaman lalu meninggalkannya berjam-jam.
- **Definisi "aktif"**: tab terlihat **dan** (ada gerak mouse/klik/ketik/gulir/sentuh dalam 2 menit terakhir **atau** audio sedang diputar). Mendengarkan rekaman tanpa menyentuh mouse tetap terhitung. Bila komputer tidur, lompatan waktu dibatasi 5 detik per tick. Server menolak laporan > 120 detik per kiriman.
- **Ketelitian pengukuran**: pada uji UI, sesi ±30 detik tercatat 26 detik. Selisih ±4 detik berasal dari waktu memuat halaman sebelum panel notulen muncul (belum dihitung) dan sisa detik terakhir. Untuk sesi koreksi belasan menit, selisih ini kecil (< 1%).
- **"Edit lagi"** diperbolehkan. Waktu aktif terus bertambah dan durasi dihitung ulang saat disetujui lagi, sehingga angka akhir = total usaha sampai notulen final.
- `draf_json` (hasil asli sistem) tidak pernah diubah, jadi evaluasi bisa memakai versi B "murni sistem" maupun "sistem + koreksi notulis".
- Setiap aksi edit langsung disimpan ke server (tidak ada tombol "Simpan semua"), supaya pekerjaan notulis tidak hilang bila browser tertutup.
- Notulen yang disetujui masih memuat label bukti di ekspor (keterangan "[kutipan tidak terverifikasi otomatis]" / "[ditambahkan notulis]"), supaya pembaca tahu poin mana yang tidak didukung kutipan rekaman.

### Masalah
- Gejala: di DOCX yang dibuka Microsoft Word, kolom tabel tugas terbagi rata (kolom "No" lebar, kolom "Tugas" sempit), meskipun lebar sel sudah diatur.
- Penyebab (pasti): Word memakai lebar kolom grid tabel (`w:gridCol`), bukan lebar sel (`w:tcW`).
- Sudah dicoba: 1) `cell.width` saja → tidak berpengaruh di Word; 2) `cell.width` + `table.columns[i].width` → berhasil.
- Solusi yang dipakai: set keduanya (lebar sel untuk LibreOffice, lebar grid untuk Word).

- Gejala: skrip uji UI berhenti dengan `UnicodeEncodeError: 'charmap' codec can't encode character '▶'`.
- Penyebab (pasti): konsol Windows memakai cp1252 sehingga tidak bisa mencetak "▶".
- Solusi yang dipakai: `sys.stdout.reconfigure(encoding="utf-8")` di skrip uji.

- Gejala: screenshot Edge headless di lebar 390 px tampak terpotong di kanan.
- Penyebab (pasti): Edge headless punya lebar jendela minimum 492 px, jadi ini artefak alat screenshot, bukan masalah tata letak.
- Solusi yang dipakai: tampilan ponsel diuji dengan viewport Playwright 390 px.
