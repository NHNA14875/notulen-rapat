"""Unit test verifikasi bukti. Transkrip di sini DUMMY (dari rapat sintetis TTS)."""
import pytest

from app.bukti import (PERLU_DIPERIKSA, TERBUKTI, normalisasi, verifikasi_kutipan,
                       verifikasi_notulen)

# dummy
SEGMEN = [
    {"id": 0, "mulai_detik": 0.0, "selesai_detik": 2.0, "teks": "Selamat pagi semuanya."},
    {"id": 1, "mulai_detik": 3.1, "selesai_detik": 7.2,
     "teks": "Kita mulai rapat persiapan Seminar Nasional Himpunan Mahasiswa."},
    {"id": 2, "mulai_detik": 18.1, "selesai_detik": 24.4,
     "teks": "Untuk tanggal, saya usulkan seminar diadakan hari Sabtu, 27 Februari, di Aula Utama Kampus."},
    {"id": 3, "mulai_detik": 27.4, "selesai_detik": 36.5,
     "teks": "Kalau tidak ada, kita putuskan seminar di lasanakan hari Sabtu, 27 Februari, di Aula Utama."},
    {"id": 4, "mulai_detik": 47.4, "selesai_detik": 50.3,
     "teks": "I can follow up with the second speaker by email."},
    {"id": 5, "mulai_detik": 51.0, "selesai_detik": 53.5,
     "teks": "I will send the invitation letter before Friday."},
    {"id": 6, "mulai_detik": 72.8, "selesai_detik": 76.6, "teks": "8 juta terlalu besar"},
    {"id": 7, "mulai_detik": 76.6, "selesai_detik": 84.3,
     "teks": "Kita sepakati anggaran maksimal Rp6.500.000 dan biaya konsumsi dikurangi"},
    {"id": 8, "mulai_detik": 84.3, "selesai_detik": 91.8,
     "teks": "Baik, saya akan merevisi rincian anggaran dan mengirimkannya ke grup paling lambat hari Rabu depan"},
    {"id": 9, "mulai_detik": 200.0, "selesai_detik": 204.0,
     "teks": "Rapat berikutnya hari Senin jam 3 sore."},
]


def test_normalisasi():
    assert normalisasi("Rp6.500.000, dan  BIAYA!") == "rp6 500 000 dan biaya"
    assert normalisasi("") == ""


def test_kutipan_persis_terbukti():
    h = verifikasi_kutipan("Kita sepakati anggaran maksimal Rp6.500.000", 80, SEGMEN)
    assert h.status == TERBUKTI
    assert h.skor == 100
    assert h.detik == 76.6


def test_kutipan_tanpa_tanda_baca_dan_huruf_besar_tetap_terbukti():
    h = verifikasi_kutipan("kita sepakati anggaran maksimal rp6 500 000", 80, SEGMEN)
    assert h.status == TERBUKTI


def test_kutipan_sedikit_salah_ketik_terbukti():
    h = verifikasi_kutipan("Kita sepakati angaran maksimall Rp6.500.000 dan biaya konsumsi dikurangin", 80, SEGMEN)
    assert h.status == TERBUKTI
    assert 85 <= h.skor < 100
    assert h.detik == 76.6


def test_kutipan_karangan_perlu_diperiksa():
    h = verifikasi_kutipan("Anggaran disetujui sebesar sepuluh juta rupiah oleh fakultas", 80, SEGMEN)
    assert h.status == PERLU_DIPERIKSA
    assert h.skor < 80
    assert h.saran_detik is None
    assert "tidak ditemukan" in h.alasan


def test_kutipan_terjemahan_perlu_diperiksa():
    # Kutipan wajib bahasa asli; terjemahan Indonesia dari ucapan berbahasa Inggris tidak boleh lolos
    h = verifikasi_kutipan("Saya akan mengirim surat undangan sebelum hari Jumat", 51, SEGMEN)
    assert h.status == PERLU_DIPERIKSA


def test_kutipan_asli_ditambah_karangan_perlu_diperiksa():
    h = verifikasi_kutipan("8 juta terlalu besar sehingga ketua memutuskan membatalkan konsumsi dan sertifikat",
                           73, SEGMEN)
    assert h.status == PERLU_DIPERIKSA


