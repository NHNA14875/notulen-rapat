# Prompt untuk Claude Code — Sistem Notulen Rapat Otomatis + Chatbot

> Cara pakai: taruh file ini di folder proyek, lalu ketik di Claude Code:
> **"Baca PROMPT_CLAUDE_CODE.md dan kerjakan sampai selesai sesuai aturannya."**

---

## 0. Peran dan tujuan

Kamu adalah developer utama proyek ini. Bangun aplikasi web **"Sistem Notulen Rapat Otomatis dan Chatbot Tanya Jawab Berbasis Speech-to-Text dan Large Language Model"** dari nol sampai siap diuji, lalu siapkan alat pengujiannya.

Pembeda utama aplikasi: **notulen berbukti**. Setiap poin notulen (keputusan, tugas, tenggat, poin penting) wajib disertai **kutipan asli** dan **menit rekaman**. Poin yang kutipannya tidak ditemukan di transkrip otomatis ditandai **"perlu diperiksa notulis"**. Chatbot juga wajib menyebut sumber (menit rekaman) di setiap jawaban.

Pertanyaan riset yang harus bisa dijawab dari hasil uji:
- **RQ1 (kualitas):** seberapa lengkap dan akurat notulen serta jawaban chatbot dibanding cara manual?
- **RQ2 (waktu):** seberapa besar waktu yang dihemat untuk membuat notulen dan mencari informasi rapat?

## 1. Aturan kerja (wajib)

1. **Simpan file ini juga sebagai `CLAUDE.md`** di root proyek pada langkah pertama, supaya konteksnya terbaca di setiap sesi.
2. Kerjakan **per fase dan berurutan**. Di akhir setiap fase: jalankan dan uji hasilnya, perbarui `LAPORAN.md`, lalu `git commit` dengan pesan `fase-N: ...`.
3. **Jangan berhenti hanya untuk minta izin** pada hal teknis biasa. Ambil keputusan yang paling masuk akal, lalu catat alasannya di `LAPORAN.md`.
4. **Berhenti dan minta tindakan saya hanya kalau** memang butuh saya: API key, rekaman rapat, instalasi yang butuh hak admin atau restart, atau data uji dari manusia. Tulis permintaannya di bagian **"BUTUH TINDAKAN HANIF"** di `LAPORAN.md` dan sebutkan juga di chat.
5. **Jangan pernah memalsukan hasil.** Jangan membuat data uji, kunci jawaban, atau angka hasil uji karangan. Data dummy hanya untuk unit test dan harus diberi label `dummy`.
6. Rahasia: API key hanya di `.env` (jangan dicetak ke log atau chat). `.env`, `data/`, dan semua file audio masuk `.gitignore` karena rekaman rapat bersifat pribadi.
7. Kalau satu cara gagal **3 kali**, berhenti mencoba cara yang sama. Coba alternatif yang tertulis di fase itu dan catat semuanya di laporan.
8. **Pengingat effort:** sebelum memulai **Fase 3** dan **Fase 7**, berhenti dan tulis di chat: "Silakan ketik `/effort xhigh`, lalu balas 'lanjut'." Sesudah Fase 3 dan Fase 7 selesai, tulis: "Silakan kembali ke `/effort high`, lalu balas 'lanjut'." Tunggu balasan saya sebelum melanjutkan.

## 2. Format laporan masalah (`LAPORAN.md`)

Setiap fase punya bagian seperti ini:

```
## Fase N — <nama>   Status: SELESAI / SEBAGIAN / GAGAL / MENUNGGU HANIF
Yang dibuat: <file/fitur utama>
Cara mencoba: <perintah dan langkah untuk saya>
Hasil uji: <apa yang dicoba dan hasilnya>
Keputusan: <pilihan teknis dan alasan singkat>

### Masalah (jika ada)
- Gejala: <pesan error persis, dipotong seperlunya>
- Penyebab (dugaan/pasti): ...
- Sudah dicoba: 1) ... 2) ... 3) ...
- Solusi yang dipakai / yang dibutuhkan: ...
```

Di bagian paling atas `LAPORAN.md` selalu ada:
- **Ringkasan status semua fase** (tabel singkat)
- **BUTUH TINDAKAN HANIF** (daftar bernomor; kosongkan kalau tidak ada)

## 3. Lingkungan

- Windows 11, Intel i5-12400F, RAM 16 GB, **RTX 5060 8 GB** (arsitektur Blackwell)
- Python 3.11, Node.js, Git, VS Code
- RTX 5060 butuh driver NVIDIA terbaru dan **PyTorch dari index cu128** (`--index-url https://download.pytorch.org/whl/cu128`)
- Pakai virtual environment Python di `backend/.venv`
- Perintah terminal harus jalan di PowerShell

