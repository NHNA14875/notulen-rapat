# Panduan uji akhir: A (manual) vs B (sistem)

Untuk tim: Hanif, Dhimas, Yobby.

Uji ini menjawab dua pertanyaan riset:

- **RQ1 (kualitas):** seberapa lengkap dan akurat notulen serta jawaban chatbot dibanding cara manual?
- **RQ2 (waktu):** berapa banyak waktu yang dihemat untuk membuat notulen dan mencari informasi rapat?

**A** adalah notulis yang bekerja manual: mendengarkan rekaman lalu mengetik notulen. **B** adalah sistem: aplikasi membuat notulen, lalu notulis memeriksa dan menyetujuinya, dan chatbot menjawab pertanyaan.

Semua perintah dijalankan di PowerShell dari folder proyek (`C:\Project\notulen-rapat`). Supaya ringkas, `py` di panduan ini berarti `backend\.venv\Scripts\python.exe`.

---

## 1. Aturan yang tidak boleh dilanggar

1. **Izin peserta.** Rekam dan pakai rapat hanya bila semua peserta setuju. Tulis `ya` di kolom `izin_peserta`. Skrip menolak rapat yang kolomnya bukan `ya`.
2. **Rekaman uji hanya untuk uji.** Rekaman di `data\uji\` tidak boleh dipakai untuk memperbaiki prompt atau aplikasi. Selama uji berlangsung, aplikasi tidak diubah.
3. **Penguji A dan penguji B untuk satu rapat adalah dua orang yang berbeda.**
4. **Jangan mengarang data.** Kalau ada yang terlewat atau gagal, biarkan kosong dan tulis alasannya di kolom `catatan`. Skrip hanya menghitung data yang ada dan menandai hasil sebagai **BELUM LENGKAP**.
5. **Privasi.** Rekaman dan semua isian ada di `data\` dan tidak ikut ke git. Jangan unggah ke grup chat atau drive publik. Bagikan antaranggota tim lewat penyimpanan pribadi saja, lalu hapus sesuai janji kepada peserta.

## 2. Bahan yang dibutuhkan

- **12 rekaman rapat**, masing-masing 15–30 menit.
  - Ada 3 jenis rapat: organisasi, kampus, dan publik (masing-masing ±4).
  - 1–2 di antaranya rapat berbahasa campuran (misalnya Indonesia–Inggris atau Indonesia–Jawa).
  - Format: mp3, wav, m4a, atau webm.
  - Rekam dengan perekam HP/laptop biasa, lalu salin filenya ke `data\uji\`. Jangan memakai **Rekam langsung** di aplikasi untuk rekaman uji. Hasil fitur itu diunggah langsung ke aplikasi dan langsung diproses. Akibatnya filenya tidak masuk ke `data\uji\`, dan kuota LLM terpakai di luar jadwal.
- **30 pertanyaan** tentang isi rapat beserta jawaban benarnya.
- **Kunci jawaban:** semua keputusan, tugas, dan tenggat di setiap rapat.

## 3. Pembagian peran

Setiap peran berbeda pengetahuannya tentang isi rapat. Supaya adil, 12 rekaman dibagi ke 3 kelompok yang masing-masing berisi 4 rapat, dan peran diputar antarkelompok. Usahakan tiap kelompok berisi campuran jenis rapat.

| Kelompok | Penguji A (manual) | Penguji B (sistem) | Kunci 1 + pertanyaan + penilai | Kunci 2 | Penengah kunci |
|---|---|---|---|---|---|
| G1: R01–R04 | Hanif | Dhimas | Yobby | Hanif | Dhimas |
| G2: R05–R08 | Dhimas | Yobby | Hanif | Yobby | Dhimas |
| G3: R09–R12 | Yobby | Hanif | Dhimas | Yobby | Hanif |

Alasan susunan ini:

- **Kunci 1** ditulis oleh orang yang tidak menjadi penguji A atau B di kelompok itu. Orang yang sama menulis pertanyaan dan nanti menilai lembar kelompok itu, jadi ia tidak mengenali gaya tulisan A atau B.
- **Kunci 2** dan **penengah** diambil dari penguji A dan B kelompok itu, satu orang masing-masing. Keduanya baru boleh mengerjakan kunci **setelah tugas A/B mereka selesai dan dikumpulkan**.
- Penguji A dan B sebaiknya **tidak hadir di rapat yang mereka uji**. Kalau tidak bisa dihindari, tulis di `catatan` pada `rapat.csv`.
- Kalau orangnya berbeda dari tabel ini, susun ulang dengan aturan yang sama.

## 4. Urutan kerja

```
1. Persiapan (Hanif)      : rekaman → data\uji\, isi rapat.csv
2. Bersamaan, per kelompok:
   - Penguji A            : notulen manual + catat waktu
   - Hanif                : jalankan_sistem proses  (jangan buka halaman rapat uji di aplikasi!)
   - Kunci 1              : kunci jawaban versi 1 + pertanyaan
