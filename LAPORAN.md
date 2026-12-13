# LAPORAN PENGERJAAN

## Ringkasan status semua fase

| Fase | Nama | Status |
|---|---|---|
| 0 | Cek perlengkapan | SELESAI |
| 1 | Struktur proyek | SELESAI |
| 2 | Speech-to-text | SELESAI |
| 3 | Notulen berbukti | SELESAI |
| 4 | Halaman notulen dan koreksi | SELESAI |
| 5 | Chatbot tanya jawab | SELESAI (uji UI dengan LLM sungguhan dilakukan di Fase 6, memakai Groq) |
| + | Tambahan: LLM lewat Groq (`LLM_PROVIDER=groq`) | SELESAI |
| 6 | Integrasi dan perapian | SELESAI |
| + | Tambahan: uji reasoning medium vs low + cek batas Groq (14 Desember) | SELESAI (rekomendasi: tetap `low`) |
| 6b | Fleksibel untuk di-deploy | SELESAI (STT Groq, login, mode produksi, DEPLOY.md; Docker hanya diperiksa sintaksnya) |
| + | Tambahan: login opsional (`AUTH_AKTIF`, bawaan `false`) | SELESAI |
| 7 | Alat pengujian | SELESAI (alat dan panduan; data uji dan penilaian menunggu tim) |
| + | Tambahan: redesain UI (palet PPT, nama tampilan "Notulen Berbukti") | SELESAI (murni tampilan; semua uji lama lulus) |
| + | Tambahan: perbaikan redesain UI (Masuk, panel menempel, tab HP, kartu pemakaian LLM) | SELESAI (tanpa kuota Groq; semua uji lulus) |
| + | Tambahan: tanggal dan jam selalu WIB (formulir unggah, ekspor, batas harian) | SELESAI (tanpa kuota Groq; semua uji lulus) |
| + | Tambahan: rekam langsung dari browser (ditarik dari Fase 9 atas permintaan Hanif) | SELESAI (tanpa kuota Groq; backend/API dan waktu RQ2 tidak berubah; semua uji lulus) |
| 8 | Laporan akhir teknis | BELUM |
| 9 | Versi HP (PWA, rekam dari HP, APK) | SEBAGIAN (rekam langsung sudah dikerjakan lebih awal atas permintaan Hanif; PWA dan APK menunggu uji akhir dan Fase 8) |

## BUTUH TINDAKAN HANIF

1. **Rencana kuota uji akhir (Groq `openai/gpt-oss-120b`, reasoning low, 2 hari, ≤ ±150 ribu token/hari).** Reasoning `low` sudah final (keputusan Hanif 14 Desember, setelah uji medium; lihat bagian "Tambahan — Uji reasoning medium vs low"). `.env` tidak perlu diubah.
   - Perkiraan kebutuhan dari ukuran Fase 6: notulen ±10 ribu token per rapat 15 menit (±20 ribu untuk 30 menit) dan ±2,5 ribu per pertanyaan chatbot. Untuk 12 rekaman + 30 pertanyaan totalnya **±195–315 ribu token**. Dua hari × 150 ribu cukup bila rata-rata rekaman ±15–22 menit; bila lebih panjang, siapkan hari ke-3.
   - Saran urutan: hari 1 unggah ±6–7 rekaman; hari 2 sisa rekaman + 30 pertanyaan.
   - Pantau kartu **Pemakaian LLM hari ini** di halaman daftar rapat. `LLM_BATAS_TOKEN_HARIAN=150000` sudah saya tambahkan ke `.env`. Bila batas tercapai, notulen berstatus *Gagal* dengan pesan jelas; transkrip tetap tersimpan, jadi klik **Proses ulang** keesokan harinya tanpa transkripsi ulang.
   - Mulailah di hari yang kuotanya masih penuh. **Jangan mulai pada 14 Desember**: hari itu sudah terpakai ±115 ribu token untuk uji medium vs low.
   - Batas token per menit (8.000) dan permintaan per hari (1.000) sudah dicek dari header pada 14 Desember dan tidak berubah. Batas **token per hari** tidak dikirim lewat header. Sebelum hari uji pertama, buka https://console.groq.com/settings/limits (perlu login) dan pastikan TPD `openai/gpt-oss-120b` masih ±200 ribu. Bila berbeda, isi `GROQ_TPD=<angka>` di `.env` supaya keterangan "Batas Groq" di kartu pemakaian benar. Lalu jalankan `cd backend; .\.venv\Scripts\python.exe -m tests.manual.cek_batas_groq` (±100 token) untuk melihat batas per menit/hari terbaru.
   - Kirim pertanyaan chatbot dengan jeda ±15 detik agar waktu jawaban (RQ2) tidak ikut menunggu batas token per menit.
2. `.env` memakai `LLM_PROVIDER=groq`. `GEMINI_API_KEY` dan `GEMINI_MODEL` sudah tidak ada, jadi Gemini baru bisa dipakai lagi setelah keduanya diisi ulang. Untuk uji akhir dengan Groq, tidak perlu tindakan.
3. **Login sekarang opsional dan bawaannya mati** (`AUTH_AKTIF=false`). Untuk uji di laptop tidak perlu tindakan apa pun. Hanya bila aplikasi akan dibuka dari luar laptop (Cloudflare Tunnel, VPS, Docker): isi `AUTH_AKTIF=true` dan `SECRET_KEY` (minimal 32 karakter, cara membuatnya di `DEPLOY.md` bagian 0.2) di `.env`, lalu buat akun dengan `cd backend; .\.venv\Scripts\python.exe -m app.akun tambah <username>`.
4. **Docker tidak dipasang (keputusan Hanif).** Dockerfile dan docker-compose hanya diperiksa sintaksnya. Saat deploy ke VPS/server, jalankan `docker compose build` di sana dan kabari saya bila ada error.
5. **Uji akhir oleh tim (Hanif, Dhimas, Yobby): ikuti [`eval/PANDUAN_UJI.md`](eval/PANDUAN_UJI.md).** Ringkasnya:
   1. Kumpulkan 12 rekaman rapat (15–30 menit, dengan izin semua peserta, ±4 per jenis rapat, 1–2 berbahasa campuran) ke `data\uji\`, lalu isi `data\eval\isian\rapat.csv`. Jalankan `eval\cek_isian.py` sekali untuk menyalin template.
   2. Bagi peran per kelompok rekaman sesuai tabel di panduan bagian 3. Penguji A dan B untuk satu rapat harus dua orang berbeda.
   3. Penguji A membuat notulen manual dan menjawab pertanyaan sambil mencatat waktu. Hanif menjalankan `jalankan_sistem.py proses` lalu `tanya`. Penguji B mengoreksi dan menyetujui di aplikasi. Setelah itu jalankan `jalankan_sistem.py ambil`.
   4. Dua orang menyusun kunci jawaban secara terpisah, `lembar_penilaian.py banding-kunci` membandingkannya, dan orang ketiga menengahi.
   5. Jalankan `lembar_penilaian.py buat`. Penilai mengisi lembar Excel tanpa melihat `sumber_RAHASIA.csv`.
   6. Jalankan `hitung_metrik.py`. Bila statusnya **LENGKAP**, kabari saya "lanjut Fase 8".
6. **(Opsional, tidak menghalangi uji akhir) Coba Rekam langsung di HP sungguhan.** Yang sudah diuji baru Edge dengan mikrofon tiruan. Di HP, aplikasi harus dibuka lewat HTTPS (Cloudflare Tunnel, `DEPLOY.md` bagian a, dengan `AUTH_AKTIF=true`). Kabari saya bila ada yang aneh, terutama di iPhone/Safari.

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

## Fase 5 — Chatbot tanya jawab   Status: SELESAI (uji UI dengan LLM sungguhan dilakukan di Fase 6 dengan Groq)
Yang dibuat:
- `backend/app/indeks.py`:
  - Transkrip dipotong per ±60 detik dengan tumpang tindih ±10 detik (`CHUNK_DETIK`, `CHUNK_OVERLAP_DETIK`).
  - Embedding lokal `intfloat/multilingual-e5-small` (sentence-transformers, GPU bila ada, awalan `query:`/`passage:` sesuai model).
  - Disimpan di Chroma persisten `data/chroma` dengan metadata `rapat_id`, `mulai_detik`, `selesai_detik`. Telemetri Chroma dimatikan.
  - **Pencarian hibrida**: kemiripan vektor + BM25 (untuk nama/angka/istilah persis), digabung dengan Reciprocal Rank Fusion.
- `backend/app/chatbot.py`:
  - Potongan relevan → Gemini (structured output: `ditemukan`, `jawaban`, `sumber[] {potongan, detik, kutipan}`).
  - **Kutipan sumber diverifikasi di kode** dengan fungsi yang sama seperti notulen (`verifikasi_kutipan`, ±60 detik, cek angka). Menit dikoreksi ke segmen yang cocok.
  - Bila jawaban "ditemukan" tetapi tidak ada satu pun kutipan yang terbukti → `tanpa_sumber=true`, dan UI menampilkan peringatan merah.
  - Bila tidak ada di rekaman → "Tidak ditemukan di rekaman." (indeks kosong → LLM tidak dipanggil sama sekali).
  - `jawaban_dengan_sumber` = jawaban + "(Sumber: judul rapat, menit m:ss)", untuk dipakai di alat uji Fase 7.
- `backend/app/routes_chat.py`: `POST /api/chat` (satu rapat atau semua rapat), `POST /api/chat/{id}/waktu`, `GET /api/chat`. Error LLM → HTTP 502 dengan pesan jelas.
- Tabel `chatlog`: pertanyaan, jawaban, sumber, model, `waktu_server_detik` (pencarian + LLM + verifikasi), `waktu_tampil_detik` (diukur browser dari tombol Kirim sampai jawaban selesai digambar; RQ2).
- Antrian: tahap baru `transkripsi → indeks → notulen`. Indeks dibuat **sebelum** notulen supaya chatbot tetap bisa dipakai walau notulen gagal (mis. kuota). Kegagalan indeks tidak menghentikan notulen. Rapat lama yang belum diindeks diindeks otomatis saat server start. Ada endpoint `POST /api/rapat/{id}/indeks-ulang`. Menghapus rapat juga menghapus indeks dan riwayat chat-nya.
- Pemanasan model embedding + Chroma di latar saat server start (`PEMANASAN_EMBEDDING`).
- Frontend:
  - Tab **"Tanya rapat ini"** di halaman rapat (di samping Transkrip). Klik sumber → audio lompat ke menit itu.
  - Halaman **"Tanya semua rapat"** (`/chat`). Klik sumber → membuka `/rapat/{id}?t=detik` dan audio lompat ke menit itu.
  - Indikator "Mencari di rekaman... (n detik)", riwayat chat, "Dijawab dalam x detik".
- Penanganan kuota Gemini diperbaiki: **kuota harian** (`...PerDay...`) tidak di-retry lagi dan pesannya menyebut sisa waktu sampai kuota pulih. Untuk kuota per menit dipakai saran `retryDelay` dari Google.
- Test: `tests/test_chatbot.py` (9 test, embedding palsu + LLM palsu), 2 test kuota baru di `tests/test_notulen.py`, uji UI `tests/e2e/uji_ui_chat.py`.

Cara mencoba:
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -q
cd ..; powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# Halaman rapat → tab "Tanya rapat ini", atau menu "Tanya semua rapat"
# Uji UI tanpa memakai kuota (jawaban LLM = rekaman respons asli):
cd backend; .\.venv\Scripts\python.exe -m tests.e2e.uji_ui_chat --rapat 1 --tiruan --keluar ..\data\e2e
```

Hasil uji:
- `pytest`: **56 passed** (termasuk: pemotongan 60 detik + tumpang tindih, BM25/RRF, indeks + filter per rapat, jawaban bersumber terverifikasi, kutipan karangan → peringatan, tidak ditemukan, indeks kosong tanpa panggilan LLM, API satu/semua rapat, error 429 → 502, hapus rapat → indeks terhapus).
- **Uji nyata (e5 + Gemini `gemini-3.8-flash`) pada rapat dummy #1** (7 pertanyaan teknis yang jawabannya diketahui dari naskah dummy; bukan data penelitian):

| Pertanyaan | Thinking LOW | Thinking bawaan |
|---|---|---|
| Kapan dan di mana seminar diadakan? | benar, sumber 0:27 terbukti (53,4 s) | benar, 0:27 terbukti (25,9 s) |
| Siapa yang mengirim surat undangan … dan kapan tenggatnya? | benar (Jenny, Jumat), 0:53 (42,6 s) | benar, 0:53 (16,9 s; 1× retry 503) |
| Berapa anggaran maksimal yang disepakati? | benar (Rp6.500.000), 1:16 (30,4 s) | benar, 1:16 (31,7 s) |
| Aplikasi apa untuk formulir pendaftaran? | benar (Google Form), 1:56 (34,0 s) | benar, 1:56 (51,9 s) |
| Siapa yang memegang publikasi Instagram? | benar (Budi), 1:41 (23,7 s) | benar, 1:41 (40,6 s) |
| Berapa harga tiket masuk seminar? (tidak ada di rekaman) | "Tidak ditemukan di rekaman." (22,6 s) | **gagal: kuota harian habis** |
| When is the next meeting? (bahasa Inggris) | benar, dijawab dalam bahasa Indonesia, 2:00 (27,4 s) | **gagal: kuota harian habis** |

  Semua sumber yang dikutip berstatus terbukti (skor 100). Tidak ada jawaban karangan.
- Waktu komponen lokal: muat e5 dari cache 11,2 detik (sekali per server hidup, sekarang dilakukan saat start); pencarian pertama 1,5 detik (pemanasan CUDA); pencarian berikutnya **0,012–0,017 detik**. Indeks rapat dummy 2 menit = 3 potongan.
- **Uji UI (Playwright + Edge, mode `--tiruan`)** pada salinan data: **8/8 pemeriksaan lulus, stabil 3× berturut-turut**:
  - rapat lama terindeks otomatis saat server start (log: "Rapat 1 diindeks: 3 potongan")
  - jawaban dan sumber "▶ menit 1:16" tampil
  - waktu tampil dilaporkan ke server
  - klik sumber → `audio.currentTime` 77,5 (sumber 76,58)
  - chat semua rapat menampilkan judul rapat di sumber
  - klik sumber di halaman semua rapat → membuka `/rapat/1?t=101` dan audio di 102,8
  - pertanyaan di luar rekaman → "Tidak ditemukan di rekaman."
- **Belum diuji**: uji UI chat dengan LLM sungguhan (mode bawaan skrip) karena kuota harian habis. Akan dijalankan setelah kuota pulih (paling lambat di Fase 6).

Keputusan:
- **Hibrida vektor + BM25**: e5-small kuat untuk makna, tetapi kadang kurang tepat untuk nama orang dan angka (yang sering ditanyakan tentang rapat). BM25 menutup celah itu tanpa biaya API.
- Chat **satu putaran** (setiap pertanyaan berdiri sendiri, tanpa riwayat percakapan ke LLM). Lebih mudah diverifikasi dan lebih jujur untuk evaluasi 30 pertanyaan. Pertanyaan lanjutan perlu ditulis lengkap.
- Sumber diverifikasi dengan aturan yang sama dengan notulen, sehingga label "terbukti" berarti hal yang sama di seluruh aplikasi.
- Thinking untuk chat: `GEMINI_THINKING_LEVEL_CHAT` (kosong = sama dengan `GEMINI_THINKING_LEVEL` / bawaan model). Pada uji ini LOW dan bawaan sama-sama benar dan **tidak berbeda kecepatan** (rata-rata ±33 detik; beban server Gemini lebih menentukan). Default belum diubah; diputuskan di Fase 6 bersama thinking notulen.
- Waktu tampil diukur di browser setelah jawaban digambar (`requestAnimationFrame`) supaya mencakup jaringan + server + render, sesuai definisi "dari pertanyaan dikirim sampai jawaban tampil".

### Masalah
- Gejala: `429 RESOURCE_EXHAUSTED … Generate content requests per day limit exceeded on Free Tier … limit: 20, model: gemini-3.8-flash … Please retry in 13h47m`.
- Penyebab (pasti): kuota gratis 20 permintaan/hari per model, habis oleh uji teknis Fase 3–5 hari ini.
- Sudah dicoba: 1) retry eksponensial 5× (sampai ±40 detik) → tetap gagal karena kuota harian; 2) membaca detail error (`QuotaFailure`, `RetryInfo`) → kuota harian dikenali.
- Solusi yang dipakai: kuota harian tidak di-retry dan pesannya jelas (gagal dalam 1,3 detik, bukan ±75 detik). Uji UI chat memakai rekaman respons asli. **Keputusan kuota untuk uji akhir: lihat BUTUH TINDAKAN HANIF no. 3.**

- Gejala: skrip uji teknis berhenti dengan `sqlite3.OperationalError: no such column: rapat.selesai_pada`.
- Penyebab (pasti): skrip memakai database lama tanpa menjalankan migrasi (`init_db()` hanya dipanggil saat server start).
- Solusi yang dipakai: skrip memanggil `init_db()`. Catatan untuk Fase 7: semua skrip di `eval/` wajib memanggil `init_db()`.

- Gejala: uji UI chat mode tiruan kadang gagal di pemeriksaan indikator "Mencari di rekaman...".
- Penyebab (pasti): `time.sleep` di handler tiruan Playwright mode sinkron memblokir thread yang sama dengan pemeriksaan, sehingga jawaban sudah tampil sebelum indikator sempat dicek. Ini masalah skrip uji, bukan aplikasi.
- Sudah dicoba: 1) jeda 1,5 detik di handler → tidak stabil (1 dari 3 lulus); 2) tanpa jeda + indikator hanya diperiksa di mode LLM sungguhan → stabil 3/3.
- Solusi yang dipakai: nomor 2.

## Tambahan — LLM lewat Groq (`LLM_PROVIDER=groq`)   Status: SELESAI
Yang dibuat:
- `backend/app/llm.py` → **`GroqProvider`**, dipilih dengan `LLM_PROVIDER=groq`. Model dibaca dari `GROQ_MODEL` dan key dari `GROQ_API_KEY`.
  - Memanggil API Groq yang kompatibel OpenAI (`/openai/v1/chat/completions`) langsung dengan `httpx`.
  - **Structured output**: `response_format = json_schema` dengan `strict: true` (constrained decoding). Fungsi `skema_ketat()` mengubah skema Pydantic ke syarat mode strict: setiap objek `additionalProperties: false`, semua properti `required`, dan kata kunci `title` dibuang supaya hemat token. Hasilnya tetap divalidasi Pydantic.
  - **Penanganan batas** (dibaca dari pesan 429 Groq dan header `retry-after` / `x-ratelimit-*`):

