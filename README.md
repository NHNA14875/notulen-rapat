# Sistem Notulen Rapat Otomatis dan Chatbot Tanya Jawab

Nama tampilan di aplikasi: **Notulen Berbukti**.

Aplikasi web yang mengubah rekaman rapat menjadi:

1. **Transkrip bertanda waktu** dengan Whisper lokal di GPU (`faster-whisper`, model `large-v3-turbo`), atau lewat Groq `whisper-large-v3-turbo` untuk server tanpa GPU.
2. **Notulen berbukti**: ringkasan, keputusan, tugas, dan poin penting. Setiap poin disertai kutipan asli dan menit rekaman. Kutipan dicocokkan ke transkrip **oleh kode, bukan oleh LLM**. Poin yang kutipannya tidak ditemukan diberi label **perlu diperiksa**.
3. **Chatbot tanya jawab** untuk satu rapat atau semua rapat. Setiap jawaban menyebut sumber (judul rapat + menit) yang bisa diklik untuk memutar rekaman. Jika tidak ada di rekaman, jawabannya "tidak ditemukan di rekaman".

Login (username + sandi) bisa diaktifkan lewat `AUTH_AKTIF=true` dan wajib bila aplikasi dibuka dari luar laptop. Panduan deploy (laptop + Cloudflare Tunnel, VPS, server GPU, Docker) ada di [DEPLOY.md](DEPLOY.md). Status pengerjaan, keputusan teknis, dan semua masalah yang terjadi ada di [LAPORAN.md](LAPORAN.md).

---

## 1. Prasyarat

| Perangkat | Keterangan |
|---|---|
| Windows 10/11, PowerShell | Semua perintah di bawah untuk PowerShell |
| Python 3.11 | `py -3.11 --version` |
| Node.js 20+ dan npm | `node -v` |
| ffmpeg | `winget install --id Gyan.FFmpeg -e --scope user` (tanpa admin). Bila tidak ada di PATH, isi `FFMPEG_PATH` di `.env` |
| GPU NVIDIA (opsional) | Driver terbaru. RTX 50xx (Blackwell) butuh PyTorch dari index **cu128**. Tanpa GPU, isi `WHISPER_DEVICE=cpu` (lebih lambat) |
| Akun LLM | Salah satu: Groq, Gemini, atau Ollama lokal (lihat bagian 3) |

## 2. Instalasi (sekali saja)

```powershell
cd C:\Project\notulen-rapat
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend; npm install; cd ..
copy .env.example .env
```

Saat pertama dipakai, aplikasi mengunduh model Whisper `large-v3-turbo` (±1,6 GB) dan model embedding `intfloat/multilingual-e5-small` (±470 MB). Model disimpan di cache Hugging Face, jadi hanya diunduh sekali.

## 3. Konfigurasi `.env`

Buka `.env`, pilih `LLM_PROVIDER`, lalu isi key dan model provider itu. Key **hanya** disimpan di `.env`. File ini tidak di-commit.

| `LLM_PROVIDER` | Yang perlu diisi | Catatan |
|---|---|---|
| `groq` | `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b` | Gratis: 1.000 permintaan/hari, 8.000 token/menit, 200.000 token/hari. Transkrip panjang otomatis dipecah agar muat batas per menit. Tingkat penalaran bawaan `low` (hemat token) |
| `gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL` | Kuota gratis kecil (mis. 20 permintaan/hari per model) |
| `ollama` | `OLLAMA_MODEL` | Lokal, tanpa kuota. Perlu server Ollama dan model yang sudah diunduh |