## 4. Stack

| Bagian | Pilihan |
|---|---|
| Speech-to-text | Whisper lokal di GPU: coba `faster-whisper` model `large-v3-turbo` dulu. Kalau GPU Blackwell tidak didukung, pakai `openai-whisper` di PyTorch cu128. Kalau tetap gagal, pakai CPU dengan model lebih kecil dan laporkan |
| LLM | Gemini API lewat SDK resmi `google-genai`. Nama model dibaca dari `.env` (`GEMINI_MODEL`), jangan di-hardcode |
| Embedding (chatbot) | Lokal, multibahasa: `intfloat/multilingual-e5-small` (sentence-transformers), supaya hemat kuota API |
| Vector store | Chroma (persisten di `data/chroma`) |
| Backend | FastAPI + SQLite (SQLModel) |
| Frontend | React + Vite + Tailwind |
| Lapisan LLM | Buat interface `LLMProvider` supaya nanti bisa diganti ke Ollama (lokal) hanya lewat `.env` (`LLM_PROVIDER=gemini|ollama`) |
| Lapisan STT | Interface `STTProvider`, dipilih lewat `.env` (`STT_PROVIDER=local|gemini|groq`), lihat Fase 6b |

File `.env.example` (buat ini, isi `.env` asli diisi oleh saya):

```
LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=
OLLAMA_MODEL=
WHISPER_MODEL=large-v3-turbo
WHISPER_DEVICE=cuda
```

## 5. Fase pengerjaan

### Fase 0 — Cek perlengkapan
- Cek dan laporkan versi `python`, `node`, `npm`, `git`, `ffmpeg`, dan output `nvidia-smi`.
- Cek apakah PyTorch cu128 bisa melihat GPU: `torch.cuda.is_available()` dan nama GPU.
- Kalau ada yang belum terpasang, tulis perintah instalasinya (misalnya `winget install ...`) di **BUTUH TINDAKAN HANIF**. Kalau aman, langsung pasang sendiri.
- Kalau `.env` belum berisi `GEMINI_API_KEY` dan `GEMINI_MODEL`, catat sebagai tindakan untuk saya, tapi **lanjutkan fase yang tidak butuh Gemini** dulu (Fase 1–2).

### Fase 1 — Struktur proyek
- `git init`, `.gitignore`, `README.md`, `.env.example`, `CLAUDE.md`, `LAPORAN.md`
- Struktur: `backend/` (FastAPI), `frontend/` (React), `data/` (audio, transkrip, database, Chroma; tidak di-commit), `eval/` (alat uji)
- Script `run_dev.ps1` untuk menjalankan backend dan frontend sekaligus.

### Fase 2 — Speech-to-text
- Endpoint unggah audio (mp3, wav, m4a, webm). Konversi ke WAV 16 kHz mono dengan ffmpeg.
- Transkripsi berjalan di background job dengan status progres (`menunggu → transkripsi → menyusun notulen → selesai/gagal`).
- Deteksi bahasa otomatis (rapat bisa campuran Indonesia–Inggris atau bahasa daerah). Simpan bahasa yang terdeteksi per segmen kalau tersedia.
- Output: segmen `{id, mulai_detik, selesai_detik, teks}` disimpan ke database dan JSON.
- Uji dengan audio pendek. Kalau saya belum memberi rekaman, buat audio uji sendiri (misalnya TTS atau hasil rekaman sintetis) dan beri label `dummy`.
- Catat waktu proses (detik) dan kecepatan dibanding durasi audio di laporan.

### Fase 3 — Notulen berbukti (inti)
- Prompt ke Gemini dengan transkrip bertanda waktu. Gunakan **structured output (JSON schema)**:
  - `ringkasan` (3–5 kalimat)
  - `keputusan[]`: `{isi, kutipan, detik}`
  - `tugas[]`: `{penanggung_jawab, isi, tenggat, kutipan, detik}`
  - `poin_penting[]`: `{isi, kutipan, detik}`
- Notulen selalu ditulis dalam **bahasa Indonesia**. Kutipan tetap **dalam bahasa aslinya**.
- Instruksikan model: jangan menambah informasi yang tidak ada di transkrip; kalau tidak yakin, jangan ditulis.
- **Verifikasi bukti di kode (bukan oleh LLM):** cocokkan setiap kutipan dengan transkrip menggunakan fuzzy matching (misalnya `rapidfuzz`) di sekitar detik yang disebut (±60 detik).
  - Cocok (skor ≥ ambang) → status `terbukti`, detik dikoreksi ke segmen yang paling cocok
  - Tidak cocok → status `perlu_diperiksa`
  - Ambang dibuat konfigurasi dan dicatat di laporan