def test_detik_dikoreksi_ke_segmen_yang_cocok():
    # LLM menyebut detik 60, padahal kutipan ada di segmen 84.3 (masih dalam jendela ±60)
    h = verifikasi_kutipan("merevisi rincian anggaran dan mengirimkannya ke grup", 60, SEGMEN)
    assert h.status == TERBUKTI
    assert h.detik == 84.3


def test_kutipan_melintasi_dua_segmen():
    h = verifikasi_kutipan("second speaker by email. I will send the invitation letter", 47, SEGMEN)
    assert h.status == TERBUKTI
    assert h.detik == 47.4


def test_kutipan_di_luar_jendela_beri_saran_detik():
    h = verifikasi_kutipan("Rapat berikutnya hari Senin jam 3 sore", 20, SEGMEN)
    assert h.status == PERLU_DIPERIKSA
    assert h.saran_detik == 200.0


def test_kutipan_terlalu_pendek_atau_kosong():
    assert verifikasi_kutipan("Setuju", 38, SEGMEN).status == PERLU_DIPERIKSA
    assert verifikasi_kutipan("", 38, SEGMEN).status == PERLU_DIPERIKSA


def test_transkrip_kosong():
    assert verifikasi_kutipan("kita sepakati anggaran maksimal", 0, []).status == PERLU_DIPERIKSA


def test_kutipan_lebih_panjang_dari_jendela_tidak_lolos_otomatis():
    segmen_pendek = [{"id": 0, "mulai_detik": 0.0, "selesai_detik": 2.0, "teks": "rapat dimulai"}]
    h = verifikasi_kutipan("rapat dimulai lalu semua peserta sepakat menaikkan iuran bulanan", 0, segmen_pendek)
    assert h.status == PERLU_DIPERIKSA


@pytest.mark.parametrize("ambang,diharapkan", [(80, TERBUKTI), (99.5, PERLU_DIPERIKSA)])
def test_ambang_bisa_diatur(ambang, diharapkan):
    h = verifikasi_kutipan("Kita sepakati angaran maksimal Rp6.500.000", 80, SEGMEN, ambang=ambang)
    assert h.status == diharapkan


def test_verifikasi_notulen_mengisi_status_semua_bagian():
    notulen = {  # dummy
        "ringkasan": "dummy",
        "keputusan": [{"isi": "Anggaran maks 6,5 juta", "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000",
                       "detik": 70}],
        "tugas": [{"penanggung_jawab": "Ardi", "isi": "Revisi anggaran", "tenggat": "Rabu depan",
                   "kutipan": "saya akan merevisi rincian anggaran", "detik": 85}],
        "poin_penting": [{"isi": "Dosen tamu dari luar negeri", "kutipan": "dosen tamu dari Jepang akan hadir",
                          "detik": 10}],
    }
    verifikasi_notulen(notulen, SEGMEN)
    assert notulen["keputusan"][0]["status"] == TERBUKTI
    assert notulen["keputusan"][0]["detik"] == 76.6
    assert notulen["keputusan"][0]["detik_llm"] == 70
    assert notulen["tugas"][0]["status"] == TERBUKTI
    assert notulen["poin_penting"][0]["status"] == PERLU_DIPERIKSA
    assert notulen["poin_penting"][0]["alasan"]


def test_angka_diubah_perlu_diperiksa_walau_skor_tinggi():
    # Hanya satu digit beda ("27" → "28"): skor fuzzy tinggi, tetapi angka wajib sama persis
    h = verifikasi_kutipan("seminar diadakan hari Sabtu, 28 Februari, di Aula Utama Kampus", 20, SEGMEN)
    assert h.skor >= 80
    assert h.status == PERLU_DIPERIKSA
    assert "28" in h.alasan


def test_angka_sama_tetap_terbukti():
    h = verifikasi_kutipan("seminar diadakan hari Sabtu, 27 Februari, di Aula Utama Kampus", 20, SEGMEN)
    assert h.status == TERBUKTI