Pengaturan penting lain (semuanya opsional, penjelasan lengkap ada di [.env.example](.env.example)):

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `LLM_BATAS_TOKEN_HARIAN` | kosong (tanpa batas) | Menolak permintaan LLM **baru** bila pemakaian hari ini sudah mencapai batas. Contoh: `150000` agar kuota gratis Groq tidak habis di tengah uji |
| `GROQ_TPD` | `200000` untuk `openai/gpt-oss-120b` | Batas token per hari akun Groq, hanya untuk keterangan di kartu pemakaian (Groq tidak mengirimkannya lewat header). Isi sesuai https://console.groq.com/settings/limits bila berbeda |
| `GROQ_REASONING_EFFORT` | `low` | **Final: `low`** (juga untuk chatbot). Uji 14 Desember: `medium` memakai 1,7–8,7× token, sering ditolak batas 8.000 token/menit, dan kategorinya tidak lebih stabil |
| `AUTH_AKTIF` | `false` | `false` = tanpa login, semua halaman langsung terbuka (dev dan uji di laptop). `true` = username + sandi wajib untuk semua data dan audio. Lihat bagian 4 |
| `STT_PROVIDER` | `local` | `local` = Whisper di mesin ini. `groq` = Groq `whisper-large-v3-turbo` (audio dikirim ke Groq; untuk server tanpa GPU) |
| `WHISPER_DEVICE` | `cuda` | `cpu` bila tidak ada GPU NVIDIA |
| `AMBANG_BUKTI` | `80` | Skor kemiripan minimal (0–100) agar kutipan berstatus *terbukti* |
| `GABUNG_AMBANG_TINGGI` / `GABUNG_AMBANG_SEDANG` | `0.95` / `0.88` | Kemiripan makna (e5) untuk menggabungkan poin ganda antarbagian rapat panjang |

## 4. Menjalankan

```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
```

Lalu buka **http://localhost:5173**. Tekan `Ctrl+C` di terminal untuk menghentikan backend dan frontend sekaligus. Dokumentasi API ada di http://127.0.0.1:8000/docs.

Menjalankan secara terpisah, misalnya untuk melihat log masing-masing:

```powershell
# Terminal 1: backend
cd backend; .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Terminal 2: frontend
cd frontend; npm run dev
```

### Login (opsional)

Bawaannya `AUTH_AKTIF=false`: tidak ada halaman Masuk dan tombol Keluar disembunyikan. Ini cocok untuk dev dan uji di laptop sendiri. Untuk mengaktifkan login:

1. Isi `AUTH_AKTIF=true` di `.env`, lalu jalankan ulang aplikasi.
2. Buat akun. Sandi ditanyakan dua kali dan tidak tampil di layar:

   ```powershell
   cd backend; .\.venv\Scripts\python.exe -m app.akun tambah hanif; cd ..
   ```

   Perintah lain: `ganti-sandi <username>`, `hapus <username>`, `daftar`. Tidak ada halaman pendaftaran; akun hanya dibuat oleh pengelola.

### Mode produksi (satu port)

Frontend di-build lalu dilayani FastAPI di **http://127.0.0.1:8000**:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_prod.ps1          # tambahkan -Build setelah frontend diubah
```

- **Tanpa login** (`AUTH_AKTIF=false`): aplikasi hanya melayani akses langsung dari laptop ini (127.0.0.1). Akses dari jaringan, HP, atau Cloudflare Tunnel ditolak (403), dan log menampilkan peringatan.
- **Untuk dibuka dari HP atau orang lain** lewat Cloudflare Tunnel: isi `AUTH_AKTIF=true` dan `SECRET_KEY` (minimal 32 karakter; skrip memberi tahu cara membuatnya), lalu buat akun.

Docker (CPU/GPU, login selalu aktif) dan Cloudflare Tunnel dijelaskan di [DEPLOY.md](DEPLOY.md).

## 5. Cara memakai

1. **Daftar rapat** (halaman awal): pilih **Unggah file** atau **Rekam langsung**.
   - **Unggah file:** isi judul, tanggal, dan jenis rapat (organisasi/kampus/publik/lainnya), pilih file rekaman (mp3, wav, m4a, webm), lalu klik **Unggah dan proses**.
   - **Rekam langsung:** centang izin peserta, pilih mikrofon (bisa dicoba dulu dengan **Cek mikrofon**), lalu klik **Mulai merekam**. Selama merekam tersedia tombol **Jeda**, **Lanjut**, dan **Berhenti**. Setelah berhenti, putar ulang rekamannya, isi judul, tanggal, dan jenis rapat, lalu klik **Unggah dan proses**. Pemrosesannya sama dengan file biasa.
   - Rekaman langsung disimpan otomatis di browser setiap 5 detik. Bila tab tertutup atau browser crash, buka lagi halaman daftar rapat lalu pilih **Pulihkan**. Bila unggahan gagal (mis. jaringan putus), rekaman tetap ada; klik **Unggah dan proses** lagi.
   - Rekam langsung hanya bisa dipakai di `http://localhost` atau alamat HTTPS (misalnya Cloudflare Tunnel, lihat [DEPLOY.md](DEPLOY.md)). Selama merekam, layar dijaga tetap menyala bila browser mendukung.