- Transkrip panjang: kalau melebihi batas konteks model, pecah per bagian lalu gabungkan.
- Tangani error API (kuota habis, timeout) dengan retry + pesan jelas di UI, jangan sampai aplikasi crash.
- Buat unit test untuk verifikasi bukti (kutipan cocok, kutipan karangan, kutipan dengan sedikit salah ketik).

### Fase 4 — Halaman notulen dan koreksi notulis
- Tampilkan notulen per bagian. Setiap poin punya label `terbukti` (hijau) atau `perlu diperiksa` (merah).
- Klik menit rekaman → pemutar audio lompat ke detik itu, dan transkrip di samping ikut di-scroll ke segmen tersebut.
- Notulis bisa mengedit, menghapus, menambah poin, lalu menekan **Setujui**.
- Ekspor notulen yang disetujui ke **DOCX dan PDF**.
- **Catat waktu otomatis** (untuk RQ2): waktu proses sistem, dan lama notulis dari membuka halaman sampai menekan Setujui.

### Fase 5 — Chatbot tanya jawab
- Setelah transkrip jadi: pecah per ±60 detik (dengan sedikit overlap), buat embedding, dan simpan ke Chroma dengan metadata `rapat_id` dan detik.
- Chatbot bisa menjawab untuk **satu rapat** atau **semua rapat**.
- Alur: cari potongan relevan → kirim ke Gemini → jawaban **wajib** menyebut sumber (judul rapat + menit). Kalau tidak ditemukan di rekaman, jawab "tidak ditemukan di rekaman", jangan mengarang.
- Sumber di jawaban bisa diklik untuk memutar audio di detik itu.
- Catat waktu dari pertanyaan dikirim sampai jawaban tampil.

### Fase 6 — Integrasi dan perapian
- Halaman: daftar rapat → unggah (judul, tanggal, jenis rapat: organisasi/kampus/publik/lainnya) → progres → notulen → chat.
- Tampilan bersih dan responsif, berbahasa Indonesia.
- Uji alur lengkap ujung ke ujung. Kalau saya sudah menaruh **rekaman latihan** di `data/latihan/`, pakai itu untuk memperbaiki prompt.
- **Jangan pernah memakai rekaman di `data/uji/` untuk memperbaiki prompt.** Rekaman itu khusus untuk uji akhir.
- Tulis panduan menjalankan aplikasi di `README.md`.

### Fase 6b — Fleksibel untuk di-deploy
Dikerjakan setelah Fase 6, tetapi **strukturnya disiapkan sejak Fase 4** (jangan menulis kode yang mengunci aplikasi ke laptop ini).
1. **Interface `STTProvider`** seperti `LLMProvider`, dipilih lewat `STT_PROVIDER=local|gemini|groq`. Semua provider wajib menghasilkan segmen dengan format yang sama: `{id, mulai_detik, selesai_detik, teks, bahasa}`. Cek dokumentasi terbaru untuk nama model dan ketersediaannya di akun gratis.
2. **Login sederhana**: username + password yang di-hash, sesi aman. Semua endpoint data dan audio wajib login.
3. **Dockerfile + docker-compose**: versi CPU dan versi GPU (NVIDIA).
4. **Mode produksi**: hasil build frontend dilayani FastAPI, satu port, CORS dan secret dari `.env`.
5. `DATA_DIR` dan `DATABASE_URL` dibaca dari `.env`.
6. **`DEPLOY.md`**: panduan untuk (a) laptop + Cloudflare Tunnel, (b) VPS tanpa GPU dengan STT cloud, (c) server GPU.
- Uji semua yang bisa diuji di laptop ini dan laporkan seperti biasa.

### Fase 7 — Alat pengujian (A: manual vs B: sistem)
Bangun alatnya saja. **Data uji dan penilaian dikerjakan manusia**, jadi berhenti di akhir fase ini dan beri saya instruksi.

- `eval/template/`:
  - `kunci_jawaban.csv`: `rapat_id, jenis_poin (keputusan/tugas/tenggat), isi, detik`
  - `pertanyaan.csv`: `no, rapat_id, pertanyaan, jawaban_benar, detik_sumber` (30 pertanyaan)
  - `notulen_manual.csv`: notulen versi A yang diketik notulis manual
  - `waktu_manual.csv`: waktu A (membuat notulen, mencari jawaban)