| Kondisi | Perilaku |
|---|---|
| Batas **per menit** (RPM/TPM) | Diulang otomatis setelah jeda yang diminta server (+1 detik). Pesan: "Batas token Groq per menit tercapai (8.000 token/menit)…" |
| Kuota **permintaan per hari** (RPD) | **Tidak diulang**. Pesan menyebut batas/hari, kapan bisa dicoba lagi, dan pilihan (tunggu, ganti model, naik tier, provider lain) |
| Kuota **token per hari** (TPD) | **Tidak diulang**. Pesan menyebut token terpakai dari batas/hari, kebutuhan permintaan itu, dan kapan bisa dicoba lagi |
| 429 tanpa jenis yang dikenali | Dianggap kuota harian bila `x-ratelimit-remaining-requests = 0` atau server meminta tunggu > 120 detik; selain itu diulang |
| 413 "Request too large" (satu permintaan > batas token/menit) atau jawaban terpotong (`finish_reason=length`) | Tidak diulang dengan permintaan yang sama. Notulen **dipecah ulang otomatis** (batas per bagian dibagi dua, minimal 2.000 karakter) |
| 401 / 404 / model dihentikan / 400 lain | Langsung berhenti dengan pesan jelas (periksa `GROQ_API_KEY` / `GROQ_MODEL`) |
| 400 JSON tidak sesuai skema, 422, 498, 5xx, koneksi putus | Diulang otomatis |

  - **Batas panjang transkrip per permintaan** dihitung dari batas token per menit: `(GROQ_TPM − 4.000) × 3 karakter` = **12.000 karakter** untuk 8.000 TPM. Transkrip yang lebih panjang dipecah per bagian lalu digabung (mekanisme Fase 3). Bisa ditimpa dengan `GROQ_MAKS_KARAKTER_TRANSKRIP`.
  - Pengaturan lain: `GROQ_REASONING_EFFORT` (bawaan **low**), `GROQ_REASONING_EFFORT_CHAT`, `GROQ_MAX_COMPLETION_TOKENS` (8192), `GROQ_TPM` (8000), `GROQ_STRICT` (true). Semua dijelaskan di `.env.example`. ID organisasi Groq disensor dari log/pesan, dan API key tidak pernah dicetak.
- **Pencatatan pemakaian untuk semua provider** (Gemini, Groq, Ollama): `provider.penggunaan` menghitung permintaan (termasuk yang gagal lalu diulang), token masuk, token keluaran, dan token penalaran. Disimpan di `meta.penggunaan_llm` setiap notulen dan dikembalikan di hasil `chatbot.jawab()`. Berguna untuk Fase 7 (biaya per rapat/pertanyaan).
- `get_provider(tujuan="chat")` menggantikan parameter `thinking_level`. Chatbot memakai `*_CHAT` (`GEMINI_THINKING_LEVEL_CHAT` / `GROQ_REASONING_EFFORT_CHAT`) bila diisi.
- `/api/health` mengenali Groq (`llm_siap`). README dan `.env.example` diperbarui.
- Test: `backend/tests/test_llm_groq.py` (**40 test**, semuanya memakai **respons HTTP tiruan** lewat `httpx.MockTransport`, tanpa kuota): isi permintaan + skema strict, pencatatan token dan header, retry TPM dengan jeda server, RPD/TPD tidak diulang, 413 → dipecah, terpotong → dipecah, pemecahan ulang notulen, terjemahan error, parsing durasi Groq, pemilihan provider dari `.env`, pencatatan token Gemini.
- Skrip uji nyata `backend/tests/manual/uji_llm_nyata.py`: notulen + 7 pertanyaan dummy dengan provider dari `.env`. Hasil disimpan sebagai JSON di `data/uji_llm/`, **tidak** ke database (draf notulen Gemini di database tidak berubah). Skrip menolak rekaman dari `data/uji/`.

