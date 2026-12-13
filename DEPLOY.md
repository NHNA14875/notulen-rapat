# Panduan deploy

Ada tiga cara menjalankan aplikasi agar bisa dibuka dari luar laptop pengembang:

| Cara | Cocok untuk | Speech-to-text | Butuh |
|---|---|---|---|
| **(a) Laptop + Cloudflare Tunnel** | Uji coba bersama tim, tanpa sewa server | Whisper lokal di GPU laptop | Laptop menyala selama dipakai, akun Cloudflare (gratis) |
| **(b) VPS tanpa GPU + STT Groq** | Server murah yang selalu menyala | Groq `whisper-large-v3-turbo` (cloud) | VPS Linux + Docker, domain, `GROQ_API_KEY` |
| **(c) Server GPU** | Semua diproses sendiri, tanpa mengirim audio ke pihak lain | Whisper lokal di GPU server | Server Linux + GPU NVIDIA + Docker + NVIDIA Container Toolkit |

Ketiganya memakai **mode produksi**: frontend hasil build dilayani FastAPI di **satu port**, `/docs` dimatikan, dan cookie sesi `Secure`.

> **Login wajib untuk ketiga cara: `AUTH_AKTIF=true`.** Bawaan aplikasi `AUTH_AKTIF=false` (tanpa login) hanya untuk dev dan uji di laptop sendiri. Bila mode produksi dijalankan dengan `AUTH_AKTIF=false`, log menampilkan peringatan dan aplikasi **hanya melayani akses langsung dari 127.0.0.1**. Akses dari jaringan, HP, Cloudflare Tunnel, atau reverse proxy ditolak (403), karena permintaan lewat tunnel/proxy membawa header seperti `X-Forwarded-For` atau `CF-Connecting-IP`. Di Docker, `docker-compose.yml` selalu mengisi `AUTH_AKTIF=true`.

> **Status pengujian.** Cara (a) sudah diuji di laptop pengembang dalam mode produksi, dengan dan tanpa login (uji browser `tests/manual/uji_e2e_login.py`), tetapi Cloudflare Tunnel-nya sendiri belum dicoba. Cara (b) dan (c) belum pernah dijalankan karena Docker tidak dipasang. File Docker baru diperiksa sintaksnya (lihat LAPORAN Fase 6b).

---

## 0. Langkah yang sama untuk semua cara

### 0.1 Isi `.env`

Salin `.env.example` menjadi `.env`, lalu isi minimal:

```
LLM_PROVIDER=groq
GROQ_API_KEY=<key dari https://console.groq.com/keys>
GROQ_MODEL=openai/gpt-oss-120b
AUTH_AKTIF=true
SECRET_KEY=<lihat 0.2>
LLM_BATAS_TOKEN_HARIAN=150000
```

`.env` berisi rahasia. Jangan di-commit, jangan dikirim lewat chat, dan jangan disalin ke image Docker (`.dockerignore` sudah mengecualikannya).

### 0.2 Buat `SECRET_KEY`

`SECRET_KEY` dipakai untuk menandatangani token sesi login. Panjangnya **minimal 32 karakter**. Tanpa kunci ini, mode produksi dengan `AUTH_AKTIF=true` menolak berjalan.