- `eval/jalankan_sistem.py`: memproses semua rekaman di `data/uji/` dan menjawab 30 pertanyaan dengan sistem, lalu menyimpan hasilnya.
- `eval/lembar_penilaian.py`: membuat lembar penilaian (CSV/Excel) agar penilai manusia mencocokkan setiap poin A dan B dengan kunci jawaban (cocok / salah / tidak ada), dan menilai jawaban chatbot (benar/salah). LLM boleh memberi **saran** pencocokan, tapi kolom keputusan akhir tetap diisi manusia.
- `eval/hitung_metrik.py`: dari lembar yang sudah dinilai, hitung:
  - RQ1: % poin tercatat (recall), jumlah poin salah, jawaban chatbot benar dari 30, untuk A dan B
  - RQ2: rata-rata waktu membuat notulen dan waktu mencari jawaban, untuk A dan B
  - Hasil dipecah per **jenis rapat** dan per **bahasa rapat**
  - Output: tabel Markdown siap tempel (format sama dengan slide: RQ, Metrik, A: manual, B: sistem) dan grafik PNG
- Uji semua script dengan data **dummy** berlabel jelas.
- Tulis `eval/PANDUAN_UJI.md` berisi langkah untuk tim (Hanif, Dhimas, Yobby):
  1. Kumpulkan 12 rekaman rapat (15–30 menit, dengan izin peserta, 3 jenis rapat, termasuk 1–2 rapat berbahasa campuran) ke `data/uji/`
  2. Dua orang menyusun kunci jawaban secara terpisah, orang ketiga menengahi perbedaan
  3. Penguji A (manual) dan penguji B (sistem) adalah orang yang berbeda
  4. Cara mengisi template, menjalankan script, dan membaca hasil

### Fase 8 — Laporan akhir teknis
Setelah saya mengisi data uji dan menjalankan penilaian:
- Jalankan `hitung_metrik.py`, lalu tulis `eval/HASIL.md` berisi tabel hasil, grafik, temuan utama, dan keterbatasan (suara kurang jelas, bahasa campuran, kunci jawaban subjektif, jumlah data).
- Hanya laporkan angka dari data asli. Kalau data belum lengkap, tulis bagian mana yang belum lengkap.

### Fase 9 — Versi HP (dikerjakan nanti, setelah uji akhir dan Fase 8)
Jangan dikerjakan sebelum uji akhir selesai, supaya aplikasi yang diuji tidak berubah di tengah pengujian.
- **PWA yang bisa di-install di HP**:
  - manifest (nama, ikon, warna, `display: standalone`) dan service worker;
  - service worker hanya menyimpan aset aplikasi di cache. Respons `/api`, audio, dan data rapat **tidak** di-cache karena bersifat pribadi dan wajib login;
  - halaman offline sederhana;
  - butuh HTTPS (mis. lewat Cloudflare Tunnel, lihat `DEPLOY.md`).
- **Rekam rapat langsung dari browser HP**:
  - MediaRecorder (webm/opus; Safari iOS memakai mp4/aac, jadi format `.mp4` perlu diterima backend);
  - tombol mulai/jeda/selesai, durasi berjalan, dan layar tetap menyala (Wake Lock API);
  - potongan rekaman disimpan sementara di IndexedDB agar tidak hilang bila tab tertutup atau sinyal putus;
  - setelah selesai, unggah otomatis (judul, tanggal, jenis rapat) dan coba ulang bila gagal;
  - tampilkan pengingat untuk meminta izin peserta sebelum merekam.
- **Opsi build APK dengan Capacitor**: bungkus hasil build frontend, alamat server bisa diatur, izin mikrofon Android, dan panduan build (`npx cap add android`, Android Studio) di `DEPLOY.md`.
- Uji di HP Android sungguhan (Chrome) dan, bila ada, iPhone (Safari). Laporkan seperti biasa.

## 6. Definisi selesai

- Aplikasi bisa dijalankan dengan satu perintah dan alurnya jalan: unggah → transkrip → notulen berbukti → koreksi → ekspor → chatbot bersumber
- Semua unit test lulus
- Alat uji dan panduan uji siap dipakai tim
- Aplikasi bisa di-deploy (Docker CPU/GPU, mode produksi satu port, login wajib) sesuai `DEPLOY.md`
- `LAPORAN.md` lengkap dan jujur, termasuk semua masalah yang terjadi
- Semua fase sudah di-commit