2. Aplikasi langsung membuka **halaman rapat**. Progresnya: *Menunggu → Transkripsi → Menyusun notulen → Selesai*. Rekaman 15 menit butuh ±1–1,5 menit di RTX 5060 (transkripsi ±50 detik, notulen ±20–40 detik).
3. **Periksa notulen.** Label hijau *terbukti* berarti kutipannya ditemukan di transkrip. Label merah *perlu diperiksa* berarti kutipannya tidak ditemukan, jadi notulis wajib mengecek poin itu.
   - Klik **▶ menit** untuk memutar rekaman dari titik itu. Transkrip di samping ikut bergulir ke kalimat tersebut.
   - Pada rapat panjang, poin yang sama bisa muncul di dua bagian transkrip. Poin seperti itu digabung otomatis. Klik **"Juga disebut di …"** untuk melihat penyebutan lainnya.
   - **Edit**, **Hapus**, **+ Tambah** poin sesuai kebutuhan. Setiap perubahan langsung disimpan, dan kutipannya diverifikasi ulang.
4. Klik **Setujui**. Setelah itu notulen bisa diunduh sebagai **DOCX** atau **PDF**. Untuk mengubah lagi, klik **Edit lagi**.
5. **Tanya rapat ini** (tab di samping transkrip) atau **Tanya semua rapat** (menu atas). Klik sumber di jawaban untuk memutar rekaman di menit itu.

Waktu proses sistem, waktu koreksi notulis (dari halaman dibuka sampai **Setujui**), dan waktu tampil jawaban chatbot dicatat otomatis untuk pengujian RQ2. Waktu menunggu batas token per menit Groq dicatat terpisah, supaya bisa dibedakan dari waktu kerja sistem.

### Kuota LLM

- Kartu **Pemakaian LLM hari ini** di halaman daftar rapat menampilkan token dan permintaan hari ini, terhadap batas aplikasi `LLM_BATAS_TOKEN_HARIAN`, dengan batas Groq per hari sebagai keterangan. Bilah dan lencananya kuning mulai 80% dan merah di 100%. Rinciannya tersedia di `GET /api/penggunaan-llm`. Catatannya disimpan di `data/penggunaan_llm.jsonl`. File itu hanya berisi angka, tanpa isi rapat.
- Hari pemakaian berganti pukul 00.00 WIB (Asia/Jakarta), tidak bergantung pada zona waktu server.
- Kira-kira pemakaian dengan Groq `openai/gpt-oss-120b` (penalaran `low`): notulen rapat 15 menit ±10.000 token, notulen rapat pendek ±3.000 token, satu pertanyaan chatbot ±1.500–2.500 token.
- Jika kuota habis atau batas tercapai, notulen berstatus **Gagal** dengan pesan yang jelas. Transkrip tetap tersimpan, jadi klik **Proses ulang** setelah kuota pulih tanpa perlu transkripsi ulang.