```powershell
# Windows (laptop)
backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```
```bash
# Linux (VPS/server)
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Tempel hasilnya ke `.env` sebagai `SECRET_KEY=...`. Bila `SECRET_KEY` diganti, semua pengguna otomatis keluar dan harus masuk lagi.

### 0.3 Buat akun login

Aplikasi tidak punya halaman daftar akun. Akun dibuat oleh pengelola lewat perintah berikut. Sandi ditanyakan dua kali dan tidak tampil di layar.

| Perintah | Laptop (`cd backend` dulu) | Docker |
|---|---|---|
| Tambah akun | `.\.venv\Scripts\python.exe -m app.akun tambah hanif` | `docker compose exec notulen python -m app.akun tambah hanif` |
| Ganti sandi (sesi lama ikut dihapus) | `... -m app.akun ganti-sandi hanif` | `... python -m app.akun ganti-sandi hanif` |
| Hapus akun | `... -m app.akun hapus hanif` | `... python -m app.akun hapus hanif` |
| Daftar akun | `... -m app.akun daftar` | `... python -m app.akun daftar` |

Aturan: username 3–32 karakter (huruf kecil, angka, `.` `_` `-`), sandi minimal 8 karakter. Sandi disimpan sebagai hash scrypt. Setelah 5 kali salah sandi dalam 5 menit, username itu diblokir sementara selama 5 menit.

### 0.4 Variabel penting untuk deploy

| Variabel | Bawaan | Keterangan |
|---|---|---|
| `APP_MODE` | `dev` | `produksi` = frontend dilayani FastAPI, `/docs` mati, cookie `Secure`. `run_prod.ps1` dan Docker sudah mengisinya |
| `AUTH_AKTIF` | `false` | **Isi `true` untuk deploy.** `false` + produksi = hanya 127.0.0.1 yang dilayani. Docker selalu `true` |
| `SECRET_KEY` | (dev: dibuat otomatis di `DATA_DIR/.secret_key`) | Wajib di produksi bila `AUTH_AKTIF=true`, minimal 32 karakter |
| `COOKIE_SECURE` | `true` di produksi | Cookie hanya dikirim lewat HTTPS. Jangan dimatikan bila aplikasi dibuka dari internet |
| `SESI_HARI` | `7` | Lama sesi login (hari) |
| `CORS_ORIGINS` | kosong | Biarkan kosong untuk mode satu port. Isi (pisahkan dengan koma) hanya bila frontend dilayani dari domain lain |
| `STT_PROVIDER` | `local` | `local` = Whisper di mesin ini, `groq` = Groq `whisper-large-v3-turbo` |
| `WHISPER_DEVICE` | `cuda` | `cpu` bila tidak ada GPU NVIDIA |
| `DATA_DIR` | `data/` di folder proyek | Lokasi rekaman, transkrip, database, indeks Chroma, dan cache model. Docker: `/data` (volume) |
| `DATABASE_URL` | kosong = SQLite di `DATA_DIR` | Untuk satu server, SQLite sudah cukup |
| `FRONTEND_DIST` | `frontend/dist` | Folder hasil `npm run build` |

Zona waktu server tidak perlu diatur. Tanggal bawaan unggah, pergantian hari untuk `LLM_BATAS_TOKEN_HARIAN`, dan jam di halaman maupun ekspor notulen selalu memakai WIB (Asia/Jakarta), walaupun server Docker/VPS berjalan dalam UTC. Waktu kejadian tetap disimpan dalam UTC di database.

---

## (a) Laptop + Cloudflare Tunnel

Aplikasi berjalan di laptop. Cloudflare Tunnel membuat alamat HTTPS publik tanpa membuka port router. Laptop harus tetap menyala dan terhubung internet selama aplikasi dipakai.

### a.1 Jalankan aplikasi dalam mode produksi

```powershell
cd C:\Project\notulen-rapat
powershell -ExecutionPolicy Bypass -File .\run_prod.ps1          # build frontend bila belum ada
powershell -ExecutionPolicy Bypass -File .\run_prod.ps1 -Build   # setelah frontend diubah
```

Pastikan `.env` berisi `AUTH_AKTIF=true` dan `SECRET_KEY`, serta akun sudah dibuat (0.3). Skrip ini memeriksa `SECRET_KEY` bila login aktif (nilainya tidak dicetak), mem-build frontend bila perlu, mengingatkan bila belum ada akun atau bila login mati, lalu menjalankan aplikasi di **http://127.0.0.1:8000**. Alamat itu bisa langsung dibuka di Chrome/Edge laptop ini untuk mencoba. Browser memperlakukan `127.0.0.1` sebagai alamat aman, jadi cookie `Secure` tetap jalan.

Tanpa `AUTH_AKTIF=true`, tunnel di langkah berikutnya akan selalu mendapat 403 (lihat catatan di awal panduan).

Jangan jalankan `run_dev.ps1` dan `run_prod.ps1` bersamaan. Keduanya memakai port 8000 dan database yang sama.

### a.2 Pasang `cloudflared`

```powershell
winget install --id Cloudflare.cloudflared -e
```

### a.3 Pilihan 1: tunnel cepat (tanpa domain, alamat acak)

Buka terminal kedua:

```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```

`cloudflared` menampilkan alamat seperti `https://xxxx-xxxx.trycloudflare.com`. Bagikan alamat itu ke tim. Alamatnya berganti setiap kali perintah dijalankan ulang, dan Cloudflare menyebut tunnel cepat hanya untuk uji coba.

### a.4 Pilihan 2: tunnel bernama (alamat tetap, butuh domain di Cloudflare)

```powershell
cloudflared tunnel login                                   # buka browser, pilih domain
cloudflared tunnel create notulen
cloudflared tunnel route dns notulen notulen.domainkamu.id
```

Buat `%USERPROFILE%\.cloudflared\config.yml`:

```yaml
tunnel: notulen
credentials-file: C:\Users\<nama>\.cloudflared\<ID-TUNNEL>.json
ingress:
  - hostname: notulen.domainkamu.id
    service: http://127.0.0.1:8000
  - service: http_status:404
```

Lalu jalankan `cloudflared tunnel run notulen`.

### a.5 Catatan

- **Ukuran unggahan.** Paket gratis Cloudflare membatasi satu permintaan ±100 MB. MP3/M4A rapat 30 menit biasanya 15–30 MB, jadi aman. WAV mentah 30 menit bisa melebihi 300 MB. Ubah dulu ke MP3/M4A, atau unggah langsung di laptop lewat http://127.0.0.1:8000.
- **Lapisan tambahan (opsional).** Bila memakai tunnel bernama, Cloudflare Zero Trust → Access bisa mewajibkan email tertentu sebelum halaman login tampil.
- **Rekam langsung dari HP** butuh alamat HTTPS seperti tunnel ini. Lewat `http://<IP-laptop>:8000` di jaringan lokal, browser menolak akses mikrofon dan aplikasi menampilkan pesannya.
- Rekaman tetap tersimpan di `data/` laptop. Kalau `STT_PROVIDER=local`, audio tidak dikirim ke pihak lain. Yang dikirim ke Groq hanya transkrip (untuk notulen dan chatbot).

---

## (b) VPS tanpa GPU + STT Groq

Transkripsi dikerjakan oleh Groq `whisper-large-v3-turbo`, jadi VPS tidak perlu GPU. Rapat 2 menit selesai ditranskripsi ±1,6 detik dalam uji audio dummy.

### b.1 Spesifikasi VPS (perkiraan)

- Linux 64-bit (x86_64), mis. Ubuntu 24.04
- RAM ≥ 2 GB (4 GB lebih longgar). Model embedding e5-small dan PyTorch CPU tetap berjalan di VPS untuk chatbot.
- Disk ≥ 15 GB. Image Docker CPU, cache model e5 (±470 MB), dan rekaman.
- Domain yang diarahkan (DNS A record) ke IP VPS

### b.2 Pasang Docker

Ikuti panduan resmi Docker Engine untuk distro VPS: https://docs.docker.com/engine/install/. Pastikan `docker compose version` berjalan.

### b.3 Ambil kode dan isi `.env`

```bash
git clone <repo> notulen-rapat && cd notulen-rapat
cp .env.example .env
nano .env
```

Selain isian di 0.1, tambahkan:

```
STT_PROVIDER=groq
GROQ_STT_MODEL=whisper-large-v3-turbo
```

`docker-compose.yml` sudah mengisi `APP_MODE=produksi`, `DATA_DIR=/data`, dan `WHISPER_DEVICE=cpu`. Nilai itu menimpa isi `.env`.

### b.4 Build dan jalankan

```bash
docker compose up -d --build
docker compose logs -f notulen                         # tunggu "Application startup complete"
docker compose exec notulen python -m app.akun tambah hanif
curl http://127.0.0.1:8000/api/health                  # {"status":"ok","mode":"produksi","stt_provider":"groq",...}
```

Port 8000 hanya terbuka untuk `127.0.0.1` VPS. Akses dari internet harus lewat reverse proxy HTTPS (b.5).

### b.5 HTTPS dengan Caddy

Caddy mengurus sertifikat Let's Encrypt otomatis. Pasang Caddy (https://caddyserver.com/docs/install), lalu isi `/etc/caddy/Caddyfile`:

```
notulen.domainkamu.id {
    reverse_proxy 127.0.0.1:8000
}
```

```bash
sudo systemctl reload caddy
```

Bila memakai Nginx, naikkan batas unggahan (bawaan Nginx hanya 1 MB), mis. `client_max_body_size 300m;`, dan perpanjang `proxy_read_timeout`.

Cara lain: tanpa domain sendiri, pakai Cloudflare Tunnel seperti (a), tetapi `cloudflared` dipasang di VPS.

### b.6 Batas dan privasi STT Groq