3. Penguji A              : jawab pertanyaan kelompoknya secara manual + catat waktu
4. Hanif                  : jalankan_sistem tanya
5. Penguji B              : koreksi notulen di aplikasi → Setujui;  lalu Hanif: jalankan_sistem ambil
6. Kunci 2 → banding-kunci → penengah → kunci_jawaban.csv final
7. Hanif                  : lembar_penilaian buat → penilai mengisi lembar
8. Hanif                  : hitung_metrik → kabari Claude "lanjut Fase 8"
```

Selama langkah 2–5, jangan membicarakan isi rapat antaranggota tim.

## 5. Persiapan (sekali)

```powershell
py -m pip install -r eval\requirements.txt   # sudah terpasang di laptop Hanif
py eval\cek_isian.py                         # pertama kali: menyalin template ke data\eval\isian\
```

Semua isian ada di `data\eval\isian\`. Isian boleh disimpan sebagai `.csv` (pemisah koma atau titik koma, jadi Excel berbahasa Indonesia aman) atau `.xlsx` dengan nama yang sama, misalnya `rapat.xlsx`. Jangan mengubah nama kolom.

Setiap kali selesai mengisi, periksa dengan perintah di bawah. Semua kesalahan ditampilkan sekaligus.

```powershell
py eval\cek_isian.py --tahap sistem    # cukup rapat + pertanyaan (sebelum proses/tanya)
py eval\cek_isian.py --tahap lembar    # + kunci, notulen manual, jawaban manual
py eval\cek_isian.py                   # semua, termasuk waktu manual
```

### `rapat.csv`: satu baris per rekaman

| Kolom | Isi |
|---|---|
| `rapat_id` | `R01` … `R12` (tanpa spasi) |
| `file_audio` | nama file di `data\uji\`, misalnya `R01_rapat_himpunan.m4a` |
| `judul` | judul rapat; skrip memakai judul ini untuk mencocokkan rapat di aplikasi, jadi buat unik |
| `tanggal` | `YYYY-MM-DD` |
| `jenis_rapat` | `organisasi` / `kampus` / `publik` / `lainnya` |
| `bahasa_rapat` | tulis seragam, misalnya `indonesia` atau `campuran`; hasil dipecah per nilai ini |
| `izin_peserta` | `ya` |
| `catatan` | bebas (misalnya "penguji A ikut hadir", "suara kurang jelas") |

### Cara menulis waktu

Semua kolom waktu (`detik`, `detik_sumber`, `detik_ditemukan`, `durasi`) menerima beberapa format:

- `754` (detik)
- `12:34` (menit:detik)
- `1:02:03` (jam:menit:detik)
- `12m34s`
- `2 menit 5 detik`

## 6. Penguji A: notulen manual

1. Siapkan stopwatch. **Mulai** saat rekaman mulai diputar.
2. Dengarkan rekaman dan ketik notulen di editor apa saja. Memutar ulang, mempercepat, dan melompat boleh; semuanya ikut terhitung.
3. Tulis semua **keputusan**, **tugas** (siapa mengerjakan apa, beserta tenggat bila disebut), dan **poin penting**. Jangan menulis yang tidak ada di rekaman. Ringkasan boleh dibuat tetapi tidak dinilai.
4. Kalau berhenti lebih dari 2 menit (istirahat, membalas pesan), **jeda stopwatch**. Aplikasi memakai aturan yang sama untuk penguji B.
5. **Hentikan** stopwatch saat notulen selesai.
6. Sesudah itu, tanpa stopwatch, pindahkan notulen ke `notulen_manual.csv` dan catat waktunya di `waktu_manual.csv`.

`notulen_manual.csv` (satu baris per poin):

| Kolom | Isi |
|---|---|
| `rapat_id` | `R01` |
| `jenis_poin` | `keputusan` / `tugas` / `tenggat` / `poin_penting` |
| `isi` | isi poin |
| `penanggung_jawab`, `tenggat` | untuk tugas, bila disebut |
| `penulis` | nama penguji A |

`waktu_manual.csv`, baris notulen: `jenis = notulen`, `rapat_id = R01`, `durasi = 38:20`, `penguji = Hanif`.

## 7. Kunci 1, kunci 2, dan penengah: kunci jawaban

Setiap penyusun bekerja **sendiri-sendiri** dari rekaman, tanpa melihat notulen A atau B. Simpan versi masing-masing, misalnya `data\eval\kunci\kunci_yobby.csv`. Kolomnya sama dengan `eval\template\kunci_jawaban.csv`, dan `kunci_id` boleh dikosongkan di versi pribadi.

Isi kunci hanya tiga jenis poin:

- **keputusan:** hal yang disepakati atau diputuskan rapat.
- **tugas:** siapa mengerjakan apa. Satu baris per tugas per orang.
- **tenggat:** batas waktu sebuah tugas atau kegiatan, ditulis sebagai **baris terpisah** dari tugasnya. Contoh: tugas "Budi memesan aula kampus" dan tenggat "Pemesanan aula paling lambat Jumat".

Aturan lain:

- Satu informasi = satu baris.
- `detik` diisi dengan saat informasi itu diucapkan di rekaman.
- Poin penting dan diskusi tidak masuk kunci. Kalau A atau B menulisnya dan isinya benar, poin itu dinilai `tidak_ada` (informasi tambahan, bukan kesalahan).
- Tulis hanya yang jelas diucapkan. Hal yang meragukan dibawa ke penengahan.

Setelah kedua versi selesai, bandingkan keduanya:

```powershell
py eval\lembar_penilaian.py banding-kunci data\eval\kunci\kunci_yobby.csv data\eval\kunci\kunci_hanif.csv
```

Hasilnya `data\eval\lembar\banding_kunci.csv`, dengan status per poin:

- `mirip`: kedua penyusun mencatat hal yang sama dengan jenis yang sama.
- `jenis beda`: isinya sama, tetapi jenis poinnya berbeda.
- `periksa`: dipasangkan, tetapi teksnya kurang mirip.
- `hanya penyusun 1` / `hanya penyusun 2`: hanya dicatat salah satu penyusun.

**Penengah** memutuskan setiap baris yang bukan `mirip` dengan mendengarkan rekaman di detik yang disebut. Hasil akhirnya ditulis ke `data\eval\isian\kunci_jawaban.csv` dengan `kunci_id` unik per poin: `R01-K01`, `R01-K02`, dan seterusnya.

## 8. Kunci 1: pertanyaan uji (`pertanyaan.csv`)

Tulis ±10 pertanyaan per kelompok, sehingga totalnya 30.

- 2–3 pertanyaan per rapat, berupa fakta singkat: siapa, kapan, berapa, apa yang diputuskan.
- 2–3 pertanyaan **lintas rapat**: kosongkan `rapat_id`, misalnya "Rapat mana yang membahas iuran anggota?".
- 2–3 pertanyaan yang **jawabannya tidak ada di rekaman**: `jawaban_benar = Tidak ada di rekaman`, `detik_sumber` kosong. Pertanyaan ini menguji apakah chatbot mengarang.

| Kolom | Isi |
|---|---|
| `no` | 1–30, unik |
| `rapat_id` | `R03`, atau kosong untuk lintas rapat |
| `pertanyaan` | kalimat pertanyaan |
| `jawaban_benar` | jawaban singkat |
| `detik_sumber` | saat jawabannya diucapkan di rekaman |

## 9. Penguji A: menjawab pertanyaan secara manual

Penguji A menjawab pertanyaan kelompoknya **sebelum** mengerjakan kunci 2 atau penengahan. Pertanyaan lintas rapat dijawab oleh penguji A kelompok yang sama dengan penulis pertanyaannya.

1. Per pertanyaan, mulai stopwatch saat pertanyaan dibaca.
2. Cari jawabannya dengan cara manual: buka notulen sendiri, lalu dengarkan rekaman bila perlu.
3. Hentikan stopwatch saat jawaban dan menitnya sudah ditulis.

Catat hasilnya di dua file:

- `jawaban_manual.csv`: `no`, `jawaban`, `detik_ditemukan` (menit di rekaman tempat jawaban ditemukan; kosong bila tidak tahu), `penguji`.
- `waktu_manual.csv`: `jenis = pertanyaan`, `no = 7`, `durasi = 2:30`, `penguji`.

## 10. Hanif: menjalankan sistem (B)

Aplikasi harus menyala dulu (`.\run_dev.ps1`). Tidak perlu mengubah `.env`.

```powershell
py eval\cek_isian.py --tahap sistem
py eval\jalankan_sistem.py proses     # unggah semua rekaman → transkrip → notulen, satu per satu
py eval\jalankan_sistem.py status     # lihat kemajuan kapan saja
py eval\jalankan_sistem.py tanya      # kirim 30 pertanyaan ke chatbot (jeda 15 detik antarpertanyaan)
py eval\jalankan_sistem.py ambil      # SETELAH penguji B menyetujui semua notulen
```

- **Jangan membuka halaman rapat uji** di aplikasi selama memantau `proses`. Halaman itu menampilkan notulen, dan membukanya memulai pencatatan waktu koreksi B. Pantau dengan `status`, atau cukup lihat daftar rapat.
- **Kuota Groq.** Satu rapat 15 menit butuh ±10 ribu token, rapat 30 menit ±20 ribu, dan satu pertanyaan ±2,5 ribu. Batas aplikasi 150 ribu token per hari.
  - Rencana: hari 1 `proses` (±6–7 rapat); hari 2 `proses` lagi untuk sisanya, lalu `tanya`. Siapkan hari ke-3 bila rekamannya panjang.
  - Bila muncul **BERHENTI: batas harian tercapai**, jalankan perintah yang sama keesokan harinya. Pekerjaan yang sudah selesai tidak diulang.
  - Mulailah di hari yang kuotanya masih penuh. Lihat juga LAPORAN.md, bagian "BUTUH TINDAKAN HANIF" nomor 1.
- Selama hari uji, jangan memakai aplikasi untuk hal lain: kuotanya ikut terpakai.
- Jangan menghapus rapat uji, menekan **Susun ulang**, **Proses ulang**, atau **Indeks ulang**, dan jangan mengubah `DATA_DIR`. Skrip mencocokkan rapat lewat judulnya dan berhenti dengan peringatan bila ada yang tidak cocok.
- Hasilnya disimpan di `data\eval\sistem\`.
  - Waktu transkripsi, indeks, dan notulen dicatat otomatis.
  - **Waktu menunggu batas token per menit Groq** dicatat terpisah, supaya bisa dibedakan dari waktu kerja sistem.

## 11. Penguji B: koreksi di aplikasi

Penguji B bekerja di laptop Hanif (aplikasi di **http://localhost:5173**). Kerjakan satu rapat sekali duduk.

1. Buka rapat dari daftar. Notulen tampil di halaman rapat, dan **pencatatan waktu langsung berjalan otomatis**. Waktu hanya dihitung saat tab terlihat dan ada aktivitas dalam 2 menit terakhir atau audio sedang diputar.
2. Periksa setiap poin, terutama yang berlabel merah **perlu diperiksa**. Klik menit untuk mendengar bagian rekamannya.
3. Edit, hapus, atau tambah poin seperlunya, lalu tekan **Setujui**. Jangan menekan **Susun ulang**: draf sistem akan diganti dan kuota terpakai.
4. Jangan menekan **Edit lagi** setelah menyetujui, kecuali ada kesalahan serius. Kalau terpaksa, tulis alasannya ke Hanif.

Setelah semua rapat disetujui, Hanif menjalankan `py eval\jalankan_sistem.py ambil`. Skrip memberi tahu rapat mana yang belum disetujui.

## 12. Penilaian (RQ1)

```powershell
py eval\cek_isian.py --tahap lembar
py eval\lembar_penilaian.py buat
```

Hasilnya `data\eval\lembar\lembar_penilaian.xlsx`, dengan isi berikut:

- **Sheet Poin:** semua poin notulen A, B draf (sebelum dikoreksi), dan B final (sesudah disetujui), diacak dan **disamarkan**. Penilai tidak tahu sumber setiap poin, dan poin yang sama persis cukup dinilai sekali.
- **Sheet Jawaban:** semua jawaban A dan B, juga disamarkan.
- **Sheet Petunjuk** dan **sheet Kunci** sebagai rujukan.

Penilai kelompok (lihat tabel di bagian 3) mengisi baris rapat kelompoknya; pakai filter kolom `rapat_id`. Jawaban pertanyaan lintas rapat (`rapat_id` kosong) dinilai oleh penulis pertanyaannya. Kerjakan bergantian pada file yang sama: Yobby, lalu Hanif, lalu Dhimas. Yang diisi hanya kolom kuning.

- **Poin:**
  - `cocok` disertai `kunci_id` (pisahkan dengan `;` bila lebih dari satu).
  - `salah`: keliru atau dikarang.
  - `tidak_ada`: benar, tetapi tidak ada di kunci.
- **Jawaban:**
  - `benar` atau `salah`.
  - Untuk pertanyaan yang jawabannya tidak ada di rekaman, jawaban yang benar adalah yang menyatakan tidak ditemukan.
  - Menit sumber tidak perlu dinilai; dihitung otomatis (±60 detik dari `detik_sumber`).

Aturan bagi penilai:

- Kolom `saran_*` hanya saran dari kemiripan teks yang dihitung di laptop, tanpa kuota. Selalu periksa sendiri.
  - Kalau takut terpengaruh saran, buat lembar dengan `--saran tidak`.
  - `--saran llm` memakai kuota Groq.
- **Jangan membuka `data\eval\lembar\sumber_RAHASIA.csv`.** Isinya sumber setiap kode.
- Kategori (keputusan/tugas/tenggat) **tidak** perlu dinilai. Cukup putuskan apakah isinya cocok; ketepatan kategori dihitung otomatis.

Skrip menolak menimpa lembar yang sudah berisi penilaian. `--timpa` hanya dipakai bila memang ingin membuat ulang, dan semua penilaian lama akan hilang.

## 13. Menghitung hasil

```powershell
py eval\cek_isian.py
py eval\hitung_metrik.py
```

Hasilnya ada di `data\eval\hasil\`:

- **`hasil_metrik.md`:** tabel siap tempel dengan format slide (RQ, Metrik, A: manual, B: sistem).
  - **Poin kunci tercatat (apa pun kategorinya):** recall, yaitu berapa persen poin kunci yang muncul di notulen.
  - **Kategori benar:** poin kunci yang tercatat dengan kategori yang sama. Kunci tenggat dianggap benar bila tercatat sebagai tugas atau tenggat.
  - **Jumlah poin salah**, **jawaban benar dari 30**, dan **jawaban dengan menit sumber yang tepat**.
  - Baris **draf sistem** menunjukkan mutu notulen sistem sebelum dikoreksi penguji B.
  - **RQ2:** rata-rata waktu membuat notulen dan mencari jawaban.
    - Waktu B = proses sistem + koreksi notulis.
    - Waktu tunggu batas Groq ditampilkan terpisah.
    - Penghematan hanya dihitung pada rapat/pertanyaan yang punya waktu A dan B.
  - Tabel dipecah per jenis rapat, per bahasa rapat, dan per jenis poin.
- **Grafik:** `grafik_rq1.png`, `grafik_rq2.png`, `grafik_per_jenis_rapat.png`, `grafik_per_bahasa_rapat.png`.
- **`per_rapat.csv`:** rincian per rapat, dan **`hasil_metrik.json`:** semua angka.

Kalau tertulis **Status data: BELUM LENGKAP**, daftar di bawahnya menyebut apa yang kurang. Angka yang ditampilkan hanya berasal dari data yang ada. Kalau muncul **DATA DUMMY — BUKAN HASIL UJI**, isian yang dipakai adalah contoh dummy: jangan pakai angkanya.

Setelah statusnya **LENGKAP**, kabari Claude: "lanjut Fase 8". Claude akan menulis `eval/HASIL.md` dari angka ini.

## 14. Kalau ada masalah

| Pesan | Tindakan |
|---|---|
| `Isian belum benar` / daftar kesalahan | Perbaiki sesuai daftar, lalu jalankan `cek_isian` lagi |
| `Aplikasi tidak bisa dihubungi` | Jalankan `.\run_dev.ps1` dulu |
| `BERHENTI: batas harian tercapai` | Jalankan perintah yang sama besok |
| `rapat #N di aplikasi ini tidak ada` / `berjudul '...'` | Aplikasi yang berjalan memakai data lain (salah `DATA_DIR` atau `--url`), atau rapat terhapus. Jangan lanjut; tanyakan ke Claude |
| `[R03] GAGAL: ...` saat `proses` | Skrip sudah mencoba ulang sekali. Salin pesannya ke Claude |
| `sudah berisi penilaian. Tidak ditimpa.` | Lembar aman. Pakai `--timpa` hanya bila memang ingin mengulang penilaian |
| Jawaban `tanya` gagal sebagian | Jalankan `tanya` lagi; yang sudah terjawab tidak dikirim ulang |

## 15. Mencoba alat tanpa data asli

Semua skrip sudah diuji dengan data **dummy**: tiga rapat contoh di `eval\contoh_dummy\`, LLM dan STT tiruan, dan penilaian yang disimulasikan. Pengujian itu tidak memakai kuota.

```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest tests\test_eval.py
```