## 6. Pengujian

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q        # unit test; memakai LLM & embedding palsu (dummy), tanpa kuota API
cd ..\frontend
npm test                                     # test tanggal/jam frontend (Node, tanpa browser)
```

Uji dengan LLM sungguhan pada rekaman dummy atau latihan, tanpa menyimpan ke database (memakai kuota):

```powershell
.venv\Scripts\python.exe -m tests.manual.uji_llm_nyata --rapat 1 --label coba
```

Uji browser mode produksi dengan dan tanpa login, tanpa memakai kuota LLM (butuh `pip install -r requirements-dev.txt`; memakai Microsoft Edge yang sudah terpasang):

```powershell
.venv\Scripts\python.exe -m tests.manual.uji_e2e_login
```

Tangkapan layar semua halaman (desktop 1366 px dan HP 390 px) dari salinan rapat dummy, tanpa kuota LLM, sekaligus memeriksa tidak ada geser horizontal serta tanggal dan jam dalam WIB (juga dari browser berzona lain). Butuh `npm run build` dulu. Hasilnya di `data\screenshot-ui\`:

```powershell
.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui
```

Uji **Rekam langsung** di desktop dan HP dengan mikrofon tiruan, tanpa kuota LLM. Mikrofon tiruan memutar 40 detik pertama rekaman rapat dummy. Hasil rekaman diproses lewat alur asli dengan Whisper lokal dan LLM tiruan. Butuh `npm run build`. Tangkapan layarnya juga disimpan di `data\screenshot-ui\`:

```powershell
.venv\Scripts\python.exe -m tests.manual.uji_rekam
```

Periksa sintaks Dockerfile dan docker-compose tanpa Docker: `.venv\Scripts\python.exe -m tests.manual.cek_docker`.

### Uji akhir A (manual) vs B (sistem)

Alatnya ada di `eval/`. Langkah lengkap untuk tim (peran, cara mengisi template, urutan kerja, kuota) ada di **[eval/PANDUAN_UJI.md](eval/PANDUAN_UJI.md)**.

| Skrip | Fungsi |
|---|---|
| `eval\cek_isian.py` | Menyalin template ke `data\eval\isian\` dan memeriksa isian tim |
| `eval\jalankan_sistem.py proses / tanya / ambil / status` | Menjalankan B lewat aplikasi yang menyala: unggah rekaman `data\uji\`, menjawab pertanyaan uji, dan mengambil notulen yang sudah disetujui beserta waktunya |
| `eval\lembar_penilaian.py buat` / `banding-kunci` | Lembar penilaian tersamar (Excel) untuk penilai manusia, dan pembanding dua versi kunci jawaban untuk penengah |
| `eval\hitung_metrik.py` | Tabel RQ1/RQ2 siap tempel dan grafik PNG di `data\eval\hasil\` |

Semua data uji (isian, hasil sistem, lembar, hasil) disimpan di `data\eval\`, jadi tidak ikut ke git. Alat ini diuji dengan data dummy lewat `pytest tests\test_eval.py`, tanpa kuota.

## 7. Data dan privasi

- Semua rekaman, transkrip, database, dan indeks Chroma ada di `data/`. Folder ini **tidak di-commit** karena rekaman rapat bersifat pribadi.
- `data/latihan/` berisi rekaman untuk memperbaiki prompt. `data/uji/` khusus untuk uji akhir dan **tidak pernah** dipakai untuk memperbaiki prompt.
- `data/eval/` berisi isian tim, hasil sistem, lembar penilaian, dan hasil uji akhir. Isinya juga tidak di-commit.
- Hasil **Rekam langsung** disimpan sementara di IndexedDB browser yang merekam, sampai berhasil diunggah atau dibuang. Di komputer atau HP bersama, jangan tinggalkan rekaman yang belum diunggah.

## 8. Masalah umum

| Gejala | Solusi |
|---|---|
| Halaman **Masuk** terus muncul / "Username atau sandi salah." (`AUTH_AKTIF=true`) | Buat akun dengan `python -m app.akun tambah`. Setelah 5 kali salah sandi, username diblokir 5 menit |
| `SECRET_KEY wajib diisi ...` (mode produksi, `AUTH_AKTIF=true`) | Lihat [DEPLOY.md](DEPLOY.md) bagian 0.2 |
| 403 "Login tidak aktif (AUTH_AKTIF=false) ..." | Mode produksi tanpa login hanya bisa dibuka dari laptop ini. Untuk akses dari luar, aktifkan login |
| `ffmpeg tidak ditemukan` | Pasang ffmpeg (bagian 1) atau isi `FFMPEG_PATH` dengan path lengkap `ffmpeg.exe` |
| Transkripsi gagal di GPU (`CUDA`/`cuDNN`) | Perbarui driver NVIDIA. Pastikan PyTorch dari index cu128. Sementara itu pakai `WHISPER_DEVICE=cpu` |
| "Batas token Groq per menit tercapai" di log | Normal untuk rapat panjang. Sistem menunggu beberapa detik lalu mencoba lagi otomatis |
| "Kuota harian … habis" / "Batas pemakaian harian aplikasi tercapai" | Tunggu kuota pulih (waktunya disebut di pesan) atau ganti `LLM_PROVIDER`, lalu klik **Proses ulang** |
| Chatbot: "belum siap ditanyai" | Tunggu proses selesai, atau klik **Indeks ulang** di tab *Tanya rapat ini* |