Cara mencoba:
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -q          # tanpa kuota
# Di .env: LLM_PROVIDER=groq, GROQ_API_KEY=..., GROQ_MODEL=openai/gpt-oss-120b
.\.venv\Scripts\python.exe -m tests.manual.uji_llm_nyata --rapat 1 --label groq-low          # memakai kuota (±12 ribu token)
.\.venv\Scripts\python.exe -m tests.manual.uji_llm_nyata --rapat 1 --reasoning medium --label groq-medium
# Aplikasi biasa: run_dev.ps1 → unggah rekaman / tanya rapat seperti sebelumnya
```

Hasil uji:
- `pytest`: **96 passed** (56 lama + 40 baru).
- **Cek dokumentasi Groq (13 Desember 2026)**: `openai/gpt-oss-120b` berstatus produksi (konteks 131.072 token, keluaran maks 65.536) dan mendukung structured output strict. Llama 3.x, Llama 4, Kimi K2, dan Qwen3-32B sudah dihentikan Groq pada 2026. Model teks yang tersedia di akun ini (`GET /models`): `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b`, `allam-2-7b`.
- **Batas akun ini (dari header respons asli, bukan hanya dokumentasi)**: `x-ratelimit-limit-requests: 1000` (permintaan/hari), `x-ratelimit-limit-tokens: 8000` (token/menit). Dokumentasi menyebut 30 permintaan/menit dan 200.000 token/hari untuk model ini. Halaman dokumentasi tidak tegas menyatakan tabelnya untuk Free atau Developer, tetapi dua angka yang bisa dicek dari header cocok. Header `x-ratelimit-reset-requests` = 1m26,4s = 86.400 detik / 1.000, jadi kuota harian **pulih bertahap** (±1 permintaan per 86 detik), bukan sekaligus tengah malam.
- **Uji error sungguhan** (tidak memakai token): nama model salah → "Model 'openai/gpt-oss-999b' tidak ditemukan di Groq (404)…" dalam 0,18 detik, 1 permintaan, tanpa retry. Key salah → "GROQ_API_KEY ditolak (401)…" dalam 0,16 detik, tanpa retry.
- **Uji 429 per menit sungguhan**: pertanyaan chatbot beruntun memicu 429 TPM 4 kali. Pesan asli Groq: `Rate limit reached for model openai/gpt-oss-120b … on tokens per minute (TPM): Limit 8000, Used 5262, Requested 3913. Please try again in 8.8125s.` Formatnya sama dengan yang diasumsikan unit test. Keempatnya diulang otomatis setelah 10–19 detik dan **berhasil pada percobaan ke-2**. Kuota harian tidak bisa diuji sungguhan tanpa menghabiskan kuota, jadi hanya diuji dengan respons tiruan berformat sama.

**Perbandingan dengan Gemini pada rapat dummy #1** (129 detik, transkrip 1.561 karakter, suara TTS; uji teknis, **bukan data penelitian**). Hasil Gemini diambil dari uji Fase 3 dan 5 (12–13 Desember) karena `GEMINI_API_KEY` sudah tidak ada di `.env`. Notulen Gemini adalah draf asli yang tersimpan di database.

Notulen:

| | Gemini `gemini-3.8-flash` (thinking bawaan) | Groq `gpt-oss-120b` (reasoning bawaan = medium) | Groq `gpt-oss-120b` (reasoning **low**) |
|---|---|---|---|
| Jumlah poin (keputusan/tugas/poin penting) | 3 / 2 / 3 | 4 / 3 / 3 | 3 / 2 / 4 |
| Terbukti (verifikasi kutipan di kode) | 8/8 | 10/10 | 9/9 |
| Seminar Sabtu 27 Februari, Aula Utama (keputusan) | ✓ | ✓ | ✓ |
| Anggaran maks Rp6,5 juta (keputusan) | ✓ | ✓ | ✓ |
| Google Form untuk pendaftaran (keputusan) | ✓ | **✗ tidak tercatat** | ✓ |
| Jenny – surat undangan – Jumat (tugas) | ✓ | ✓ | ✓ |
| Revisi anggaran – Rabu depan (tugas, penanggung jawab "tidak disebut") | ✓ | ✓ | ✓ |
| Budi memegang publikasi | poin penting | tugas | poin penting |
| Publikasi Instagram mulai minggu depan | dalam poin Budi | keputusan | poin penting |
| Rapat berikutnya Senin jam 3 sore | poin penting | keputusan | poin penting |
| Informasi di luar transkrip | tidak ada | tidak ada | tidak ada |
| Waktu proses | 153,7 s (8,8 s dengan thinking LOW) | **6,1 s** | **2,8 s** |
| Permintaan / token | 1 / tidak tercatat (pencatatan token baru ditambahkan sekarang) | 1 / 4.248 (1.594 masuk, 2.654 keluar, 1.951 di antaranya penalaran) | 1 / **2.600** (1.546 masuk, 1.054 keluar, 309 penalaran) |

Chatbot (7 pertanyaan teknis yang sama dengan Fase 5):

| Pertanyaan | Gemini LOW | Gemini bawaan | Groq bawaan | Groq low |
|---|---|---|---|---|
| Kapan dan di mana seminar diadakan? | benar (53,4 s) | benar (25,9 s) | benar (20,7 s*) | benar (12,8 s*) |
| Siapa yang mengirim surat undangan … dan tenggatnya? | benar (42,6 s) | benar (16,9 s) | benar (1,5 s) | benar (0,8 s) |
| Berapa anggaran maksimal yang disepakati? | benar (30,4 s) | benar (31,7 s) | benar (2,8 s) | benar (0,8 s) |
| Aplikasi apa untuk formulir pendaftaran? | benar (34,0 s) | benar (51,9 s) | benar (1,2 s) | benar (10,4 s†) |
| Siapa yang memegang publikasi Instagram? | benar (23,7 s) | benar (40,6 s) | benar (10,9 s†) | benar (0,8 s) |
| Berapa harga tiket masuk? (tidak ada di rekaman) | "Tidak ditemukan" (22,6 s) | gagal: kuota harian | "Tidak ditemukan" (11,2 s†) | "Tidak ditemukan" (19,8 s†) |
| When is the next meeting? | benar (27,4 s) | gagal: kuota harian | benar (0,8 s) | benar (0,8 s) |
| Token 7 pertanyaan | tidak tercatat | tidak tercatat | 10.712 (9 permintaan) | 9.525 (9 permintaan) |

\* termasuk memuat model embedding e5 (skrip berjalan sebagai proses baru; di server model ini dipanaskan saat start). † termasuk menunggu batas token per menit (429 → diulang otomatis). Tanpa dua hal itu, jawaban Groq tampil dalam **0,8–2,8 detik**. Semua sumber yang dikutip Groq berstatus **terbukti** (skor 100) dan tidak ada jawaban "tanpa sumber". Token per pertanyaan ±1.260–1.650 (rapat dummy hanya punya 3 potongan; rapat panjang atau "semua rapat" akan mengirim hingga 6 potongan, jadi tokennya lebih besar).

- **Uji pemecahan transkrip** (batas dipaksa 600 karakter → 3 bagian + 1 ringkasan gabungan, reasoning low): 15/15 terbukti, 13,9 detik, 5 permintaan (1 kena 429 TPM lalu diulang), 6.571 token. **Kelemahan**: tugas Jenny tercatat 3 kali dengan kalimat berbeda ("menindaklanjuti lewat email", "mengirim surat sebelum Jumat", "Jenny bertanggung jawab…") karena ucapan Inggris Jenny dan penegasan pemimpin rapat jatuh di bagian yang berbeda. Penghapus duplikat (kemiripan isi ≥ 90) tidak menangkap parafrase. Pada uji Gemini Fase 3 (batas 900 karakter) masalah ini tidak muncul.
- **Uji batas otomatis 12.000 karakter** pada transkrip **sintetis** (transkrip dummy diulang 8×, 12.652 karakter → 2 bagian): bagian pertama 12.177 karakter lolos tanpa 413. Groq memperkirakan "Requested 5.547" token (< 8.000), dan pemakaian nyatanya 4.628 token prompt. Total 47,8 detik, termasuk 2 kali menunggu batas per menit (12 dan 29 detik). 15/15 terbukti.
- **Kalibrasi**: transkrip ±**3,4 karakter per token**. Prompt sistem + skema notulen ±1.050 token. Keluaran notulen per bagian ±1.000–2.700 token (low–medium). Konstanta di kode (3,0 karakter/token, cadangan 4.000 token) sengaja di bawah angka ukur supaya aman.
- **Total pemakaian kuota Groq untuk seluruh uji ini**: 34 permintaan (25 berhasil, 7 ditolak 429 per menit lalu diulang, 2 uji error 404/401) dan **±42.900 token** (±21% dari 200.000 token/hari). Sisa menurut header terakhir: 977 permintaan/hari.

Keputusan:
- **`httpx` langsung, bukan SDK `groq`**: API Groq kompatibel OpenAI dan stabil. Header batas (`x-ratelimit-*`, `retry-after`) langsung terbaca. Unit test bisa memakai `httpx.MockTransport` tanpa kuota. Tidak ada dependensi baru (`httpx` sudah dipakai untuk Ollama), jadi image Docker tetap kecil.
- **Strict JSON schema** dipakai karena `gpt-oss-120b` mendukung constrained decoding, sehingga jawaban yang rusak/tidak sesuai skema seharusnya tidak terjadi. `GROQ_STRICT=false` disediakan untuk model yang hanya mendukung best-effort.
- **Kuota harian tidak pernah di-retry** (RPD/TPD), sesuai permintaan. Alasannya, permintaan ulang tidak akan berhasil dan hanya memperlambat pesan error. Pesannya memakai waktu "coba lagi" dari server, karena kuota Groq pulih bertahap.
- **Batas per bagian dihitung dari TPM, bukan dari panjang konteks model (131K)**. Akun gratis hanya 8.000 token/menit, dan satu permintaan yang perkiraannya melebihi itu langsung ditolak 413. Bila perkiraan tetap meleset (bahasa lain, tokenisasi berbeda), notulen dipecah ulang otomatis.
- **`GROQ_REASONING_EFFORT` bawaan = `low`**. Pada rapat dummy, low memakai 39% token lebih sedikit untuk notulen (2.600 vs 4.248) dan 11% untuk chatbot, 2× lebih cepat, dengan hasil yang tidak lebih buruk. Run bawaan justru melewatkan keputusan Google Form, tetapi itu hanya 1 run per pengaturan, jadi belum bisa disimpulkan. Kuota token harian adalah batas utama Groq untuk uji akhir. Keputusan ini **akan diuji ulang dengan rekaman latihan di Fase 6** (`medium` tinggal diisi di `.env`).
- `include_reasoning` tidak dikirim: untuk gpt-oss, penalaran ada di field `reasoning` terpisah, jadi `content` tetap JSON bersih. Token penalaran tetap dihitung Groq sebagai token keluaran (terlihat di `usage.completion_tokens_details.reasoning_tokens`).

### Masalah
- Gejala: `429 … on tokens per minute (TPM): Limit 8000, Used 5262, Requested 3913. Please try again in 8.8125s` saat pertanyaan chatbot dikirim beruntun.
- Penyebab (pasti): batas akun 8.000 token/menit. Satu pertanyaan memakai ±1.400 token, tetapi Groq memeriksa batas dengan **perkiraan** yang lebih besar (±3.900 untuk pertanyaan chatbot), jadi 4–5 pertanyaan per menit sudah menyentuh batas.
- Sudah dicoba: 1) retry otomatis dengan jeda dari server (+1 detik) → berhasil di percobaan ke-2 untuk keempat kejadian.
- Solusi yang dipakai: nomor 1. Akibatnya, pada pemakaian beruntun sebagian jawaban tertunda 9–19 detik. Ini perlu dicatat sebagai faktor waktu di RQ2 bila Groq dipakai untuk uji akhir: penguji sebaiknya tidak mengirim pertanyaan lebih cepat dari ±1 per 15 detik, atau waktu tunggu ini dilaporkan apa adanya.

- Gejala: perkiraan "Requested" Groq tidak sama dengan token nyata (3.913 vs ±1.400 untuk chatbot, 5.547 vs 4.628 untuk notulen).
- Penyebab (dugaan): Groq ikut memperkirakan token keluaran sebelum permintaan diproses. Cara hitungnya tidak didokumentasikan.
- Solusi yang dipakai: cadangan 4.000 token per permintaan dan 3,0 karakter/token (lebih hati-hati dari angka ukur 3,4). Bagian 12.000 karakter terbukti lolos. Bila tetap ditolak 413, notulen dipecah ulang otomatis.

- Gejala: pada pemecahan sangat kecil (600 karakter), satu tugas tercatat 3 kali dengan kalimat berbeda.
- Penyebab (pasti): ucapan yang sama (Inggris lalu ditegaskan dalam bahasa Indonesia) jatuh di bagian berbeda. Penghapus duplikat hanya menangkap kalimat yang hampir sama.
- Solusi yang dipakai: belum diubah. Dengan batas sungguhan (12.000 karakter ≈ 13–15 menit rapat) kejadiannya jauh lebih jarang. Akan diperiksa dengan rekaman latihan di Fase 6. Sementara itu notulis tetap bisa menghapus poin ganda di halaman koreksi.

- Gejala: perbandingan dengan Gemini tidak bisa dijalankan ulang hari ini.
- Penyebab (pasti): `GEMINI_API_KEY`/`GEMINI_MODEL` sudah tidak ada di `.env`.
- Solusi yang dipakai: pembanding Gemini memakai hasil Fase 3 (draf notulen asli di database) dan Fase 5 (tabel waktu dan jawaban). Kalimat lengkap dua pertanyaan Fase 5 tidak tersimpan (di laporan hanya versi singkat), jadi kalimatnya mungkin sedikit berbeda. Token Gemini waktu itu belum dicatat; mulai sekarang dicatat otomatis di `meta.penggunaan_llm`.

---

## Fase 6 — Integrasi dan perapian   Status: SELESAI
Keputusan Hanif (13 Desember 2026), dicatat apa adanya:
- Rekaman latihan: **hanya** `data/latihan/rekaman1.mp3`.
- Uji akhir memakai **Groq `openai/gpt-oss-120b`, reasoning `low`**, dijalankan dalam **2 hari**.
- Hemat kuota Groq: **maksimal ±150 ribu token per hari**.
- Perbaiki poin ganda antarbagian, misalnya dengan kemiripan embedding e5 ditambah cek penanggung jawab/tenggat.

Yang dibuat:
- **Penggabungan poin ganda antarbagian** (`backend/app/gabung.py`, baru). Untuk rapat panjang yang dipecah per bagian, poin dari bagian **berbeda** dianggap sama bila:
  - **Syarat wajib**: penanggung jawab cocok (atau salah satunya "tidak disebut"), tenggat cocok (atau salah satunya kosong), dan angka tidak bertentangan (mis. "8 juta" vs "6.500.000").
  - **Lalu salah satu terpenuhi**:
    - isi/kutipan hampir sama (rapidfuzz ≥ 90);
    - kemiripan makna e5 ≥ `GABUNG_AMBANG_TINGGI` (0,95);
    - e5 ≥ `GABUNG_AMBANG_SEDANG` (0,88) **dan** kata kunci isi banyak yang sama (≥ 50%, minimal 2 kata).
  - **Kata topik** (kata yang muncul di ≥ 20% poin rapat itu, mis. nama produk yang dibahas sepanjang rapat) tidak dihitung sebagai bukti kesamaan.
  - Poin beda kategori hanya digabung dengan bukti kuat.
  - Satu kelompok wajib cocok dengan **semua** anggotanya, jadi tidak ada rantai a≈b≈c dengan a≠c. Satu kelompok juga tidak boleh berisi dua poin dari bagian yang sama.
  - **Poin wakil** = yang terbukti dan paling lengkap. Poin lain **tidak dibuang**: disimpan di `digabung_dari` (isi, kutipan, menit, status).
  - Jika model embedding gagal dimuat, penggabungan tetap jalan dengan aturan teks saja.
  - Menggantikan penghapus duplikat lama, yang hanya menangkap kalimat yang hampir sama.
- **Pemecahan transkrip seimbang** (`pecah_transkrip`): 12.216 karakter dengan batas 12.000 kini menjadi 2 bagian ±6.100 karakter, bukan 12.000 + sisa kecil yang hampir seluruhnya daerah tumpang tindih.
- **Prompt notulen v4** (`SYSTEM_NOTULEN`), diperbaiki dengan rekaman latihan saja:
  - kutipan wajib memuat inti poin, bukan kalimat pembuka;
  - keputusan = ISI yang diputuskan, termasuk usulan yang disetujui pemimpin rapat, bukan kalimat "itu saja keputusannya";
  - ucapan "X harus/akan melakukan Y" tetap ditulis sebagai tugas walaupun diucapkan bersama keputusan;
  - setiap butir yang disebut satu per satu menjadi poin tersendiri;
  - rangkuman ulang di akhir rapat bukan poin baru;
  - basa-basi dan prosedur rapat tidak dicatat;
  - jika tidak yakin suatu hal sudah diputuskan, tulis sebagai poin penting.
- **Konteks poin bagian sebelumnya**: bagian ke-2 dan seterusnya menerima daftar singkat poin yang sudah dicatat (`- [kategori] isi`) dengan instruksi agar tidak ditulis ulang, kecuali bagian itu memutuskan atau menugaskannya.
- **Catatan pemakaian token harian** (`backend/app/kuota.py`, baru):
  - Setiap notulen dan pertanyaan chatbot dicatat di `data/penggunaan_llm.jsonl`, termasuk yang gagal di tengah jalan. File ini hanya berisi angka, tanpa isi rapat.
  - Ringkasannya tersedia di `GET /api/penggunaan-llm` dan di kartu **Pemakaian LLM hari ini** pada halaman daftar rapat.
  - `LLM_BATAS_TOKEN_HARIAN` (opsional) menolak permintaan LLM **baru** bila batas hari ini tercapai, dengan pesan jelas. Notulen menjadi *Gagal*, transkrip tetap tersimpan, dan bisa diproses ulang besok.
  - **Saya menambahkan `LLM_BATAS_TOKEN_HARIAN=150000` ke `.env`** sesuai batas Hanif.
- **UI**:
  - Setelah unggah, aplikasi langsung membuka halaman rapat (progres → notulen → chat).
  - Poin yang digabung menampilkan **"Juga disebut di m:ss · N poin serupa digabung"**. Bila dibuka, terlihat isi, kutipan, dan tombol ▶ untuk setiap penyebutan lain.
  - Panel notulen menampilkan jumlah bagian transkrip, poin yang digabung, serta permintaan dan token LLM.
  - Klik menit kini hanya menggulir **daftar transkrip**, bukan seluruh halaman, sehingga notulis tetap di poin yang sedang dibaca. Ini terutama penting di layar ponsel.
  - Judul tab per halaman, halaman 404, menu aktif ditandai, header dan tab responsif.
- `README.md`: panduan lengkap (prasyarat, instalasi, `.env`, menjalankan, cara memakai, kuota LLM, pengujian, privasi data, masalah umum).
- `.env.example`: `LLM_BATAS_TOKEN_HARIAN` dan `GABUNG_*`.
- Test baru:
  - `tests/test_gabung.py` (16 test, embedding palsu yang kemiripannya diatur per teks, data dummy): penggabungan antarbagian, tidak menggabung dalam satu bagian, konflik penanggung jawab/tenggat/angka, kemiripan sedang butuh kata kunci, kata topik diabaikan, beda kategori, tanpa rantai, wakil terbukti/lengkap + `digabung_dari`, embedding gagal, pemecahan seimbang.
  - `tests/test_kuota.py` (5 test): pencatatan notulen/chat, tetap tercatat saat gagal, batas harian, endpoint.
- `tests/manual/uji_e2e_browser.py`: uji ujung ke ujung lewat browser Edge headless (Playwright di venv terpisah, bukan dependensi aplikasi).

Cara mencoba:
```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1      # buka http://localhost:5173
cd backend; .\.venv\Scripts\python.exe -m pytest -q        # tanpa kuota
# Uji browser (memakai kuota ±6 ribu token untuk alur dummy): lihat petunjuk di awal file
#   backend\tests\manual\uji_e2e_browser.py
```

Hasil uji:
- `pytest`: **117 passed** (96 lama + 16 penggabungan + 5 kuota). `npm run lint`: 0 error. Ada 1 peringatan lama (`set-state-in-effect` di `DetailRapat.jsx`) yang tidak memengaruhi fungsi. `npm run build` berhasil.
- **Rekaman latihan** `rekaman1.mp3`: 905,96 detik (15:06), rapat organisasi berbahasa Indonesia.
  - Transkripsi **50,6 detik** (faster-whisper `large-v3-turbo`, cuda/float16, ±17,9× lebih cepat dari durasi audio).
  - Hasilnya 140 segmen dan 12.216 karakter; semua segmen terdeteksi `id`.
  - Isi rapat tidak ditulis di laporan ini karena rekaman bersifat pribadi. Di bawah, poin acuan disebut dengan kode.
- **Acuan sementara untuk memperbaiki prompt** (hasil saya membaca transkrip, **bukan kunci jawaban manusia** dan tidak dipakai sebagai angka penelitian): 3 keputusan (K1 produk, K2 pendanaan, K3 pemasaran) dan 1 tugas (T1, jabatan tertentu diminta memantau sesuatu), semuanya diucapkan pemimpin rapat di menit 10–11, lalu diulang singkat menjelang penutup.
- **Iterasi prompt pada rekaman latihan** (semua Groq `gpt-oss-120b`, dipecah 2 bagian):

| Run | Reasoning | Token | K1 sebagai keputusan | T1 sebagai tugas | Catatan |
|---|---|---|---|---|---|
| Awal (prompt Fase 3, pemecahan lama) | low | 8.636 | ✗ | ✗ | 27 poin, **semuanya** poin penting; ±7 poin basa-basi/penutup rapat |
| Prompt awal | medium | 12.310 | ✓ | ✓ | + 1 "tugas" prosedural (menyampaikan notulensi), poin penutup masih ada, K2 terlewat |
| v1 | low | 8.397 | ✓ | ✗ (jadi poin penting) | basa-basi hilang, tetapi banyak poin bagian 1 hilang |
| v2 (+ aturan kelengkapan, + konteks poin sebelumnya) | low | 9.577 | ✗ (kalimat "itu keputusannya" yang dicatat) | ✓ | poin bagian 1 kembali, rangkuman ulang tidak dicatat ganda |
| v3 (+ keputusan = ISI) | low | 9.582 | ✓ | ✗ (terlewat) | sebagian poin hilang |
| v4 (+ tugas walau diucapkan bersama keputusan) | low | 10.103 | ✓ | ✗ (jadi poin penting) | 30 poin → 25 setelah digabung |
| **v4 lewat aplikasi (hasil akhir, "Susun ulang")** | low | **9.584** | ✓ | ✓ | **22 poin, 22 terbukti**, 2 digabung, 33,7 detik |

- **Hasil akhir v4**: 1 keputusan (K1), 1 tugas (T1), dan 20 poin penting, semuanya terbukti.
  - K2 dan K3 tercatat, tetapi sebagai **poin penting** dengan kata "mempertimbangkan"/"bergantung pada", bukan sebagai keputusan.
  - Tidak ada poin basa-basi, prosedur, atau penutup rapat.
- **Penggabungan poin ganda** (diuji ulang tanpa LLM pada hasil run yang sudah ada, ditambah hasil akhir):

| Data | Poin sebelum → sesudah | Penilaian saya atas setiap penggabungan |
|---|---|---|
| Latihan v4 (run terpisah) | 30 → 25 (5 digabung) | 5 benar: rangkuman ulang dan daerah tumpang tindih |
| Latihan v3 | 21 → 15 (6 digabung) | 6 benar: rangkuman ulang |
| Latihan v2 (konteks poin sebelumnya sudah mencegah pengulangan) | 0 digabung | – |
| Latihan, hasil akhir lewat aplikasi | 24 → 22 (2 digabung) | 1 benar (ucapan di daerah tumpang tindih); 1 **diperdebatkan**: usulan di tengah rapat digabung dengan penyebutan ulangnya saat keputusan. Topiknya sama, tetapi yang kedua bagian dari keputusan. Penyebutan kedua tetap terlihat di "Juga disebut di" |
| Rapat dummy: 4 notulen dari run berbeda (Gemini, Groq medium, Groq low, Groq low dipecah 600 karakter) dianggap 4 "bagian" | 42 → 16 | Tidak ada penggabungan yang salah. Satu yang seharusnya digabung terlewat: tugas yang sama dengan kalimat sangat berbeda (kemiripan e5 0,853). Ini arah yang aman |

- **Kalibrasi kemiripan e5-small**: kemiripan antarpoin **berbeda** dalam satu rapat sudah 0,86–0,93, sedangkan parafrase poin yang sama 0,90–1,00. Rentangnya bertumpuk, jadi ambang e5 saja tidak cukup. Karena itu dipakai ambang tinggi 0,95 ditambah syarat kata kunci dan cek penanggung jawab/tenggat/angka.
- **Uji ujung ke ujung lewat browser** (Edge headless, 1366 px; LLM Groq sungguhan):
  - Alur dummy: daftar → unggah → langsung ke halaman rapat → progres → notulen 9 poin terbukti (transkripsi + notulen 11 detik) → klik ▶ menit (audio lompat, segmen transkrip disorot, halaman tidak ikut bergulir) → edit, tambah, hapus poin → Setujui (statistik "1 diedit, 1 dihapus, 1 ditambah notulis") → unduh DOCX (38 KB) dan PDF (104 KB) → tanya rapat ini (jawaban benar + 1 sumber, klik sumber → audio lompat) → tanya semua rapat (sumber "judul · menit", klik → membuka rapat di menit itu) → halaman 404 → hapus rapat uji. Hasil: **23/23 cek lulus**, tanpa error JavaScript.
  - Run pertama hanya 16/20 karena skrip uji mengecek terlalu cepat: judul tab, pengisian chat sebelum halaman berganti, dan gulir otomatis Playwright ikut terhitung. Setelah skrip diperbaiki (aplikasi tidak diubah), hasilnya 23/23.
  - Alur latihan: "Susun ulang" → selesai dalam 33 detik, termasuk 2× menunggu batas token per menit Groq (19 dan 8 detik, diulang otomatis). Info "dipecah 2 bagian · 2 poin ganda digabung · 5 permintaan LLM, 9.584 token" tampil. **3/3 cek lulus**.
  - Seluler 390 px: daftar, halaman rapat, dan chat tanpa geser horizontal; klik menit di notulen menggulir transkrip tanpa memindahkan halaman. **6/6 cek lulus**.
- **Pemakaian kuota Groq hari ini (13 Desember)**:
  - Tambahan Groq sebelum Fase 6: ±42.900 token.
  - Iterasi prompt Fase 6 (6 run di atas): 58.605 token.
  - Uji ujung ke ujung lewat aplikasi: 21.425 token (10 permintaan, 2 di antaranya ditolak batas per menit lalu diulang).
  - **Total ±122.900 token**, di bawah batas ±150 ribu/hari.
  - Catatan harian aplikasi baru mulai mencatat sejak uji ujung ke ujung, jadi kartu "Pemakaian LLM hari ini" hanya menunjukkan 21.425. Selama uji itu server dijalankan dengan batas sementara 45.000 token agar total hari ini tidak melewati 150 ribu.
- Ukuran pemakaian per tugas (Groq `gpt-oss-120b`, reasoning low):

| Tugas | Token |
|---|---|
| Notulen rapat 15 menit | ±8.400–10.100 |
| Notulen rapat dummy 2 menit | ±3.200–3.600 |
| Satu pertanyaan chatbot, satu rapat pendek | ±1.340 |
| Satu pertanyaan chatbot, semua rapat | ±2.340 |

Keputusan:
- **Penggabungan dengan aturan + e5 lokal, bukan meminta LLM menggabungkan**: tidak memakai kuota, hasilnya sama setiap kali dijalankan, bisa diuji unit, dan alasannya bisa dijelaskan. Poin yang digabung tidak dihapus diam-diam (`digabung_dari`), sesuai prinsip notulen berbukti.
- **Ambang 0,95 / 0,88 / 0,5 / 0,2** dikalibrasi hanya dengan rekaman latihan dan rapat dummy (tidak pernah dengan `data/uji/`), dan bisa diubah di `.env`. Arah yang dipilih: lebih baik ada poin ganda yang terlewat (notulis tinggal menghapus) daripada dua poin berbeda tergabung.
- **Konteks poin bagian sebelumnya** dikirim ke bagian berikutnya. Biayanya beberapa ratus token per bagian, tetapi rangkuman ulang di akhir rapat tidak lagi tercatat ganda (v2–v4).
- **Reasoning `low` tetap dipakai** sesuai keputusan Hanif. Temuan yang perlu diketahui:
  - Dengan `low`, **kategori** keputusan/tugas berubah-ubah antar-run pada rekaman yang sama: K1 tepat di 4 dari 6 run low, T1 di 2 dari 6. Informasinya hampir selalu tetap tercatat, tetapi sebagai poin penting.
  - Satu run `medium` (dengan prompt lama) menangkap K1 dan T1 sekaligus, tetapi memakai ±28% token lebih banyak. Ini hanya 1 run, jadi belum bisa disimpulkan.
  - Jika ingin mencoba: `GROQ_REASONING_EFFORT=medium` di `.env`. Seluruh uji akhir tetap harus memakai satu pengaturan yang sama.
  - **Sudah diuji 14 Desember** (bagian "Tambahan — Uji reasoning medium vs low"): medium tidak disarankan. `low` dipakai untuk uji akhir.
- **Prompt dikunci di v4** untuk menghemat kuota. Variasi antar-run lebih besar daripada perbaikan prompt yang tersisa, jadi iterasi tambahan dengan satu rekaman latihan tidak lagi informatif.
- **Batas harian aplikasi bersifat lunak**: permintaan yang sudah berjalan diselesaikan, jadi totalnya bisa sedikit melewati batas, paling banyak sebesar satu notulen. Hari kalender memakai WIB (Asia/Jakarta); sebelum perbaikan zona waktu 14 Desember, jam lokal laptop. Kuota Groq sendiri (200.000 token/hari) pulih bertahap, bukan tengah malam.

### Masalah
- Gejala: notulen latihan awal berisi 27 poin yang semuanya "poin penting", tanpa keputusan/tugas, dengan ±7 poin basa-basi dan penutup rapat.
- Penyebab (pasti):
  1. Prompt Fase 3 tidak menjelaskan bentuk keputusan dalam rapat sungguhan, misalnya pemimpin rapat yang menyetujui usulan.
  2. Pemecahan lama menghasilkan bagian ke-2 yang kecil, hampir seluruhnya daerah tumpang tindih dan penutup rapat.
- Sudah dicoba: 1) prompt v1–v4 (tabel di atas) 2) pemecahan seimbang 3) konteks poin bagian sebelumnya.
- Solusi yang dipakai: ketiganya. Sisa masalahnya adalah kestabilan kategori dengan reasoning low (lihat Keputusan).

- Gejala: penggabungan versi pertama menggabungkan dua poin **berbeda** tentang produk yang sama (kemiripan e5 0,934, kata yang sama hanya nama produk).
- Penyebab (pasti): pada rapat yang membahas satu produk, nama produk muncul di banyak poin, sehingga syarat "kata kunci sama" terpenuhi oleh kata topik.
- Sudah dicoba: 1) mengabaikan kata topik (muncul di ≥ 20% poin rapat itu) dan mewajibkan minimal 2 kata kunci sama → tidak ada lagi penggabungan salah pada semua data latihan dan dummy.
- Solusi yang dipakai: nomor 1, ditambah unit test khusus (`test_kata_topik_tidak_dihitung_sebagai_bukti_kesamaan`).

- Gejala: pada hasil akhir latihan, satu usulan digabung dengan penyebutan ulangnya saat keputusan (lihat tabel penggabungan).
- Penyebab (dugaan): isinya memang sangat mirip (kemiripan tinggi), dan model mencatat penyebutan kedua sebagai poin penting, bukan keputusan, sehingga keduanya sekategori.
- Solusi yang dipakai: belum diubah, karena memperketat ambang akan melewatkan penggabungan yang benar. Penyebutan kedua tetap terlihat dan bisa diputar lewat "Juga disebut di".

- Gejala: `429 … tokens per minute (TPM): Limit 8000 …` dua kali saat menyusun notulen latihan (2 bagian + ringkasan dalam satu menit).
- Penyebab (pasti): batas 8.000 token/menit akun gratis.
- Solusi yang dipakai: retry otomatis dengan jeda dari server (Tambahan Groq). Notulen tetap selesai dalam 33,7 detik. Rapat 30 menit akan butuh ±2–4 menit karena jeda ini.

- Gejala: perkiraan kebutuhan **uji akhir** mendekati 2 × 150 ribu token.
- Perhitungan (perkiraan dari ukuran di atas, belum diukur pada rekaman uji):
  - Notulen: 12 rekaman × ±10–20 ribu token (15–30 menit) = ±120–240 ribu.
  - Chatbot: 30 pertanyaan × ±2,5 ribu = ±75 ribu.
  - Total ±195–315 ribu token, ditambah percobaan ulang.
- Solusi yang dibutuhkan: lihat BUTUH TINDAKAN HANIF nomor 1.

---

## Tambahan — Uji reasoning medium vs low pada rekaman latihan (14 Desember)   Status: SELESAI
Yang dibuat:
- `backend/tests/manual/cek_batas_groq.py`: cek batas akun Groq terbaru dari header respons dengan 1 permintaan mini (±100 token), ditambah info model dari `GET /models` (gratis). API key tidak dicetak, ID organisasi disensor.
- `GroqProvider` sekarang juga menyimpan waktu pulih dari header di `info_batas`: `pulih_permintaan_hari` (`x-ratelimit-reset-requests`) dan `pulih_token_menit` (`x-ratelimit-reset-tokens`).
- Hasil run tersimpan di `data/uji_llm/20261214-*_latihan-v4-*.json` (tidak di-commit). Label file: low-c = `latihan-v4-low-3`, medium-2 diulang = `latihan-v4-medium-2b`. low-a = `20261213-190728_latihan-prompt4-low.json`, low-b = notulen rapat 2 di database.

Cara mencoba:
```powershell
cd backend
.\.venv\Scripts\python.exe -m tests.manual.cek_batas_groq     # ±100 token
# Memakai kuota besar (medium: 16–83 ribu token per run):
.\.venv\Scripts\python.exe -m tests.manual.uji_llm_nyata --rapat 2 --reasoning medium --tanpa-chat --label latihan-v4-medium
```

Hasil uji:

**Cek batas Groq** (14 Desember, 00.33 WIB, sebelum uji):

| Sumber | Hasil |
|---|---|
| `x-ratelimit-limit-requests` (permintaan per hari) | **1.000**, tidak berubah |
| `x-ratelimit-limit-tokens` (token per menit) | **8.000**, tidak berubah |
| `x-ratelimit-remaining-requests` | 999 sebelum uji, 977 sesudah uji. Selisih 23 sama persis dengan jumlah permintaan yang **berhasil** (1 cek + 22 notulen). 37 permintaan yang ditolak (413/429, ditambah 1× 400) tidak mengurangi sisa harian |
| `x-ratelimit-reset-requests` | 1m26,4s (sisa 999) dan 33m7,2s (sisa 977), keduanya tepat (1.000 − sisa) × 86,4 detik. Selama 17 menit uji, sisa tidak bertambah, jadi cara pemulihannya belum bisa dipastikan dari header |
| Token per hari (TPD) | **Tidak dikirim lewat header.** Halaman https://console.groq.com/docs/rate-limits menulis TPD 200K untuk `gpt-oss-120b`, tetapi tabel yang terbaca kemungkinan tabel paket Developer, jadi angka akun gratis belum terverifikasi (lihat BUTUH TINDAKAN HANIF nomor 1). Halaman itu tidak menyebut perubahan batas pada 14 Desember |
| `GET /models/openai/gpt-oss-120b` | aktif, konteks 131.072 token, keluaran maks 65.536 |

**Uji reasoning** (prompt v4, rekaman latihan 15:06 / 140 segmen, Groq `gpt-oss-120b`, alur yang sama dengan aplikasi: pemecahan, penggabungan, verifikasi):
- Acuannya sama seperti Fase 6, yaitu hasil saya membaca transkrip, **bukan kunci jawaban manusia**, dan bukan angka penelitian: K1, K2, K3 (keputusan) dan T1 (tugas).
- Dinilai pada momen keputusan (menit 10–11): ✓ = kategori benar, *poin penting* = tercatat tetapi kategorinya salah, – = tidak tercatat. Usulan yang sama di menit 6–7 tidak dihitung, karena itu masih usulan, bukan keputusannya.

| Run | K1 | K2 | K3 | T1 | Tugas prosedural (salah) | Poin | Bagian | Permintaan (ditolak) | Token (penalaran) | Waktu |
|---|---|---|---|---|---|---|---|---|---|---|
| low-a (13 Des, skrip) | ✓ | poin penting | poin penting | poin penting | 0 | 25 | 2 | 5 (2) | 10.103 (536) | 51,1 s |
| low-b (13 Des, aplikasi) | ✓ | poin penting | poin penting | ✓ | 0 | 22 | 2 | 5 (2) | 9.584 (525) | 33,7 s |
| low-c (14 Des) | ✓ | poin penting | – | poin penting | 0 | 19 | 2 | 5 (2) | 9.480 (690) | 51,0 s |
| medium-1 | ✓ | – | – | ✓ | 1 | 21 | 2 | 7 (4) | 15.798 (6.611) | 101,1 s |
| medium-2 | **GAGAL** | | | | | – | dipecah ulang sampai 2.000 karakter | 9 (8) | 7.152 (3.722) | 105,9 s |
| medium-2 diulang | ✓ | – | poin penting | ✓ | 2 | 43 | 8 | 38 (23) | **82.655** (33.216) | **588,1 s** |

| Ringkasan | low (3 run) | medium (3 percobaan, 2 berhasil) |
|---|---|---|
| K1 sebagai keputusan | 3/3 | 2/2 |
| T1 sebagai tugas | 1/3 | 2/2 |
| K2 dan K3 sebagai keputusan | 0/6 | 0/4 |
| Acuan tercatat di momen keputusan (kategori apa pun) | **11/12** | 5/8 |
| Acuan dengan kategori benar | 4/12 | 4/8 |
| Tugas prosedural yang salah | 0 | 3 |
| Token per notulen | 9.480–10.103 | 15.798–82.655 (1,7–8,7× low) |
| Waktu per notulen | 34–51 s | 101–588 s |
| Gagal | 0/3 | 1/3 |

Temuan:
- **Medium lebih stabil hanya untuk T1.** K2 dan K3 tetap tidak pernah menjadi keputusan. K2 bahkan tidak tercatat sama sekali di momen keputusan pada kedua run medium. Pola ini sama dengan run medium prompt lama pada 13 Desember (T1 benar, K2 terlewat, ada tugas prosedural).
- **Medium menambah tugas prosedural** di setiap run, misalnya membacakan notulensi, menyampaikan laporan, atau menyampaikan kendala. Di uji akhir, poin seperti ini terhitung sebagai **poin salah** (RQ1).
- **Medium terlalu mahal dan tidak stabil untuk batas akun gratis (8.000 token/menit).**
  - Medium menghasilkan rata-rata ±2.800–4.750 token keluaran per permintaan yang berhasil, sebagian besar penalaran. Low ±800, dengan penalaran hanya ±500–700 token per notulen.
  - Groq memperkirakan ukuran setiap permintaan sebelum diproses ("Requested"). Untuk medium, perkiraannya 6.000–9.074 token, sering di atas batas per menit, sehingga ditolak 413.
  - Aplikasi lalu memecah transkrip ulang (12.000 → 6.000 → 3.000 → 2.000 karakter), tetapi perkiraannya hampir tidak turun (9.074 → 8.605 → 8.510). Artinya, yang besar adalah perkiraan keluaran, bukan transkripnya.
  - Setiap pemecahan ulang mengerjakan semua bagian dari awal, sehingga tokennya menumpuk sampai 82.655 untuk rekaman 15 menit.
- **Low hari ini tetap normal**: perkiraan Groq 4.103–6.700 token, tanpa 413, ukuran sama dengan 13 Desember.

Keputusan:
- **Rekomendasi pengaturan final: `GROQ_REASONING_EFFORT=low`**, dan chatbot ikut `low` (`GROQ_REASONING_EFFORT_CHAT` dibiarkan kosong). `.env` sekarang sudah begitu, jadi tidak ada yang perlu diubah. Alasannya:
  1. **Kuota**: dengan medium, 12 rekaman 15–30 menit butuh paling sedikit ±190–380 ribu token hanya untuk notulen, dan bisa jauh lebih besar bila terjadi pemecahan ulang. Ini tidak muat di rencana 2 hari × 150 ribu.
  2. **RQ2**: waktu proses medium 101–588 detik dan tidak bisa diperkirakan, sedangkan low 34–51 detik.
  3. **RQ1**: keuntungan medium (T1) diimbangi kerugiannya (K2 hilang, tugas prosedural salah). Low hampir selalu mencatat informasinya (11/12); kelemahannya ada di kategori.
- **Konsekuensi untuk Fase 7**: metrik RQ1 dipisah menjadi "poin tercatat (apa pun kategorinya)" dan "kategori benar", supaya kelemahan kategori low terlihat jujur tanpa menutupi kelengkapannya.
- **Run medium ke-4 tidak dijalankan.** Medium sudah dicoba 3 kali sesuai permintaan (2 berhasil, 1 gagal). Pemakaian hari itu sudah ±115 ribu token, dan satu run medium bisa memakan 16–83 ribu, sehingga bisa melewati batas 150 ribu/hari. Hasil run ke-4 juga tidak akan mengubah rekomendasi, karena masalah kuota dan waktu medium tetap ada apa pun hasil kategorinya.
- **Satu run low tambahan (low-c, 9.480 token)** dijalankan supaya pembanding low juga 3 run dengan prompt v4, sekaligus memastikan low tetap lancar hari itu.

### Masalah
- Gejala: medium-2 gagal dengan pesan `Batas token Groq per menit tercapai (8.000 token/menit)… (sudah dicoba 5 kali)`.
  - Sebelumnya terjadi 3× `413 Request too large … Limit 8000, Requested 9074` (lalu 8.605 dan 8.510) dan 4× 429 TPM.
  - Ada juga 1× `400 json_validate_failed: … expected object, but got array`. Model mengeluarkan array JSON walaupun strict aktif; Groq menolaknya dan aplikasi mengulang otomatis.
- Penyebab:
  - (pasti) Perkiraan Groq untuk satu permintaan medium mendekati atau melebihi 8.000 token/menit, sehingga setiap permintaan butuh jendela satu menit yang hampir kosong.
  - (dugaan) Groq ikut memperkirakan token keluaran, dan perkiraan itu besar untuk medium. Cara hitungnya tidak didokumentasikan.
- Sudah dicoba: 1) mengulang medium-2 setelah jendela per menit kosong → berhasil, tetapi 82.655 token dan 588 detik.
- Solusi yang dipakai: tetap `low`. Kode pemecahan tidak diubah karena masalah ini hanya muncul pada medium.
- Perbaikan yang mungkin (belum dikerjakan, tidak perlu selama memakai low):
  - hentikan pemecahan ulang bila perkiraan 413 hampir tidak turun;
  - simpan hasil bagian yang sudah selesai agar tidak dikerjakan ulang.

Pemakaian kuota Groq 14 Desember (uji ini): **115.085 token** di `data/penggunaan_llm.jsonl` (59 permintaan, termasuk yang ditolak), ditambah ±100 token cek header. Rinciannya: medium-1 15.798, medium-2 gagal 7.152, medium-2 diulang 82.655, low-c 9.480.

## Fase 6b — Fleksibel untuk di-deploy   Status: SELESAI (Docker hanya diperiksa sintaksnya, tidak dijalankan)
Keputusan final dari Hanif (14 Desember), dicatat di sini dan tidak diubah lagi:
1. LLM final: **Groq `openai/gpt-oss-120b`, reasoning `low`** (chatbot juga `low`).
2. **Docker Desktop tidak dipasang.** Dockerfile dan docker-compose (CPU dan GPU) dibuat tanpa dijalankan, cukup diperiksa sintaksnya.
3. Kuota hari ini ≤ ±10 ribu token Groq. Semua uji yang tidak wajib memanggil API memakai respons tiruan.

Yang dibuat:
- **STT cloud Groq** (`STT_PROVIDER=groq`, `backend/app/stt_groq.py`, model `whisper-large-v3-turbo`):
  - Audio diubah ke FLAC 16 kHz mono. Bila lebih dari `GROQ_STT_MAKS_MB` (24 MB ≈ ±15 menit), dipecah per waktu dengan tumpang tindih 5 detik. Setiap segmen hanya diambil dari potongan yang memuat titik tengahnya, jadi tidak ada segmen ganda.
  - Nama bahasa dari Groq (`Indonesian`) diubah ke kode ISO (`id`).
  - **Pemulihan celah:** bagian audio ≥ `GROQ_STT_CELAH_DETIK` (8 detik) tanpa segmen dikirim ulang sekali dengan bahasa potongan itu. Kata yang berulang di sambungan dibuang (lihat Masalah).
  - Segmen dengan `no_speech_prob` > 0,6 dan `avg_logprob` < −1 dibuang (halusinasi di bagian hening).
  - Error dibedakan: key ditolak (401), model tidak ada (404), file terlalu besar (413), batas per menit (menunggu otomatis ≤ 90 detik), batas detik audio per jam/hari (gagal dengan pesan kapan bisa dicoba lagi), 5xx dan putus koneksi (diulang dengan jeda bertambah). API key tidak pernah masuk pesan error.
  - Format segmen sama dengan Whisper lokal: `{id, mulai_detik, selesai_detik, teks, bahasa}`.
- **Login** (`backend/app/auth.py`, `backend/app/akun.py`, `frontend/src/pages/Masuk.jsx`):
  - Sandi di-hash **scrypt** (pustaka standar Python, garam per akun). Sesi memakai token acak di **cookie `notulen_sesi`** (HttpOnly, SameSite=Lax, `Secure` di produksi). Database hanya menyimpan HMAC token, bukan tokennya.
  - **Semua endpoint data dan audio wajib login.** Yang terbuka hanya `/api/health` dan `/api/auth/*`.
  - Blokir sementara 5 menit setelah 5 kali salah sandi per username. Pesan sama untuk username tidak dikenal dan sandi salah, dan waktu jawabnya disamakan.
  - Akun dibuat oleh pengelola lewat `python -m app.akun tambah|ganti-sandi|hapus|daftar`. Tidak ada halaman pendaftaran.
  - Frontend: halaman Masuk. Bila sesi habis (401), aplikasi kembali ke halaman Masuk tanpa mengubah alamat, jadi setelah masuk halaman yang tadi dibuka langsung tampil. Nama akun dan tombol **Keluar** ada di header.
- **Mode produksi** (`APP_MODE=produksi`, `run_prod.ps1`):
  - Frontend hasil build dilayani FastAPI di **satu port** (aset di `/assets`, alamat lain jatuh ke `index.html`; `api/...` yang tidak dikenal tetap 404 JSON). Akses file di luar folder build ditolak.
  - `/docs` dan `/openapi.json` dimatikan. Header `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`.
  - CORS mati kecuali `CORS_ORIGINS` diisi. `SECRET_KEY` wajib (≥ 32 karakter); tanpa itu aplikasi menolak start.
  - Di dev, `SECRET_KEY` dibuat otomatis di `DATA_DIR/.secret_key`.
  - `DATA_DIR`, `DATABASE_URL`, `FRONTEND_DIST` dibaca dari `.env`.
- **Docker**: `Dockerfile` (2 tahap: build frontend `node:24-slim` → `python:3.11-slim` + ffmpeg; `ARG TORCH_INDEX=cpu|cu128`; user non-root; data dan cache model di volume `/data`; HEALTHCHECK), `.dockerignore` (`.env`, `data/`, audio, tes, `eval/` tidak masuk image), `docker-compose.yml` (CPU), `docker-compose.gpu.yml` (tambahan GPU NVIDIA).
- **`DEPLOY.md`**: (a) laptop + Cloudflare Tunnel, (b) VPS tanpa GPU + STT Groq + Caddy HTTPS, (c) server GPU + NVIDIA Container Toolkit, ditambah pembuatan `SECRET_KEY`, akun, cadangan, pembaruan, dan masalah umum.
- Alat uji: `tests/test_auth.py` (12), `tests/test_produksi.py` (7), `tests/test_stt_groq.py` (20, semua dengan respons tiruan), `tests/manual/uji_e2e_login.py` (browser, tanpa LLM), `tests/manual/uji_stt_groq.py` (API Groq sungguhan, 0 token LLM), `tests/manual/cek_docker.py`. Test lama ikut masuk lewat `tests/bantuan.py`. Skrip UI lama (`tests/e2e/`, `uji_e2e_browser.py`) membaca `E2E_USER`/`E2E_SANDI`.
- `CLAUDE.md`: Fase 9 (versi HP: PWA, rekam dari browser HP, opsi APK Capacitor) ditambahkan sesuai permintaan, dikerjakan setelah uji akhir dan Fase 8. `PROMPT_CLAUDE_CODE.md` tidak saya ubah, karena isinya memang sudah berbeda dari `CLAUDE.md` sejak sebelumnya.

Cara mencoba:
```powershell
# Buat akun (sandi ditanyakan, tidak tampil)
cd backend; .\.venv\Scripts\python.exe -m app.akun tambah hanif; cd ..
# Dev seperti biasa (http://localhost:5173 → halaman Masuk)
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
# Mode produksi satu port (butuh SECRET_KEY di .env; skrip memberi tahu cara membuatnya)
powershell -ExecutionPolicy Bypass -File .\run_prod.ps1 -Build      # http://127.0.0.1:8000
# Uji
cd backend
.\.venv\Scripts\python.exe -m pytest -q                        # tanpa kuota API
.\.venv\Scripts\python.exe -m tests.manual.uji_e2e_login       # browser, mode produksi + login, tanpa LLM
.\.venv\Scripts\python.exe -m tests.manual.cek_docker          # sintaks Docker tanpa Docker
.\.venv\Scripts\python.exe -m tests.manual.uji_stt_groq --lokal  # STT Groq sungguhan pada audio dummy (detik audio, 0 token LLM)
```
Untuk memakai STT Groq di aplikasi: `STT_PROVIDER=groq` di `.env`. `.env` Hanif tidak saya ubah; bawaannya tetap `local` (GPU laptop).

Hasil uji:
- **pytest: 156 lulus** (39 baru). Frontend: `npm run lint` hanya peringatan lama di `DetailRapat.jsx`, `npm run build` berhasil.
- **Login dan proteksi endpoint** (`test_auth.py`): setiap endpoint `/api` dari OpenAPI selain yang publik mengembalikan 401 tanpa login (20 endpoint, termasuk audio dan ekspor). Diuji juga: atribut cookie, database hanya berisi HMAC, keluar membuat token lama tidak berlaku, sesi kedaluwarsa, cookie palsu, blokir per username (username lain tidak ikut terblokir), akun nonaktif, alur CLI akun, `SECRET_KEY` wajib di produksi.
- **Mode produksi** (`test_produksi.py`): satu port + fallback SPA + aset, path traversal ditolak, `/docs` mati, cookie `Secure` + header keamanan, pesan jelas bila frontend belum di-build atau `SECRET_KEY` kosong, CORS hanya untuk origin yang didaftarkan.
- **Uji browser mode produksi** (`uji_e2e_login.py`, Edge headless, salinan rapat dummy di folder sementara, port 8011): **21/21 cek lulus**.
  - Alamat langsung `/rapat/N` dilayani; tanpa login tampil halaman Masuk dan API/audio 401; `/docs` tertutup.
  - Sandi salah memberi pesan jelas dan sandi dikosongkan. Setelah masuk, halaman yang tadi dibuka langsung tampil.
  - Cookie `httpOnly: true, sameSite: Lax, secure: true` dan tidak terbaca JavaScript.
  - Audio diputar dengan cookie dan melompat ke menit yang diklik. Setujui lalu unduh DOCX lewat tautan (cookie ikut terkirim).
  - Muat ulang tetap masuk; sesi dihapus → kembali ke Masuk; Keluar → API 401 dan cookie terhapus. Halaman Masuk di lebar HP 390 px tidak bergeser horizontal; tidak ada error JavaScript.
- **STT Groq sungguhan** (audio dummy 129,1 detik, naskah TTS sebagai acuan; label `dummy`):

| | Groq (kode final) | Whisper lokal (GPU) |
|---|---|---|
| Segmen | 24 | 25 |
| Waktu | 1,2 detik (±109× real time), 2 permintaan | 12,7 detik (termasuk memuat model) |
| Akhir segmen terakhir | 127,6 s | 127,6 s |
| Kemiripan teks dengan naskah (0–100) | 96,2 | 96,6 |
| Kemiripan Groq vs lokal | 99,4 | |

  - Permintaan pertama berhenti di 114,6 s. Celah 114,6–129,1 s dikirim ulang dengan `language=id` dan menghasilkan 2 segmen; tidak ada kata ganda di sambungan.
  - Header Groq untuk Whisper: `x-ratelimit-limit-requests` **2.000** permintaan/hari. Batas detik audio per jam/hari (ASH/ASD) tidak dikirim lewat header. Dokumentasi Groq menulis 7.200 detik/jam dan 28.800 detik/hari serta 25 MB per file untuk akun gratis, tetapi seperti TPD LLM, angka itu belum saya verifikasi untuk akun ini.
- **Docker** (tidak dijalankan, keputusan nomor 2):
  - `cek_docker.py`: kedua file compose dan gabungannya **valid terhadap skema resmi compose-spec**. Dockerfile diperiksa: instruksi dikenal, bentuk JSON `CMD`/`HEALTHCHECK` benar, variabel yang dipakai sudah dideklarasikan (`ARG`/`ENV`) per tahap, sumber `COPY` ada dan tidak dikecualikan `.dockerignore`, `--from` merujuk tahap yang ada. **HASIL: LULUS.**
  - Uji negatif pemeriksa: dari 7 kesalahan yang sengaja saya tanam di salinan file, **6 tertangkap**. Yang lolos: nilai `restart` yang salah, karena skema hanya memeriksa tipenya (teks), bukan isinya.
  - `pip install --dry-run` untuk Linux (`manylinux`, Python 3.11) berhasil menyusun **128 paket** dari `requirements.txt` + torch 2.11.0 `cpu` (torch tetap versi CPU). Wheel torch 2.11.0 `cpu` dan `cu128` untuk Linux cp311 tersedia. Tag `python:3.11-slim` dan `node:24-slim` ada. `package-lock.json` memuat binding native Linux untuk build frontend.
- **Pemakaian Groq hari ini untuk Fase 6b: 0 token LLM** (semua uji memakai respons tiruan). STT Groq: ±10 permintaan, ±840 detik audio (audio dummy 129 detik, beberapa kali).

Keputusan:
- **`STT_PROVIDER=gemini` tidak diimplementasikan.** Akun gratis Gemini hanya ±20 permintaan/hari, data akun gratis dipakai Google untuk pelatihan, dan LLM final sudah Groq. Pilihan itu memberi pesan jelas; interface tetap terbuka bila nanti dibutuhkan.
- **Groq: bahasa per segmen = bahasa per potongan.** Groq hanya mengembalikan satu bahasa per permintaan. Kalimat Inggris di rapat berbahasa Indonesia tetap berlabel `id`, sedangkan Whisper lokal mendeteksi bahasa per segmen. Metrik per bahasa rapat di Fase 7 memakai bahasa rapat dari kunci jawaban, bukan label segmen, jadi tidak terpengaruh. Bila uji akhir memakai Whisper lokal (bawaan `.env` sekarang), label per segmen tetap tersedia.
- **Cookie, bukan header Authorization**, karena `<audio src>`, tautan unduh DOCX/PDF, dan `navigator.sendBeacon` (pencatatan waktu notulis) tidak bisa mengirim header. CSRF ditahan `SameSite=Lax` (cookie tidak ikut di POST dari situs lain), dan tidak ada endpoint GET yang mengubah data.
- **scrypt dari pustaka standar**, jadi tidak ada dependensi baru. **Token sesi disimpan sebagai HMAC**, jadi salinan database yang bocor tidak bisa dipakai untuk masuk.
- **Blokir per username, bukan per IP.** Di balik Cloudflare Tunnel atau reverse proxy, semua permintaan terlihat dari IP yang sama. Risikonya, orang yang tahu username bisa memblokirnya selama 5 menit. Itu bisa diterima untuk aplikasi tim kecil.
- **Port Docker hanya `127.0.0.1:8000`.** Akses dari internet wajib lewat HTTPS (Caddy atau Cloudflare Tunnel), karena cookie `Secure` tidak terkirim lewat HTTP biasa.
- **Satu Dockerfile untuk CPU dan GPU** (`ARG TORCH_INDEX`), supaya tidak ada dua resep yang bisa berbeda. Versi GPU adalah file tambahan compose, bukan file terpisah.

### Masalah
- Gejala: STT Groq **membuang ±14 detik terakhir** audio dummy (3 kalimat Indonesia setelah satu kalimat Inggris). Segmen terakhir berakhir di 114,6 s dari 129,1 s, tanpa error.
- Penyebab (dugaan): model berhenti setelah pergantian bahasa Inggris → Indonesia di dekat akhir audio. Whisper lokal dengan file yang sama tidak mengalaminya.
- Sudah dicoba:
  1) Memecah audio → tetap hilang.
  2) Mengirim bagian ekor saja (deteksi otomatis) → terdeteksi bahasa Inggris dan kalimat Indonesia tetap hilang.
  3) Seluruh file dengan `language=id` → tetap berhenti sebelum akhir.
  4) Bagian ekor dengan `language=id` → ketiga kalimat kembali.
- Solusi yang dipakai: **deteksi celah tanpa segmen** (≥ 8 detik, di tengah maupun di ujung) lalu kirim ulang bagian itu sekali dengan bahasa potongan tersebut. Segmen tambahan hanya diterima bila titik tengahnya di dalam celah.
  - Percobaan pertama menghasilkan kata ganda di sambungan ("…for this event." lalu "event. Setuju, …"). Ditambahkan `buang_ulangan` (membuang ≤ 4 kata awal yang sama dengan akhir segmen sebelumnya), lalu diuji ulang dengan API sungguhan: tidak ada kata ganda.
  - Keterbatasan: pemulihan hanya untuk celah ≥ 8 detik. Kalimat pendek yang hilang di tengah tidak terdeteksi.

- Gejala: menjalankan `hadolint.exe` dan `docker-compose.exe` (biner unduhan untuk memeriksa Docker tanpa Docker Desktop) **ditolak oleh pengaman izin** Claude Code.
- Penyebab (pasti): biner unduhan dari internet tidak boleh dijalankan tanpa persetujuan.
- Sudah dicoba: 1) hadolint → ditolak. 2) docker-compose → ditolak. Biner itu langsung saya hapus, dan tidak dicoba ulang.
- Solusi yang dipakai: pemeriksa Python sendiri (`tests/manual/cek_docker.py`, skema resmi compose-spec + aturan Dockerfile). Keterbatasannya ada di Hasil uji: nilai yang salah tetapi bertipe benar, seperti `restart`, tidak tertangkap. **Kepastian akhir baru ada setelah `docker compose build` dijalankan di mesin yang punya Docker** (VPS/server saat deploy).

- Gejala: setelah login diwajibkan, test lama gagal `401 Silakan masuk terlebih dahulu.`
- Solusi: `tests/bantuan.py` membuat akun `penguji.dummy` dan login di setiap `TestClient`.

- Gejala: `Datetime values must have timezone information` saat membersihkan sesi kedaluwarsa.
- Penyebab (pasti): kolom waktu SQLModel versi ini wajib bertimezone.
- Solusi: perbandingan memakai waktu UTC bertimezone.

## Tambahan — Login opsional (`AUTH_AKTIF`)   Status: SELESAI
Permintaan Hanif: login dibuat opsional lewat `.env`. `AUTH_AKTIF=false` menjadi bawaan untuk dev dan uji di laptop; `true` mengaktifkan login. Kode login tetap dipertahankan.

Yang dibuat:
- `AUTH_AKTIF` di `backend/app/config.py` (bawaan `false`).
  - `false`: `wajib_login` selalu lolos, dan `GET /api/auth/saya` menjawab `{"username": null, "auth_aktif": false}`. Frontend lalu langsung membuka halaman tanpa halaman Masuk, dan nama akun serta tombol **Keluar** disembunyikan. `/api/health` ikut menampilkan `auth_aktif`.
  - `true`: perilaku Fase 6b tidak berubah.
- **Pengaman produksi + `AUTH_AKTIF=false`** (`HanyaLokal` di `backend/app/main.py`):
  - Saat start, log menampilkan peringatan berbingkai: login mati, siapa pun yang bisa membuka aplikasi bisa melihat semua rekaman, dan cara mengaktifkan login.
  - Hanya permintaan **langsung dari 127.0.0.1 / ::1** yang dilayani. Yang lain mendapat 403 dengan pesan jelas, dan setiap penolakan dicatat di log.
  - Permintaan dari 127.0.0.1 yang membawa header proxy (`X-Forwarded-For`, `Forwarded`, `X-Real-IP`, `CF-Connecting-IP`, `CF-Ray`, ...) juga ditolak. Alasannya, Cloudflare Tunnel dan Caddy terhubung ke aplikasi **dari 127.0.0.1**, jadi tanpa cek header itu, tunnel akan membuka aplikasi tanpa login ke internet. Klien yang memalsukan header hanya membuat permintaannya sendiri ditolak.
  - `SECRET_KEY` tidak diwajibkan bila login mati.
- `run_prod.ps1` membaca `AUTH_AKTIF`. Bila login mati, skrip menampilkan peringatan dan tidak meminta `SECRET_KEY` atau akun.
- `docker-compose.yml` selalu mengisi `AUTH_AKTIF=true`. Di dalam container, 127.0.0.1 hanya container itu sendiri, jadi produksi tanpa login di Docker tidak bisa dibuka sama sekali.
- Skrip uji UI lama (`tests/e2e/masuk.py`, `tests/manual/uji_e2e_browser.py`) melewati login bila server menjawab `auth_aktif: false`.
- README, DEPLOY.md, `.env.example` diperbarui.

Cara mencoba:
```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1       # bawaan: langsung terbuka, tanpa halaman Masuk
# Login: AUTH_AKTIF=true di .env, buat akun (python -m app.akun tambah <username>), jalankan ulang
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.manual.uji_e2e_login    # browser: produksi dengan dan tanpa login
```

Hasil uji:
- **pytest: 165 lulus** (9 baru).
  - Login mati: semua endpoint `/api` terbuka tanpa cookie; `saya` dan `health` melaporkan `auth_aktif: false`.
  - Produksi tanpa login: dari 127.0.0.1 terbuka dan peringatan muncul di log. Dari IP lain, halaman, API, audio, aset, dan POST semuanya 403.
  - Dari 127.0.0.1 dengan header proxy/tunnel (6 variasi): 403.
  - Deteksi loopback (`127.x`, `::1`, `::ffff:127.0.0.1` diterima; IP LAN, Docker bridge, dan link-local ditolak).
  - Produksi dengan login dan dev tanpa login tidak dibatasi IP.
  - Test login Fase 6b menyalakan `AUTH_AKTIF=true` sendiri. `conftest.py` mengunci bawaan `false`, jadi isi `.env` tidak memengaruhi test.
- **Uji browser `uji_e2e_login.py`: 32/32 lulus**.
  - 21 cek mode login seperti Fase 6b, lalu 11 cek mode tanpa login.
  - Tanpa login: halaman rapat langsung terbuka tanpa halaman Masuk, tombol Keluar tidak ada, tidak ada cookie sesi, audio termuat, daftar rapat tampil, dan API dari 127.0.0.1 menjawab 200.
  - Permintaan dengan `X-Forwarded-For` dan `CF-Connecting-IP` ditolak 403. Log berisi peringatan start dan catatan penolakan. Tidak ada error JavaScript.
- **`run_prod.ps1` sungguhan** (data sementara, port 8012, tanpa `AUTH_AKTIF` dan `SECRET_KEY`):
  - Skrip dan log menampilkan peringatan; `health` menjawab `auth_aktif: false`.
  - `/api/rapat` dari 127.0.0.1 menjawab 200, dengan `X-Forwarded-For` menjawab 403, dan halaman utama tampil.
  - Log uvicorn menunjukkan uvicorn mengganti alamat klien menjadi IP dari `X-Forwarded-For` (198.51.100.9). Ini membuktikan cek header memang dibutuhkan untuk koneksi lewat proxy di 127.0.0.1.
- `cek_docker.py`: LULUS. Frontend lint hanya peringatan lama, build berhasil.
- Pemakaian Groq: **0 token**.

Keputusan:
- **Pengaman berdasarkan alamat koneksi + header proxy**, bukan konfigurasi host saja. `run_prod.ps1` memang hanya mendengarkan 127.0.0.1, tetapi Cloudflare Tunnel dan Caddy di mesin yang sama tetap bisa meneruskan permintaan dari internet. Cek header proxy menutup celah itu.
- **Docker selalu `AUTH_AKTIF=true`.** Produksi tanpa login di container tidak berguna (127.0.0.1 hanya container itu sendiri), dan Docker dipakai untuk server yang dibuka ke internet.
- **`POST /api/auth/masuk` tetap berfungsi walau login mati.** Kode login dipertahankan dan tidak ada tombolnya di frontend, jadi endpoint ini tidak memberi akses tambahan.

### Masalah
- Gejala: cek "rapat dummy ada di daftar" pada mode tanpa login gagal di percobaan pertama (31/32).
- Penyebab (pasti): uji memeriksa daftar sebelum daftar selesai dimuat (`is_visible` tidak menunggu), bukan masalah aplikasi.
- Solusi: uji menunggu sampai 10 detik dengan `expect(...).to_be_visible`. Hasilnya 32/32.

---

## Fase 7 — Alat pengujian (A: manual vs B: sistem)   Status: SELESAI (alat dan panduan; data uji dan penilaian menunggu tim)
Yang dibuat:
- `eval/template/`: template isian kosong (header saja).
  - Yang diminta CLAUDE.md: `kunci_jawaban.csv`, `pertanyaan.csv`, `notulen_manual.csv`, `waktu_manual.csv`.
  - Tambahan: `rapat.csv` dan `jawaban_manual.csv` (lihat Keputusan).
- `eval/cek_isian.py` (+ `umum.py`, `isian.py`): menyalin template ke `data/eval/isian/` dan memeriksa isian. Semua kesalahan dilaporkan sekaligus.
  - Pemeriksaan: kolom, `izin_peserta = ya`, jenis rapat/poin, tanggal, file audio di `data/uji/`, nomor pertanyaan, kunci ganda, rapat yang dirujuk, dan durasi.
  - Isian bisa `.csv` (pemisah koma atau titik koma, UTF-8 atau ANSI dari Excel) atau `.xlsx`.
  - Format waktu yang diterima: `754`, `12:34`, `1:02:03`, `12m34s`, `2 menit 5 detik`.
- `eval/jalankan_sistem.py proses | tanya | ambil | status`: menjalankan B lewat API aplikasi yang menyala, jadi semua waktu tercatat seperti pemakaian biasa.
  - `proses` mengunggah rekaman satu per satu dan menunggu notulen selesai. Rapat yang gagal diproses ulang sekali. Bila kuota harian habis, skrip berhenti rapi.
  - `tanya` mengirim pertanyaan dengan jeda 15 detik dan mengukur waktu dari kirim sampai jawaban diterima. Waktu tunggu batas Groq disimpan per pertanyaan.
  - `ambil` menyimpan notulen draf asli sistem dan versi yang disetujui, plus `waktu_sistem.csv`.
  - Semua perintah bisa dihentikan dan dilanjutkan; yang sudah selesai tidak diulang dan tidak memakai kuota lagi.
- `eval/lembar_penilaian.py buat`: lembar penilaian Excel tersamar.
  - Isinya poin A, B draf, dan B final, plus jawaban A dan B, diacak tanpa kolom sumber. Poin yang teksnya sama cukup dinilai sekali.
  - Kolom keputusan memakai dropdown (`cocok/salah/tidak_ada`, `benar/salah`). Sheet Petunjuk berisi aturan penilaian, dan sheet Kunci sebagai rujukan.
  - Peta sumber disimpan terpisah di `sumber_RAHASIA.csv`. Lembar yang sudah berisi penilaian tidak ditimpa tanpa `--timpa`.
  - Saran pencocokan: bawaannya e5 lokal (tanpa kuota); bisa juga `teks` (rapidfuzz), `llm` (memakai kuota), atau `tidak`. Kolom keputusan selalu diisi manusia.
- `eval/lembar_penilaian.py banding-kunci`: membandingkan kunci dua penyusun untuk penengah (status `mirip`, `jenis beda`, `periksa`, `hanya penyusun 1/2`).
- `eval/hitung_metrik.py`: menghasilkan `data/eval/hasil/hasil_metrik.md` (tabel RQ / Metrik / A: manual / B: sistem siap tempel), `hasil_metrik.json`, `per_rapat.csv`, dan 4 grafik PNG.
  - Hasil dipecah per jenis rapat, per bahasa rapat, dan per jenis poin.
  - Status **LENGKAP / BELUM LENGKAP** ditulis beserta daftar data yang kurang.
  - Bila isian berlabel dummy, tabel dan grafik diberi tanda **DATA DUMMY — BUKAN HASIL UJI**.
- `eval/PANDUAN_UJI.md`: langkah untuk tim. Isinya aturan, rotasi peran per kelompok rekaman, urutan kerja, cara mengisi setiap template, aturan stopwatch penguji A, rencana kuota, cara menilai, cara membaca hasil, dan tabel masalah.
- `eval/contoh_dummy/isian/`: 3 rapat contoh berlabel dummy untuk unit test.
- Instrumentasi di aplikasi (untuk RQ2):
  - Waktu menunggu batas per menit Groq dicatat terpisah: `LLMError.karena_batas`, `Penggunaan.tunggu_batas_detik`, `HasilTranskripsi.tunggu_batas_detik`.
  - Kolom DB baru: `rapat.waktu_indeks_detik`, `rapat.tunggu_batas_stt_detik`, `rapat.tunggu_batas_notulen_detik`, dan `chatlog.tunggu_batas_detik`. Kolom ini ditambahkan otomatis ke DB lama.
  - `GET /api/rapat/{id}/notulen?draf=true` ikut mengembalikan draf asli sistem.
- Test: `backend/tests/test_eval.py` (10 test) dan `backend/tests/test_tunggu_batas.py` (5 test). Fixture `jeda` dipindahkan ke `conftest.py`.

Cara mencoba:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r ..\eval\requirements.txt   # sudah terpasang
.\.venv\Scripts\python.exe -m pytest tests\test_eval.py tests\test_tunggu_batas.py
cd ..
backend\.venv\Scripts\python.exe eval\cek_isian.py      # mulai uji akhir: lihat eval\PANDUAN_UJI.md
```

Hasil uji:
- **pytest: 180 lulus** (15 baru). Semua memakai STT, LLM, dan embedding tiruan; tidak ada panggilan API.
- **Alur lengkap dengan data dummy** (`test_alur_lengkap_dummy`):
  - `proses` 3 rapat (STT tiruan, rekaman nada sintetis); dijalankan ulang tanpa unggah ulang dan tanpa panggilan LLM baru.
  - `tanya` 4 pertanyaan (satu lintas rapat, satu yang jawabannya tidak ada).
  - Koreksi dan persetujuan penguji B disimulasikan lewat API yang sama dengan halaman web, termasuk laporan waktu aktif per 120 detik. Lalu `ambil`.
  - Lembar dibuat: 15 baris poin dari 21 poin (7 A, 7 B draf, 7 B final; 6 poin yang tidak diubah notulis dinilai sekali), 8 jawaban, tanpa kolom sumber.
  - Penilaian manusia disimulasikan, lalu `hitung_metrik` dijalankan.
  - Semua angka sama dengan hitungan manual:
    - A: tercatat 6/7 (85,7%), kategori benar 5/7 (71,4%), salah 1.
    - B final: tercatat 7/7, kategori benar 6/7, salah 0.
    - B draf: tercatat 6/7, kategori benar 5/7, salah 1.
    - Jawaban: A 3/4, B 4/4. Sumber tepat: A 2/3, B 3/3.
    - Waktu A: notulen 21 menit 40 detik, jawaban 2 menit 45 detik.
    - Per bahasa "indonesia": A 80%, B 100%.
  - Kasus penilaian belum lengkap ditandai BELUM LENGKAP, dan lembar yang sudah dinilai tidak tertimpa.
- **Waktu tunggu Groq** (`test_tunggu_batas.py`):
  - Hanya jeda karena 429 per menit yang dihitung (LLM RPM/TPM dan STT Groq). Jeda karena 503 tidak dihitung.
  - Nilainya sampai ke DB, `waktu_sistem.csv`, tabel RQ2, dan grafik.
- **Grafik**: keempat PNG dirender dan dilihat satu per satu. Palet sama dengan yang sudah divalidasi (A biru, B oranye, tunggu Groq hijau toska, koreksi kuning). Sumbu tunggal; RQ2 memakai dua panel (menit dan detik) karena skalanya berbeda.
- **CLI dengan server sungguhan** (server dev sementara, DB kosong di folder sementara, 0 token):
  - Server mati memberi pesan jelas.
  - `ambil`, `proses`, dan `tanya` ke server yang tidak mengenal rapatnya menolak dengan peringatan, dan data tersimpan tetap utuh. Dua bug ditemukan dan diperbaiki di sini (lihat Masalah).
- **Migrasi DB pada salinan `data/notulen.db`**: 4 kolom baru ditambahkan, 2 rapat dan 1 chat lama terbaca dengan nilai 0, dan `init_db` aman dijalankan dua kali. DB asli tidak disentuh.
- pyflakes `app`, `tests`, `eval`: bersih.
- Pemakaian Groq di Fase 7: **0 token LLM, 0 detik audio STT**.

Keputusan:
- **Template tambahan:**
  - `rapat.csv` menyimpan jenis rapat, bahasa rapat (hasil dipecah per keduanya), file audio, dan izin peserta.
  - `jawaban_manual.csv` dibutuhkan agar jawaban A ikut dinilai benar/salah, bukan hanya diukur waktunya.
  - `kunci_jawaban.csv` diberi kolom `kunci_id` agar penilai bisa merujuk poin kunci.
  - Semua kolom dari CLAUDE.md tetap ada.
- **Data kerja di `data/eval/`** (tidak di-commit). Yang masuk git hanya template, skrip, dan contoh dummy.
- **B dinilai dua kali.**
  - *B final* adalah notulen yang disetujui penguji B; ini angka utama, karena sistem dipakai bersama notulis.
  - *B draf* adalah keluaran sistem sebelum dikoreksi. Ini menunjukkan seberapa besar peran koreksi manusia.
- **RQ1 dipisah sesuai permintaan Hanif.**
  - "Poin kunci tercatat (apa pun kategorinya)" dan "kategori benar".
  - Kunci *tenggat* dianggap kategorinya benar bila tercatat sebagai tugas atau tenggat, karena sistem menyimpan tenggat di dalam tugas.
  - Kategori dihitung otomatis; penilai cukup memutuskan apakah isinya cocok.
  - `tidak_ada` (benar tetapi tidak ada di kunci) tidak dihitung salah.
- **Jawaban chatbot.**
  - Benar dihitung dari semua pertanyaan; yang tidak terjawab dihitung tidak benar.
  - "Sumber tepat" berarti menit yang disebut berada dalam ±60 detik dari `detik_sumber`. Pertanyaan yang jawabannya tidak ada di rekaman tidak ikut dihitung.
- **RQ2.**
  - Waktu notulen B = proses sistem (transkripsi + indeks + notulen) + koreksi aktif notulis.
  - Waktu tunggu batas Groq ditampilkan terpisah di tabel dan grafik. Waktu ini sudah termasuk dalam waktu B, jadi tidak dijumlahkan dua kali.
  - Penghematan hanya dihitung pada rapat/pertanyaan yang punya waktu A dan B.
  - Waktu jawab B diukur dari sisi pengirim (kirim sampai jawaban diterima), sama seperti di halaman web.
- **Penyamaran.** Penilai tidak melihat sumber poin, urutannya diacak dengan seed yang dicatat, dan poin yang sama persis dinilai sekali supaya A dan B dinilai dengan ukuran yang sama.
- **Rotasi peran di panduan.** Penyusun kunci 1, penulis pertanyaan, dan penilai di setiap kelompok adalah orang yang tidak menjadi penguji A atau B di kelompok itu. Kunci 2 dan penengah baru dikerjakan setelah tugas A/B selesai.
- **Rapat dicocokkan lewat judul.** Skrip menolak memakai atau menimpa data bila rapat di aplikasi tidak ada atau berjudul lain, misalnya karena salah `--url` atau `DATA_DIR`.
- **Aturan stopwatch penguji A** disamakan dengan pencatatan waktu B di aplikasi: diam lebih dari 2 menit tidak dihitung.

### Masalah
1. Angka harapan test salah (bukan kode)
   - Gejala: `assert 6 == 5` pada jumlah poin yang sama di draf dan final.
   - Penyebab (pasti): hitungan manual saya keliru. Poin yang tidak diubah ada 6 (D01: 3, D02: 2, D03: 1).
   - Solusi: angka harapan diperbaiki. Kodenya benar.
2. Label RQ2 tidak cocok dengan batangnya pada data tiruan
   - Gejala: label B jawaban "0,0" detik, padahal segmen tunggunya 1 detik.
   - Penyebab (pasti): LLM tiruan mencatat tunggu 4 detik tanpa benar-benar menunggu, sehingga waktu terukur lebih kecil dari tunggunya. Pada data nyata hal ini tidak mungkin, karena tunggu selalu termasuk di dalam waktu terukur.
   - Solusi: tiruan dibuat realistis (tunggu singkat dan benar-benar tidur), ditambah assert bahwa waktu tunggu tidak melebihi waktu proses.
3. Label nilai saling menempel
   - Gejala: pada grafik per kelompok, label "100%" di atas "100%" menempel bila A dan B sama.
   - Penyebab (pasti): jarak antarbatang 7,2 pt, sedangkan tinggi angka berukuran 8 pt ±5,8 pt.
   - Solusi: ukuran label diturunkan ke 7 pt, lalu dirender dan dicek ulang.
4. **Bug: `ambil` menimpa notulen yang sudah disetujui**
   - Gejala: saat smoke test ke server dengan DB lain, `ambil` menimpa `sistem/notulen/*.json` yang sudah berisi notulen disetujui dengan data kosong.
   - Penyebab (pasti): skrip menganggap id rapat di aplikasi selalu milik rapat uji yang sama. Pada DB lain, id yang sama bahkan bisa milik rapat orang lain.
   - Solusi: setiap rapat dicocokkan lewat judul sebelum dipakai.
     - `ambil` tidak menimpa dan memberi peringatan.
     - `proses` berhenti dengan pesan jelas bila judul berbeda, atau bila rapat hilang padahal notulennya sudah disetujui.
     - `tanya` tidak mengirim pertanyaan ke rapat yang tidak cocok.
     - Test `test_salah_server_tidak_menimpa_atau_mencampur_data` ditambahkan.
5. **Bug: `tanya --ulang` menghapus jawaban yang sudah benar**
   - Gejala: bila percobaan ulang gagal, jawaban lama yang benar diganti entri galat.
   - Solusi: jawaban lama dipertahankan dan skrip memberi tahu. Ada test-nya.

---

## Tambahan — Redesain UI   Status: SELESAI
Dikerjakan dari `PROMPT_REDESAIN_UI.md`. Ini murni perubahan tampilan. API, alur, dan pencatatan waktu RQ2 (`useWaktuKoreksi`, waktu tampil chat) tidak diubah.

Yang dibuat:
- **Token warna di `frontend/src/index.css`** (`@theme` Tailwind v4). Isinya palet PPT: ungu gelap `#261C45`, ungu utama `#5B47A0`, ungu tua `#352D4D`, lavender `#E9E4F4`, garis lavender `#CBC3E0`, kuning `#FFC24D`, hijau `#1F7A54`, merah `#B3361E` di atas `#FBE7E2`, dan latar `#F7F6FA`. Token ini juga memuat ukuran teks (judul 26, subjudul 19, isi 15, keterangan 13 px), radius kartu 14 px, dan bayangan lembut.
- **Font Inter disimpan di aplikasi sendiri** (`@fontsource-variable/inter`), tanpa CDN. Ikon memakai `lucide-react`.
- **Komponen dasar baru** di `components/Dasar.jsx` dan `ui.js`:
  - tombol utama (ungu), aksen (kuning), sekunder (garis), bahaya, dan hantu, masing-masing dengan keadaan hover, cincin fokus, dan nonaktif;
  - kartu, lencana, kotak pesan, kerangka memuat (*skeleton*), keadaan kosong, dan toast;
  - motif **gelombang suara**: batang ungu dengan 3–4 batang kuning di tengah. Motif ini dipakai di logo, favicon, keadaan kosong, indikator memuat/progres, dan halaman Masuk. Animasinya mati bila `prefers-reduced-motion`.
- **Header** ungu gelap berisi logo gelombang dan nama **"Notulen Berbukti"**. Menu yang aktif berwarna kuning. Di HP, menu pindah ke baris kedua.
- **Halaman**
  - **Daftar rapat:** kartu per rapat dengan ikon, tanggal, jenis, durasi, dan bahasa. Rapat yang sedang diproses punya bilah progres mini, dan setiap status punya lencana berwarna berbeda. Tersedia juga kerangka memuat dan keadaan kosong.
  - **Formulir unggah:** area seret-dan-lepas yang menampilkan nama dan ukuran file. Kartu **Pemakaian LLM hari ini** punya bilah progres terhadap batas harian: ungu, lalu kuning mulai 80%, dan merah di 100%.
  - **Halaman rapat:** kartu kepala dengan meta rapat, lalu **stepper transkripsi → indeks → notulen**. Pemutar audio menempel di atas layar.
    - Poin notulen ditampilkan sebagai kartu dengan ikon ✓ hijau atau ⚠ merah. Kutipan dicetak miring dengan garis kiri ungu, dan chip ▶ menit bisa diklik.
    - Chip "diedit", "ditambah notulis", dan "Juga disebut di m:ss" tetap ada.
    - Editor punya tombol **Setujui** kuning yang menonjol. Transkrip memberi sorotan kuning dan garis kiri pada segmen yang sedang diputar. Tab Transkrip dan Tanya rapat ini tetap ada.
  - **Chat:** pertanyaan tampil di kanan (ungu) dan jawaban di kiri (lavender). Sumber tampil sebagai chip. Jawaban tanpa sumber diberi kotak peringatan merah yang jelas, dan ada indikator gelombang "Mencari di rekaman...".
  - **Masuk** (bila `AUTH_AKTIF=true`): latar ungu gelap dengan motif gelombang.
  - **404:** keadaan kosong dengan tombol kembali.
- `alert()` diganti **toast**. Dialog konfirmasi `confirm()` sebelum menghapus atau menyusun ulang tetap dipakai.
- `backend/tests/manual/tangkap_layar_ui.py` mengambil tangkapan layar semua halaman dan keadaan di desktop dan HP. Skrip ini **tanpa kuota LLM**. Rinciannya ada di bawah.

Cara mencoba:
```powershell
cd frontend; npm install; npm run build; cd ..
cd backend
.\.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui          # → data\screenshot-ui\ (46 PNG)
.\.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui --server-saja   # server salinan dummy di port 8014 untuk uji UI lain
```

Tangkapan layar: **`data/screenshot-ui/`** (tidak di-commit karena `data/` bersifat pribadi).
- Ada 23 adegan, masing-masing di desktop 1366 px (`desktop_*.png`) dan HP 390 px (`hp_*.png`).
- Daftar adegan:
  - daftar rapat, termasuk keadaan memuat, kosong, galat unggah tanpa file, dan file sudah dipilih;
  - halaman rapat: memuat, draf, menit disorot, edit poin, chat, chat sedang mencari, dan disetujui (dengan toast);
  - lima tahap proses: menunggu, transkripsi, indeks, menyusun, dan gagal;
  - toast indeks ulang;
  - tanya semua rapat, terisi dan kosong;
  - halaman Masuk, termasuk saat sandi salah;
  - halaman 404.
- Datanya hanya rapat **dummy** #1, disalin ke `DATA_DIR` sementara (data asli tidak berubah). Server berjalan dalam mode produksi dengan `AUTH_AKTIF=false` di port 8014.
- Keadaan lain dibuat dengan **respons tiruan** lewat `page.route`:
  - status rapat yang diubah, dan rapat tambahan berjudul "dummy - ...";
  - riwayat chat dari rekaman respons asli di `uji_ui_chat.py`, ditambah satu jawaban tanpa sumber yang teksnya ditandai "(jawaban tiruan untuk tangkapan layar)";
  - angka pemakaian token yang ditandai "groq (angka tiruan)" di layar;
  - pesan gagal yang ditandai "(Contoh tiruan)".
  
  Angka di tangkapan layar ini **bukan hasil uji**.

Hasil uji (semua tanpa kuota Groq; pemakaian Groq tetap 0 token):

| Uji | Hasil |
|---|---|
| `pytest -q` (backend) | **180 passed** |
| `npm run lint` | 0 error, 1 peringatan lama (`set-state-in-effect` di `DetailRapat.jsx`, sudah ada sebelum redesain) |
| `npm run build` | berhasil (JS 328 kB, gzip 102 kB; font Inter woff2 per subset bahasa) |
| `tests.manual.uji_e2e_login` (produksi, dengan dan tanpa login) | **32/32** |
| `tests.e2e.uji_ui_notulen` di salinan dummy | **12/12**, termasuk waktu aktif notulis yang tetap tercatat (+31 detik selama ±25 detik aktivitas), statistik koreksi, dan unduh DOCX/PDF |
| `tests.e2e.uji_ui_chat --tiruan` di salinan dummy | **8/8** |
| `tests.manual.tangkap_layar_ui` | **47/47**: 46 tangkapan tanpa geser horizontal (`scrollWidth` ≤ 1366 dan ≤ 390) dan tanpa error JavaScript |
| Pemeriksaan visual | ke-46 tangkapan dibuka dan diperiksa satu per satu; temuan dan perbaikannya ada di bagian Masalah |

Kontras teks (WCAG, dihitung dari nilai hex, termasuk warna transparan yang dicampur dengan latarnya):

| Pasangan | Rasio | Target |
|---|---|---|
| ungu di putih / di latar / di lavender | 7,36 / 6,84 / 5,91 | ≥ 4,5 |
| ungu tua di putih / di lavender | 12,85 / 10,32 | ≥ 4,5 |
| ungu gelap di kuning (Setujui, menu aktif, lencana) | 9,80 | ≥ 4,5 |
| hijau di lencana hijau 10% | 4,62 | ≥ 4,5 |
| merah di merah muda (perlu diperiksa, galat) | 5,09 | ≥ 4,5 |
| merah di putih (tombol Hapus) | 6,06 | ≥ 4,5 |
| menit ungu di sorotan kuning 25% | 6,53 | ≥ 4,5 |
| placeholder input (ungu tua 75%) | 5,81 | ≥ 4,5 |
| garis kolom isian (ungu tua 60%) di putih | 3,76 | ≥ 3 (komponen UI) |

Hijau di atas lavender (4,25) gagal AA, jadi kombinasi itu tidak dipakai. Garis lavender hanya dipakai sebagai hiasan, tidak sebagai batas kolom isian.

Keputusan:
- **Nama tampilan "Notulen Berbukti"** sesuai prompt. Judul tab menjadi `<halaman> · Notulen Berbukti`. Nama proyek di README tetap.
- **Stepper diturunkan dari data yang sudah ada**, tanpa mengubah API:
  - selama indeks dibuat, backend masih berstatus `transkripsi` (progres 100) sampai `diindeks` terisi;
  - indeks yang tidak ada setelah rapat selesai ditampilkan "Tidak tersedia".
- **Nama aksesibel baru.** Simbol "▶" dan "+" tidak lagi menjadi bagian nama tombol, karena tidak terbaca oleh pembaca layar:
  - chip menit bernama "Putar menit 1:16";
  - chip sumber chat bernama "Sumber: <judul>, menit 1:16";
  - tombol tambah bernama "Tambah keputusan" (sebelumnya "+ Tambah keputusan").
- **Kait uji berupa atribut `data-*`, bukan kelas warna:** `li[data-aktif="true"]` untuk segmen transkrip yang disorot, `[data-jawaban]` untuk gelembung jawaban, `[data-info-proses]` untuk info proses notulen, dan `[data-tahap]`/`[data-keadaan]` untuk stepper. Selektor di `uji_ui_notulen.py`, `uji_ui_chat.py`, dan `uji_e2e_browser.py` disesuaikan dengan nama-nama ini.
- **Chip sumber chat menampilkan menit lebih dulu** ("menit 1:41 · judul rapat"), dan judulnya boleh membungkus ke baris berikutnya. Dengan begitu menit tidak pernah terpotong di HP.
- **Penanganan galat yang dulu tidak tampil sekarang muncul sebagai toast**, misalnya bila "Proses ulang" atau "Indeks ulang" gagal karena jaringan. Ini satu-satunya perubahan perilaku, dan hanya menyangkut pesan.
- Keadaan kosong chat diberi judul "Belum ada pertanyaan", supaya tidak ada dua heading "Tanya semua rapat" di satu halaman.

### Masalah
1. Validasi bawaan browser menahan kirim formulir tanpa judul
   - Gejala: adegan "unggah tanpa file" tidak menampilkan pesan "Pilih file rekaman dulu."
   - Penyebab (pasti): kolom judul wajib diisi, jadi browser menahan kirim sebelum kode memeriksa file. Ini perilaku lama yang benar; urutan langkah di skrip saya yang salah.
   - Solusi: skrip mengisi judul dulu, baru menekan Unggah.
2. Dua heading "Tanya semua rapat"
   - Gejala: `strict mode violation`, karena keadaan kosong chat memakai judul yang sama dengan h1 halaman. `uji_e2e_browser.py` juga akan gagal saat riwayat chat kosong.
   - Solusi: judul keadaan kosong diganti "Belum ada pertanyaan".
3. Temuan dari pemeriksaan visual tangkapan layar, semua sudah diperbaiki lalu difoto ulang:
   - teks di dalam kolom isian tebal karena ikut `font-semibold` dari label → `font-normal`;
   - chip sumber di HP terpotong sehingga menitnya hilang → menit didahulukan dan judul boleh membungkus;
   - judul rapat panjang di daftar terpotong satu baris → maksimal 2 baris;
   - saat transkrip belum ada, kartu Notulen hanya mengisi kolom kiri → selebar penuh. Kartu pengganti Notulen juga tidak lagi meregang setinggi panel transkrip;
   - jarak baris judul rapat dua baris di HP terlalu lebar → `leading-tight`;
   - nilai tenggat yang panjang membungkus janggal di samping labelnya → teks dibuat mengalir;
   - kolom kutipan di editor terlalu pendek → 3 baris;
   - jarak berlebih di bawah kerangka memuat;
   - gelombang latar halaman Masuk di HP hanya tampak sebagai potongan di tepi kartu → dipindah utuh ke bawah kartu;
   - placeholder kontrasnya 3,76 → 5,81, dan garis kolom isian 2,88 → 3,76 (syarat komponen UI 3:1).
4. Artefak tangkapan layar, bukan cacat UI: pemutar audio dan toast yang menempel ikut terfoto di tengah halaman pada foto satu halaman penuh, tombol tampak gelap karena kursor masih di atasnya, dan gulir halus transkrip belum selesai saat difoto. Solusi di skrip: halaman digulir ke atas sebelum foto penuh, kursor dipindah, dan skrip menunggu gulir selesai.
5. Langkah yang tidak dijalankan:
   - Langkah "dummy" dan "latihan" di `uji_e2e_browser.py` memakai LLM, jadi tidak dijalankan; selektornya saja yang disesuaikan.
   - Langkah "seluler" juga tidak dijalankan. Skrip itu terpaku ke port 5173/8000 yang sedang dipakai server dev dengan data asli, dan membuka halaman notulen di sana akan mencatat waktu buka pada rapat latihan.
   - Penggantinya: `tangkap_layar_ui.py` memeriksa lebar 390 px di semua halaman dan klik menit di HP pada salinan dummy.
6. **Temuan di luar cakupan (tidak diubah):** tanggal bawaan formulir unggah memakai tanggal UTC (`toISOString`). Akibatnya, antara pukul 00.00 dan 07.00 WIB, yang terisi adalah tanggal kemarin; di tangkapan layar tertulis 13/12/2026 padahal sudah 14 Desember. Ini perilaku lama. Saya tidak mengubahnya karena prompt redesain melarang perubahan fungsi. Perbaikannya satu baris (memakai tanggal lokal), bila Hanif setuju. **Sudah diperbaiki**, lihat "Tambahan — Tanggal dan jam selalu WIB".

## Tambahan — Perbaikan redesain UI   Status: SELESAI
Empat perbaikan atas permintaan Hanif setelah redesain. Satu-satunya tambahan di backend adalah keterangan batas Groq di `/api/penggunaan-llm`. Alur, API lama, dan pencatatan waktu RQ2 tidak berubah. Kuota Groq yang terpakai: **0 token**.

Yang dibuat:
1. **Halaman Masuk.** Bar kuning tampak kecoklatan karena gelombang di belakang kartu diberi transparansi di atas latar ungu gelap, dan sebagian tertutup kartu.
   - Gelombang latar dihapus.
   - Di desktop (≥1024 px), halaman dibagi dua kolom. Kiri berisi logo, kalimat "Notulen rapat dengan bukti di setiap poin.", dan gelombang besar. Kanan berisi kartu masuk.
   - Di HP, gelombang berada di bawah kartu.
   - Gelombang tidak lagi memakai opacity, jadi batang kuningnya padat `#FFC24D`.
2. **Halaman rapat desktop (≥1024 px).** Panel Transkrip/Tanya menempel di bawah pemutar audio dan tingginya setinggi layar (`100dvh − 100px`). Transkrip punya gulir sendiri, dan formulir Tanya selalu terlihat di bawah panel.
   - Lebar 768–1023 px tetap memakai susunan bertumpuk seperti sebelumnya (transkrip maksimal 60% tinggi layar), karena dua kolom terlalu sempit di lebar itu.
3. **Halaman rapat HP (<768 px).** Tab **Notulen | Transkrip | Tanya** ada di bilah yang menempel, tepat di bawah pemutar audio.
   - Notulen adalah tab bawaan.
   - Tab Transkrip dan Tanya mengisi layar di bawah bilah itu (`100dvh − 148px`) dengan gulir sendiri.
   - Tab rangkap "Transkrip / Tanya rapat ini" di dalam panel disembunyikan di HP.
4. **Kartu Pemakaian LLM.**
   - Angka utama: "X dari 150.000 token (batas aplikasi)", dengan batas dari `LLM_BATAS_TOKEN_HARIAN`. Di bawahnya: jumlah permintaan dan sisa token.
   - Keterangan: "Batas Groq: 200.000 token/hari untuk seluruh akun; N% terpakai oleh aplikasi ini."
   - Peringatan:

     | Pemakaian | Bilah | Lencana | Kotak pesan |
     |---|---|---|---|
     | ≥ 80% | kuning | "Mendekati batas" + ikon segitiga | "Sisa X token hari ini…" (kira-kira ±10 ribu token per rapat 15 menit) |
     | ≥ 100% | merah | "Batas tercapai" | Notulen dan chatbot baru ditolak sampai besok |

     Persentase yang dipakai adalah yang tertinggi dari dua batas (aplikasi atau Groq). Status tidak hanya ditandai warna, tetapi juga teks lencana dan ikon.
   - Backend: `GET /api/penggunaan-llm` mendapat kolom baru `batas_penyedia` (`{nama, model, token_harian, dari_env}`, atau `null` bila bukan Groq atau batasnya tidak diketahui). Kolom lama tidak berubah. Variabel opsional baru `GROQ_TPD` ada di `.env.example`.
   - Fungsi baru: `kuota.batas_penyedia()`, dengan test `test_batas_penyedia_groq`.

Cara mencoba:
- Jalankan aplikasi seperti biasa (`.\run_dev.ps1`). **`.env` tidak perlu diubah.**
- Daftar rapat: lihat kartu Pemakaian LLM.
- Halaman rapat di desktop: gulir ke bawah. Panel kanan tetap di tempat dan transkrip bisa digulir sendiri.
- HP atau DevTools 390 px: pakai tab di bawah pemutar audio.
- Ambil ulang semua foto: `cd backend; .\.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui` → `data/screenshot-ui/`. Foto kartu baru ada di `01b_pemakaian_mendekati_batas`, `01c_pemakaian_melewati_batas`, `06b`/`06c` (panel menempel), dan `hp_06d`/`hp_06e` (tab HP). Semua memakai salinan rapat dummy dan angka pemakaian tiruan berlabel "groq (angka tiruan)".

Hasil uji (semua tanpa kuota Groq):

| Uji | Hasil |
|---|---|
| `pytest` backend | **181 passed** (180 + 1 test baru) |
| `npm run lint` / `npm run build` | lulus; hanya peringatan lama `set-state-in-effect` di DetailRapat.jsx |
| `tangkap_layar_ui` (1366 dan 390 px) | **78/78 cek lulus**; semua foto yang berubah diperiksa satu per satu |
| `uji_e2e_login` (halaman Masuk berubah) | **32/32** |
| `uji_ui_notulen` (salinan dummy) | **12/12** |
| `uji_ui_chat --tiruan` (salinan dummy) | **8/8** |

Pengukuran di `tangkap_layar_ui`:
- **Masuk** (desktop dan HP): satu gelombang, tidak bertumpuk dengan kartu, opacity gabungan 1, dan keempat batang kuning `rgb(255, 194, 77)`.
- **Desktop 1366×900 dan 1366×768**:
  - panel 6 px di bawah bilah audio dan 16 px dari dasar layar;
  - transkrip bergulir sendiri, dan menggulirnya tidak menggulir halaman;
  - formulir Tanya terlihat utuh.
- **HP 390×844**:
  - tab Notulen aktif di awal dan panel tersembunyi;
  - di tab Transkrip, notulen tersembunyi dan panel 20 px di bawah bilah;
  - transkrip bergulir sendiri;
  - klik menit di notulen lalu buka tab Transkrip → segmen yang disorot terlihat;
  - formulir Tanya terlihat.
- **Kartu pemakaian**: tiga tingkat (aman, mendekati, melewati) di kedua lebar, tanpa geser horizontal.

Keputusan:
- **Tab HP disembunyikan lewat CSS, tidak dilepas dari halaman.** Isi editor yang belum disimpan, riwayat chat, dan stopwatch koreksi notulis (`useWaktuKoreksi`, RQ2) tetap utuh saat berpindah tab.
- **Klik menit di HP tidak memindahkan tab.** Audio langsung diputar dari menit itu, sementara notulis tetap di tempatnya mengoreksi. Saat tab Transkrip dibuka, transkrip langsung menggulir ke segmen yang diputar.
- **Batas Groq dibaca dari `GROQ_TPD`.** Groq tidak mengirim batas token harian lewat header (lihat bagian uji reasoning).
  - Bawaannya 200.000, hanya untuk `openai/gpt-oss-120b`, sesuai dokumentasi Groq. Angka ini **belum diverifikasi untuk akun gratis ini** (BUTUH TINDAKAN HANIF nomor 1).
  - Untuk model lain, baris batas Groq tidak ditampilkan, supaya tidak menampilkan angka tebakan.
- **Ambang peringatan 80% dan 100%** sama dengan warna bilah di redesain. Pada 80% batas 150.000, sisa 30.000 token cukup untuk ±3 rapat 15 menit, jadi peringatan muncul sebelum rapat gagal di tengah jalan.
- **Tinggi panel memakai `dvh`**, bukan `vh`, supaya di HP tidak terpotong bilah alamat browser.

### Masalah
1. Satu kali gagal 77/78 di `tangkap_layar_ui` (adegan `hp rapat_disetujui`)
   - Gejala: `TimeoutError: Locator.click: Timeout 30000ms exceeded.`
   - Penyebab (pasti; ada di skrip, bukan di UI): di HP, notulen sudah disetujui oleh adegan desktop sebelumnya. Skrip menghitung tombol "Edit lagi" sebelum notulen selesai dimuat, sehingga hasilnya 0, lalu menunggu tombol "Setujui" yang tidak akan muncul.
   - Dua run berikutnya lulus 78/78 tanpa perubahan.
   - Solusi: skrip menunggu tombol "Setujui" atau "Edit lagi" terlihat dulu. Run setelah perbaikan: 78/78.
2. Langkah "seluler" di `tests/manual/uji_e2e_browser.py` sudah disesuaikan (klik tab Transkrip sebelum memeriksa sorotan), tetapi **tidak dijalankan**, dengan alasan yang sama seperti di bagian redesain: skrip itu memakai port 5173/8000 yang sedang dipakai server dev dengan data asli. Penggantinya adalah adegan `tab_hp` dan `rapat_menit` di `tangkap_layar_ui.py` pada salinan dummy.
3. Masih terbuka dari redesain (tidak diubah): tanggal bawaan formulir unggah memakai tanggal UTC (lihat Masalah 6 di bagian redesain). Di foto `01_daftar` masih tertulis 13/12/2026. **Sudah diperbaiki** di bagian berikutnya.

## Tambahan — Tanggal dan jam selalu WIB   Status: SELESAI
Permintaan Hanif: tanggal bawaan formulir unggah memakai tanggal lokal Asia/Jakarta, bukan UTC (`toISOString`). Tempat lain yang menampilkan atau menyimpan tanggal juga diperiksa, dan test ditambahkan. Kuota Groq yang terpakai: **0 token**.

Penyebab: `new Date().toISOString().slice(0, 10)` menghasilkan tanggal UTC, jadi antara pukul 00.00 dan 06.59 WIB yang terisi adalah tanggal kemarin. Perbaikan diuji tepat di rentang itu, pukul 05.30–05.45 WIB tanggal 14 Desember, saat tanggal UTC masih 13 Desember.

Semua tempat yang diperiksa:

| Tempat | Sebelum | Sesudah |
|---|---|---|
| Formulir unggah (tanggal bawaan) | tanggal UTC, jadi kemarin pukul 00.00–06.59 WIB | tanggal WIB |
| `POST /api/rapat` tanpa tanggal (mis. lewat skrip) | `date.today()` mengikuti jam server; salah di Docker/VPS yang memakai UTC | tanggal WIB |
| `POST /api/rapat` dengan tanggal | disimpan apa adanya, format apa pun | wajib `YYYY-MM-DD` yang ada di kalender, selain itu 400 dengan pesan jelas; kosong = hari ini (WIB) |
| Batas token harian dan kartu pemakaian LLM | hari berganti menurut jam server | hari berganti pukul 00.00 WIB |
| Jam "Disetujui notulis" di DOCX/PDF | zona waktu server | WIB, dengan akhiran "WIB" |
| Jam "Disetujui pada" di halaman rapat | zona perangkat browser | WIB, mis. "14 Desember 2026 pukul 05.41 WIB" |
| Tanggal rapat di daftar, halaman rapat, dan ekspor | sudah benar di laptop ini | dibentuk dan dicetak di UTC, jadi tidak bisa bergeser sehari di zona perangkat mana pun |
| Cap waktu `eval/HASIL.md` (`hitung_metrik.py`) | zona komputer yang menjalankan | WIB |
| `GET /api/penggunaan-llm?tanggal=` | tidak diperiksa | wajib `YYYY-MM-DD`, selain itu 400 |

Catatan pemakaian token lama di `data/penggunaan_llm.jsonl` sudah tercatat dalam WIB, karena laptop ini memakai WIB, jadi tidak ada hari yang bergeser.

Sengaja tidak diubah, karena sudah benar:
- Waktu kejadian di database (`dibuat_pada`, `disetujui_pada`, sesi login, waktu proses) tetap disimpan dalam UTC. Durasi RQ2 dihitung dari selisih dua waktu UTC, jadi tidak terpengaruh.
- `dibuat_pada` dan `selesai_pada` di `GET /api/rapat` dikirim tanpa zona (artinya UTC). Keduanya tidak ditampilkan di UI dan tidak dibaca alat uji. Bila kelak ditampilkan, `formatWaktu` sudah menganggap waktu tanpa zona sebagai UTC.
- Cap waktu di `eval/jalankan_sistem.py` dan `eval/lembar_penilaian.py` memakai UTC dengan offset `+00:00`. Keduanya hanya metadata untuk mesin.
- Tanggal di prompt LLM dan di nama file ekspor adalah tanggal rapat yang diisi notulis.

Yang dibuat:
- `backend/app/waktu.py` berisi `NAMA_ZONA = "Asia/Jakarta"`, `hari_ini()`, `sekarang()`, `ke_lokal()` (waktu tanpa zona dianggap UTC), dan `tanggal_valid()`. Bila data zona tidak ada, dipakai cadangan UTC+7 (Asia/Jakarta tidak memakai jam musim panas sejak 1964).
- `frontend/src/waktu.js` berisi `ZONA_WAKTU`, `tanggalHariIni()`, `formatTanggal()`, dan `formatWaktu()`. Dua fungsi terakhir dipindah dari `api.js`.
- Paket `tzdata` ditambahkan ke `backend/requirements.txt`. Windows dan image Docker slim tidak membawa data zona sendiri. Paket ini sudah terpasang di venv laptop ini.
- `GET /api/health` sekarang menyebut `zona_waktu`.
- `eval/umum.py` mendapat fungsi `sekarang_wib()`.

Cara mencoba:
- Tidak ada yang perlu diubah di `.env`. Jalankan aplikasi seperti biasa.
- Buka daftar rapat antara pukul 00.00 dan 07.00 WIB. Tanggal di formulir unggah harus tanggal hari itu.
- Test: `cd backend; .\.venv\Scripts\python.exe -m pytest -q`, lalu `cd ..\frontend; npm test`.

Hasil uji (semua tanpa kuota Groq):

| Uji | Hasil |
|---|---|
| `pytest` backend | **209 passed**: 181 lama, 27 baru di `test_waktu.py`, dan 1 baru di `test_eval.py`. `test_koreksi.py` sekarang juga memeriksa bahwa jam "Disetujui notulis" di DOCX dan PDF sama dengan waktu persetujuan dalam WIB |
| `npm test` frontend (baru, `node --test` bawaan Node) | **33/33**, diuji dengan zona perangkat Asia/Jakarta, UTC, America/Los_Angeles, Pacific/Kiritimati (UTC+14), dan Asia/Makassar |
| `tangkap_layar_ui` | **87/87** (78 cek lama + 9 cek tanggal dan jam) |
| `uji_e2e_login` / `uji_ui_notulen` / `uji_ui_chat --tiruan` | **32/32**, **12/12**, **8/8** |
| `npm run lint` / `npm run build` | lulus; hanya peringatan lama `set-state-in-effect` (sekarang baris 114 karena ada satu import baru) |

Rincian cek tanggal dan jam di `tangkap_layar_ui`:
- **Browser berzona WIB, pukul 05.41:** tanggal bawaan 2026-12-14, sedangkan tanggal UTC 2026-12-13.
- **Browser berzona `America/Los_Angeles`:** tanggal perangkat dan tanggal UTC sama-sama 2026-12-13, tetapi formulir tetap terisi 2026-12-14. Tanggal rapat tetap "12 Desember 2026", dan jam disetujui tetap "05.41 WIB".
- **Foto `01_daftar`:** sekarang tertulis 14/12/2026 (sebelumnya 13/12/2026).

Uji mutasi: kode lama dipasang kembali satu per satu, dan setiap kali test-nya gagal.

| Kode lama yang dipasang kembali | Test yang gagal |
|---|---|
| `toISOString` di formulir | 15 test frontend |
| jam "Disetujui pada" mengikuti zona perangkat | 4 test frontend |
| tanggal rapat mengikuti zona perangkat | 1 test frontend |
| `date.today()` di endpoint unggah | 3 test backend |
| jam server di kuota | 1 test backend |
| jam server di ekspor | 1 test backend |

Keputusan:
- **Zona dikunci ke Asia/Jakarta di kode, tidak lewat `.env`.** Frontend dan backend harus memakai zona yang sama, sedangkan frontend tidak membaca `.env` saat berjalan. Untuk mengganti zona, ubah dua konstanta; `test_zona_frontend_sama_dengan_backend` memastikan keduanya tetap sama.
- **Selalu WIB, bukan zona perangkat.** Jam di halaman dan di DOCX/PDF jadi selalu sama dan tidak berubah walaupun laptop atau HP penguji diatur ke zona lain. Label "WIB" ditulis supaya pengguna di WITA/WIT tidak keliru membaca jamnya.
- **Tanggal selain `YYYY-MM-DD` ditolak (400).** Frontend selalu mengirim format ini dari `<input type="date">`, dan `eval/isian.py` sudah memeriksa format yang sama sebelum mengunggah, jadi tidak ada alur yang berubah.
- **Test frontend memakai `node --test` bawaan Node 24**, tanpa dependensi baru.

### Masalah
1. Test frontend versi pertama tidak menangkap mutasi "jam mengikuti zona perangkat"
   - Penyebab (pasti): formatter `Intl` mengunci zona perangkat saat modul dimuat, jadi mengganti `TZ` sesudahnya tidak berpengaruh.
   - Solusi: modul dimuat ulang di setiap zona, seperti membuka aplikasi di perangkat itu. Ditambah satu cek bahwa zona perangkat memang berganti.
2. Test backend versi pertama membekukan jam di 14 Desember 05.30 WIB, yang kebetulan sama dengan tanggal WIB hari ini. Akibatnya, kode lama `date.today()` bisa lolos.
   - Solusi: jam dibekukan di 1 Maret 2030 05.30 WIB. Tanggal ini jauh dari hari ini, dan sekaligus menguji pergantian bulan.
3. Langkah "seluler" di `uji_e2e_browser.py` tetap tidak dijalankan, dengan alasan yang sama seperti di bagian sebelumnya (port 5173/8000 dipakai server dev dengan data asli). Pemeriksaan tanggal dan jam sudah tercakup di `tangkap_layar_ui.py` pada salinan dummy.

## Tambahan — Rekam langsung dari browser (ditarik dari Fase 9)   Status: SELESAI
Permintaan Hanif: fitur rekam langsung dari Fase 9 dikerjakan sekarang, tanpa PWA dan APK. **Ini pengecualian dari urutan di CLAUDE.md**, yang menaruh Fase 9 sesudah uji akhir. Uji akhir belum dimulai, dan alur pemrosesan tidak berubah, jadi aplikasi yang nanti diuji tim tidak berubah di tengah pengujian. Kuota Groq yang terpakai: **0 token**.

Yang tidak berubah (sesuai permintaan):
- **Backend, API, dan alur pemrosesan.** Tidak ada satu baris pun di `backend/app/` yang diubah. Hasil rekaman dikirim lewat `POST /api/rapat` yang sama, sebagai file biasa (`rekaman-YYYY-MM-DD-HHMM.webm`, atau `.m4a` di Safari). Setelah itu jalurnya sama persis dengan unggah file: ffmpeg → Whisper → notulen → Chroma.
- **Pencatatan waktu RQ2.** Waktu proses sistem tetap dihitung server sejak file diterima. Waktu notulis tetap dihitung dari membuka halaman rapat sampai menekan **Setujui**. Lama merekam tidak dihitung sebagai waktu sistem maupun waktu notulis.

Yang dibuat:
- Formulir unggah di halaman daftar rapat sekarang punya pilihan **Unggah file | Rekam langsung**. Selama merekam, pilihan Unggah file dikunci.
- **Sebelum merekam:**
  - kotak centang izin peserta wajib dicentang, tombol **Mulai merekam** nonaktif sebelum dicentang;
  - pilihan mikrofon (bawaan sistem atau mikrofon tertentu);
  - tombol **Cek mikrofon** untuk melihat level suara sebelum mulai.
- **Saat merekam:**
  - durasi berjalan;
  - meter level suara berbentuk gelombang 21 batang, motif yang sama dengan logo dan halaman Masuk (tiga batang tengah kuning);
  - tombol **Jeda**, **Lanjut**, dan **Berhenti**;
  - peringatan bila mikrofon tidak menangkap suara selama 8 detik.
- **Pengaman selama merekam:**
  - potongan rekaman disimpan ke IndexedDB setiap 5 detik;
  - layar dijaga tetap menyala lewat Wake Lock. Bila browser tidak mendukung atau menolak, rekaman tetap berjalan dan muncul pesan untuk mengatur layar agar tidak mati;
  - peringatan browser sebelum menutup atau memuat ulang tab;
  - konfirmasi sebelum pindah ke halaman lain lewat tautan di aplikasi.
- **Setelah berhenti:** rekaman bisa diputar ulang, lalu notulis mengisi judul, tanggal (bawaan: hari ini, WIB), dan jenis rapat, dan menekan **Unggah dan proses**. Ada juga tombol **Buang dan rekam ulang**.
  - Bila unggahan gagal (jaringan putus atau server mati), pesan galat tampil dan rekaman tetap ada di halaman dan di IndexedDB. Notulis tinggal menekan **Unggah dan proses** lagi.
  - Salinan di IndexedDB baru dihapus setelah server menerima file.
- **Pemulihan:** bila tab tertutup atau browser crash, rekaman yang belum terunggah ditawarkan saat halaman daftar rapat dibuka lagi (**Pulihkan** atau **Buang**). Isinya utuh sampai potongan 5 detik terakhir yang tersimpan.
- **Pesan yang jelas** untuk tiga keadaan:
  - izin mikrofon ditolak, disertai cara mengizinkannya lagi;
  - halaman bukan `localhost`/HTTPS, menyebut alamat halaman dan bahwa Unggah file tetap bisa dipakai;
  - tidak ada mikrofon, mikrofon dipakai aplikasi lain, atau mikrofon yang dipilih sudah dicabut.

File baru:
- `frontend/src/rekaman.js`: logika murni (pemilihan format, nama berkas WIB, pesan galat, level suara, pendeteksi sunyi) dan penyimpanan IndexedDB.
- `frontend/src/hooks/usePerekam.js`: MediaRecorder, pilihan mikrofon, Wake Lock, peringatan tutup tab, dan pemulihan.
- `frontend/src/components/PanelRekam.jsx`: tampilan panel rekam dan meter level suara.
- `frontend/tests/rekaman.test.js`: 8 test baru.
- `backend/tests/manual/server_llm_tiruan.py`: server uji dengan LLM tiruan dan STT lokal.
- `backend/tests/manual/uji_rekam.py`: uji browser.

File yang diubah:
- `frontend/src/pages/DaftarRapat.jsx`: pilihan sumber rekaman dan tawaran pemulihan.
- `README.md`: cara memakai, privasi, dan cara menguji.
- `DEPLOY.md`: rekam dari HP butuh HTTPS.
- `eval/PANDUAN_UJI.md`: rekaman uji tetap berupa file di `data\uji\`. Rekam langsung tidak dipakai untuk uji akhir, karena hasilnya langsung diunggah dan diproses (memakai kuota di luar jadwal) dan tidak masuk ke `data\uji\`.

Cara mencoba:
- Tidak ada yang perlu diubah di `.env`.
- Jalankan aplikasi seperti biasa (`.\run_dev.ps1`), buka http://localhost:5173, lalu pilih **Rekam langsung** di formulir unggah.
- Dari HP, buka lewat alamat HTTPS (Cloudflare Tunnel, `DEPLOY.md` bagian a). Lewat `http://<IP-laptop>` browser menolak akses mikrofon, dan aplikasi menampilkan pesannya.
- Uji otomatis: `cd frontend; npm test; npm run build`, lalu `cd ..\backend; .\.venv\Scripts\python.exe -m tests.manual.uji_rekam`.

Hasil uji (semua tanpa kuota Groq):

| Uji | Hasil |
|---|---|
| `uji_rekam` (baru): Edge headless dengan mikrofon tiruan Playwright, desktop 1366 px dan HP 390 px | **101/101** |
| `npm test` frontend | **41/41** (33 lama + 8 baru di `rekaman.test.js`) |
| `pytest` backend | **209 passed** (tidak ada kode backend yang berubah) |
| `tangkap_layar_ui` / `uji_e2e_login` / `uji_ui_notulen` / `uji_ui_chat --tiruan` | **87/87**, **32/32**, **12/12**, **8/8**. Halaman daftar rapat sekarang punya pilihan Unggah file / Rekam langsung, dan semua uji lama tetap lulus |
| `npm run lint` / `npm run build` | lulus; hanya peringatan lama `set-state-in-effect` di `DetailRapat.jsx:114` |

Cara kerja `uji_rekam`:
- Server uji berjalan di port 8016 dalam mode produksi, dengan folder data sementara (dihapus di akhir). LLM-nya tiruan dan STT-nya Whisper lokal.
- Mikrofon tiruan: Edge dengan `--use-fake-device-for-media-stream` dan `--use-file-for-fake-audio-capture` memutar 40 detik pertama audio rapat dummy. Browser melihat tiga mikrofon: *Fake Default Audio Input*, *Fake Audio Input 1*, dan *Fake Audio Input 2*.
- Setiap hasil rekaman diunggah lewat formulir, lalu diproses sungguhan sampai status *Selesai*.

| Yang dicek | Desktop 1366 px | HP 390 px |
|---|---|---|
| **Mulai merekam** nonaktif sebelum izin peserta dicentang, aktif sesudahnya | lulus | lulus |
| Nama mikrofon muncul setelah izin diberikan; meter bergerak saat **Cek mikrofon** | level maks 0,90 | level maks 0,89 |
| Meter gelombang bergerak saat merekam | level maks 0,73 | level maks 0,72 |
| Potongan pertama tersimpan di IndexedDB saat masih merekam | pada detik 5,0 (36,6 KB) | pada detik 5,0 (36,6 KB) |
| Mikrofon yang dipilih (*Fake Audio Input 2*) benar-benar dipakai | lulus | lulus |
| Layar dijaga tetap menyala (Wake Lock) | aktif | aktif |
| Pilihan **Unggah file** dikunci selama merekam | lulus | lulus |
| Peringatan browser sebelum menutup tab | lulus | lulus |
| Konfirmasi sebelum pindah halaman; bila batal, rekaman tetap berjalan | lulus | lulus |
| **Jeda** menghentikan durasi, **Lanjut** menjalankannya lagi | 10.966 → 10.966 ms, lalu 13.970 ms | 10.982 → 10.982 ms, lalu 13.984 ms |
| Putar ulang: durasi terbaca (bukan tak terhingga) dan audio berputar | 13,9 detik | 13,9 detik |
| Tanggal bawaan = hari ini (WIB) | 2026-12-14 | 2026-12-14 |
| Diproses dengan alur yang sama sampai *Selesai*; durasi audio di server ≈ durasi rekaman | 13,98 detik vs 13,9 detik | 13,98 detik vs 13,9 detik |
| Nama berkas di server | `rekaman-2026-12-14-0628.webm` | `rekaman-2026-12-14-0630.webm` |
| Transkrip Whisper berisi ucapan dari mikrofon | "…rapat persiapan seminar nasional himpunan mahasiswa. agenda hari ini ada tiga…" | sama |
| Salinan di IndexedDB dihapus setelah berhasil diunggah | lulus | lulus |
| Pemulihan setelah rekaman terputus | browser crash (11 proses Edge dimatikan paksa): 10,0 detik dipulihkan dari 10,1 detik yang tersimpan, lalu diproses sampai *Selesai* | tab ditutup paksa: 11,0 detik dipulihkan, lalu diproses sampai *Selesai* |
| Pesan bila halaman bukan localhost/HTTPS (`http://rekam.uji:8016`) | lulus | lulus |
| Pesan bila izin mikrofon ditolak, lalu kembali ke tahap awal | lulus | lulus |
| Tanpa geser horizontal di semua tangkapan layar | lulus | lulus |

Cek tambahan di desktop saja:
- **Unggah gagal:** server dibuat membalas 503. Pesan galat tampil, rekaman tetap di halaman dan di IndexedDB, dan unggahan berikutnya berhasil.
- **Buang:** rekaman yang dibuang hilang dari IndexedDB.
- **Wake Lock ditolak browser:** rekaman tetap berjalan, dan pesan "Atur layar agar tidak mati otomatis" tampil.
- **Bawaan sistem:** nama mikrofon yang merekam tetap tampil (*Fake Default Audio Input*).
- **Mikrofon sunyi** (file audio hening): peringatan muncul pada detik 8,0.

Cek akhir:
- Tidak ada error JavaScript.
- Notulen dibuat oleh LLM tiruan (`tiruan/uji-rekam`).
- Catatan pemakaian token di server uji kosong.
- `data/penggunaan_llm.jsonl` asli tidak bertambah (11 → 11 baris).

Tangkapan layar ada di `data/screenshot-ui/` (tidak di-commit), awalan `desktop_` dan `hp_`:
`23_rekam_awal`, `23b_rekam_cek_mikrofon`, `24_rekam_berjalan`, `24b_rekam_layar_ditolak`, `25_rekam_jeda`, `26_rekam_selesai`, `26b_rekam_unggah_gagal`, `27_rekam_diproses`, `28_rekam_pulihkan`, `29_rekam_izin_ditolak`, `30_rekam_tidak_aman`, dan `31_rekam_sunyi`. File `24b`, `26b`, dan `31` hanya ada untuk desktop. Semua sudah saya periksa satu per satu.

Tiga perbaikan dari pemeriksaan tangkapan layar:
1. Nama mikrofon tidak tampil saat memakai *Bawaan sistem*. Sekarang yang ditampilkan adalah nama mikrofon yang benar-benar merekam.
2. Tanggal rekaman di tawaran pemulihan terjepit di samping tombol. Sekarang tombolnya pindah ke baris sendiri.
3. Pesan unggah gagal hanya mengulang pesan server. Sekarang ditambah "Rekaman masih tersimpan di browser ini; tekan Unggah dan proses lagi."

Pemulihan di HP menghasilkan audio lebih panjang (11,0 detik) daripada yang tersimpan saat dicek (10,1 detik). Saat tab ditutup, browser masih sempat menjalankan `pagehide`, dan aplikasi memakai kesempatan itu untuk menyimpan potongan terakhir. Saat browser crash, kesempatan itu tidak ada, jadi yang tersisa adalah potongan 5 detik terakhir yang tersimpan.

Keputusan:
- **Format:** `audio/webm;codecs=opus` bila didukung (Chrome, Edge, Firefox). Safari memakai `audio/mp4` (AAC) dan dikirim dengan nama `.m4a`, ekstensi yang sudah diterima backend. Jadi `FORMAT_AUDIO` tidak perlu diubah.
- **64 kbps.** Rapat 30 menit ≈ 14 MB; di uji, 14 detik rekaman = 107 KB. Ukuran ini jauh di bawah batas unggahan Cloudflare (±100 MB), dan lebih dari cukup untuk Whisper, yang memakai 16 kHz mono.
- **Peredam gema browser (`echoCancellation`) dimatikan,** sedangkan peredam bising dan penguat otomatis tetap menyala. Peredam gema dibuat untuk panggilan video dan bisa memotong suara peserta yang jauh dari mikrofon, padahal di rapat tidak ada suara balik dari speaker.
- **Potongan 5 detik, disimpan sebagai ArrayBuffer dengan `durability: 'strict'`.** Paling banyak ±5 detik terakhir yang bisa hilang bila browser crash. Potongan yang disambung kembali tetap menjadi file webm utuh, sudah dicek dengan ffmpeg dan di uji pemulihan.
- **Durasi di pemutar.** Chrome tidak menulis durasi di file webm hasil MediaRecorder, sehingga pemutar menampilkan durasi tak terhingga dan tidak bisa digeser. Durasinya dihitung dulu oleh browser sebelum diputar. Di server, ffmpeg tetap membaca durasi yang benar; terbukti dari durasi audio di server yang sama dengan durasi rekaman.
- **Konfirmasi pindah halaman lewat penangkap klik tautan.** `useBlocker` dari react-router hanya bisa dipakai dengan data router, sedangkan aplikasi ini memakai `BrowserRouter`. Tombol Kembali browser tidak ditahan; rekaman berhenti tetapi tetap bisa dipulihkan.
- **Tidak memakai `navigator.storage.persist()`.** Firefox akan menampilkan dialog izin tambahan. Rekaman hanya disimpan sementara sampai diunggah, jadi penyimpanan biasa sudah cukup.
- **Server uji memakai LLM tiruan dan Whisper lokal.** Fungsi pemilih provider membaca ulang `.env` setiap kali dipanggil, jadi variabel lingkungan saja tidak cukup untuk mencegah Groq terpakai. Karena itu fungsi pemilih diganti di dalam proses server uji. Uji juga memeriksa bahwa tidak ada pemakaian token yang tercatat, baik di server uji maupun di `data/penggunaan_llm.jsonl` asli.
- **Mikrofon tiruan** memutar 40 detik pertama audio rapat dummy (rapat 1, judul berawalan "dummy"), bukan rekaman di `data/uji/` atau `data/latihan/`.

### Masalah
1. Uji versi pertama macet saat mensimulasikan browser crash.
   - Gejala: perintah DevTools `Page.crash` tidak pernah selesai, sehingga uji berhenti di langkah 5 desktop. Proses uji dihentikan, dan sisa folder sementara dibersihkan.
   - Penyebab (dugaan): tab sudah mati sebelum sempat membalas perintah itu.
   - Solusi: browser dijalankan dengan profil terpisah, lalu semua proses Edge milik profil itu dimatikan paksa lewat PowerShell. Cara ini lebih mirip crash sungguhan. Profil yang sama kemudian dibuka lagi untuk menguji pemulihan.
2. Cek Wake Lock gagal di desktop dan HP (hasil uji kedua 94/96).
   - Penyebab (pasti): opsi `permissions=["microphone"]` di Playwright memberi izin mikrofon sekaligus **menolak semua izin lain**, termasuk Wake Lock. Ini artefak cara uji, bukan bug aplikasi. Aplikasi sendiri menangani penolakan itu dengan benar: rekaman tetap berjalan dan pesan cadangan tampil.
   - Solusi: izin mikrofon diberikan lewat flag `--use-fake-ui-for-media-stream`. Uji izin ditolak memakai browser terpisah tanpa flag itu. Keadaan "Wake Lock ditolak" sekarang dicek sebagai kasus sendiri (`24b`).
3. Folder data sementara uji tertinggal setelah uji selesai.
   - Penyebab (pasti): file Chroma masih terkunci sesaat setelah server uji dihentikan.
   - Solusi: penghapusan folder diulang sampai 10 detik. Pada jalankan terakhir tidak ada folder, proses Edge, atau port 8016 yang tertinggal.

### Belum diuji
- Safari di iPhone/Mac (format mp4/AAC). Logika pemilihan formatnya sudah dites di `rekaman.test.js`, tetapi belum dicoba di perangkat Apple.
- HP Android sungguhan lewat HTTPS. Yang diuji baru viewport 390 px dengan mikrofon tiruan.
- Firefox. Yang diuji hanya Edge (Chromium).
- Mikrofon dicabut di tengah rekaman, dan perilaku browser HP saat layar dikunci atau tab lama berada di latar belakang.