- **Audio rapat dikirim ke Groq.** Beri tahu peserta rapat sebelum merekam, dan baca kebijakan data Groq. Bila audio tidak boleh keluar, pakai cara (a) atau (c).
- File dikonversi ke FLAC 16 kHz mono. Bila hasilnya lebih dari `GROQ_STT_MAKS_MB` (bawaan 24 MB, ±15 menit audio; audio dummy 129 detik menjadi 3,5 MB FLAC), file dipecah otomatis dengan tumpang tindih 5 detik. Rapat 30 menit menjadi ±2–3 potongan.
- Batas akun gratis dibatasi per jam dan per hari dalam **detik audio** (ASH/ASD), selain jumlah permintaan per hari. Angka terbaru ada di https://console.groq.com/settings/limits. Bila batas tercapai, status rapat menjadi *Gagal* dengan pesan kapan bisa dicoba lagi. Setelah itu klik **Proses ulang**.
- Groq kadang berhenti sebelum akhir audio. Aplikasi mendeteksi celah ≥ `GROQ_STT_CELAH_DETIK` (bawaan 8 detik) dan mengirim ulang bagian itu (lihat LAPORAN Fase 6b).

---

## (c) Server GPU (NVIDIA)

Semua diproses di server sendiri: Whisper `large-v3-turbo` di GPU, embedding di server. Hanya transkrip yang dikirim ke LLM (Groq), kecuali `LLM_PROVIDER=ollama`.

### c.1 Syarat server

- Linux x86_64 dengan GPU NVIDIA ≥ 6 GB VRAM. Di laptop pengembang, `large-v3-turbo` float16 memakai ±2–3 GB.
- Driver NVIDIA terbaru. **RTX 50xx (Blackwell) butuh driver ≥ 570** dan CUDA 12.8; image memakai PyTorch `cu128`.
- Docker Engine + **NVIDIA Container Toolkit**: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html. Setelah dipasang:

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
nvidia-smi                                              # GPU harus terlihat di host
```

- Disk ≥ 30 GB. Image GPU besar karena membawa pustaka CUDA, ditambah model Whisper ±1,6 GB.

### c.2 Jalankan

Isi `.env` seperti 0.1 (`STT_PROVIDER` boleh dibiarkan, karena file GPU mengisinya `local`). Lalu:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.gpu.yml exec notulen \
  python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
docker compose -f docker-compose.yml -f docker-compose.gpu.yml exec notulen python -m app.akun tambah hanif
```

Baris kedua harus mencetak `True <nama GPU>`. Unggahan pertama lebih lama karena model Whisper diunduh ke `/data/cache/huggingface` (sekali saja, ikut tersimpan di volume).

HTTPS: sama dengan b.5 (Caddy) atau Cloudflare Tunnel.

---

## Perawatan

### Cadangan data

Semua data (rekaman, transkrip, notulen, database, indeks, cache model) ada di satu tempat.

- **Laptop:** hentikan aplikasi, lalu salin folder `data\`.
- **Docker:** volume `notulen-data`.

```bash
docker compose stop
docker compose cp notulen:/data ./cadangan-$(date +%F)
docker compose start
```

Cadangan berisi rekaman rapat pribadi. Simpan di tempat yang aksesnya terbatas.

### Memperbarui aplikasi

```bash
git pull
docker compose up -d --build              # data di volume tetap ada
```

Laptop: `git pull`, lalu `run_prod.ps1 -Build`.

### Masalah umum

| Gejala | Penyebab / solusi |
|---|---|
| `SECRET_KEY wajib diisi ...` saat start | Isi `SECRET_KEY` (0.2) |
| 403 `Login tidak aktif (AUTH_AKTIF=false) ...` lewat tunnel/domain | Isi `AUTH_AKTIF=true` + `SECRET_KEY` di `.env`, buat akun, lalu jalankan ulang |
| Log: `PERINGATAN: APP_MODE=produksi tetapi AUTH_AKTIF=false` | Sama seperti di atas. Bila memang hanya dipakai di laptop itu sendiri, peringatan boleh diabaikan |
| `APP_MODE=produksi tetapi frontend belum di-build ...` | Laptop: `run_prod.ps1 -Build`. Docker: build ulang image |
| Selalu kembali ke halaman Masuk | Halaman dibuka lewat `http://` dari alamat selain `127.0.0.1`/`localhost`, sehingga cookie `Secure` tidak dikirim. Buka lewat HTTPS (tunnel/Caddy) |
| `Username atau sandi salah.` padahal benar | Cek `app.akun daftar`. Setelah 5 kali salah, tunggu 5 menit |
| Unggahan gagal di tengah jalan (Cloudflare) | File > 100 MB. Ubah ke MP3/M4A |
| `GROQ_API_KEY ditolak` / `Batas STT Groq tercapai` | Periksa key, atau tunggu batas pulih lalu klik **Proses ulang** |
| `torch.cuda.is_available()` = `False` di container GPU | NVIDIA Container Toolkit belum dikonfigurasi, atau driver terlalu lama untuk CUDA 12.8 |
