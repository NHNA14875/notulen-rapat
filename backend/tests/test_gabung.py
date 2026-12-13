"""Unit test penggabungan poin ganda antarbagian (gabung.py) dan pemecahan transkrip seimbang.
Semua poin dan transkrip di sini DUMMY. Embedding diganti fungsi palsu yang kemiripannya diatur
langsung (kosinus ditentukan per teks), jadi model e5 tidak diunduh."""
import math

import pytest

from app import config
from app.gabung import angka_cocok, gabung_poin_ganda, kata_topik, pj_cocok, tenggat_cocok, tumpang_kata
from app.notulen import format_baris, pecah_transkrip


def arah(sudut_kos: float) -> list[float]:
    """Vektor satuan 2D dengan kosinus `sudut_kos` terhadap [1, 0]."""
    return [sudut_kos, math.sqrt(max(0.0, 1 - sudut_kos ** 2))]


def embed_dari(peta: dict):
    """Embedding dummy: teks di `peta` → vektornya; teks lain → sumbu sendiri (kosinus 0 ke semua)."""
    def embed(teks):
        n = 2 + len(teks)
        hasil = []
        for i, t in enumerate(teks):
            v = [0.0] * n
            if t in peta:
                v[:len(peta[t])] = peta[t]
            else:
                v[2 + i] = 1.0
            hasil.append(v)
        return hasil
    return embed


def poin(isi, bagian, detik=10.0, kutipan="", status="terbukti", skor=95.0, **lain):
    # Kutipan bawaan kosong agar kemiripan kutipan tidak ikut memengaruhi uji yang tidak membutuhkannya
    return {"isi": isi, "kutipan": kutipan, "detik": detik, "status": status,
            "skor": skor, "_bagian": bagian, **lain}


def notulen(keputusan=(), tugas=(), poin_penting=()):
    return {"ringkasan": "dummy", "keputusan": list(keputusan), "tugas": list(tugas),
            "poin_penting": list(poin_penting)}


# ---------- Aturan dasar ----------
def test_aturan_angka_pj_tenggat():
    assert not angka_cocok("Anggaran maksimal 8 juta", "Anggaran maksimal 6,5 juta")
    assert angka_cocok("Anggaran 6.500.000", "Anggaran maksimal Rp6,5 juta")  # ada angka yang sama (6, 5)
    assert angka_cocok("Anggaran dinaikkan", "Anggaran 8 juta")  # salah satu tanpa angka: tidak bertentangan
    assert pj_cocok("Budi", "Budi (bendahara)") and pj_cocok("tidak disebut", "Sari")
    assert not pj_cocok("Budi", "Sari")
    assert tenggat_cocok("Jumat depan", "paling lambat hari Jumat") and tenggat_cocok("", "Senin")
    assert not tenggat_cocok("Jumat", "Senin")


def test_tumpang_kata_wajib_dua_kata_dan_bisa_mengabaikan_kata_topik():
    a, b = "Produksi kopi botol dihentikan", "Penjualan kopi botol turun"
    assert tumpang_kata(a, b) == pytest.approx(0.5)
    assert tumpang_kata(a, b, abaikan=frozenset({"kopi", "botol"})) == 0.0
    assert tumpang_kata("Laporan keuangan dikirim", "Laporan acara ditunda") == 0.0  # hanya 1 kata sama


def test_kata_topik_hanya_untuk_rapat_dengan_banyak_poin():
    assert kata_topik(["kopi botol a", "kopi botol b"]) == frozenset()
    teks = [f"Kopi botol dummy nomor{i} hal{i}" for i in range(10)]
    assert {"kopi", "botol"} <= kata_topik(teks)


# ---------- Penggabungan ----------
def test_satu_bagian_tidak_diproses():
    data = notulen(keputusan=[poin("Rapat dummy A", 0), poin("Rapat dummy A", 0)])
    r = gabung_poin_ganda(data, embed_dari({}))
    assert r == {"jumlah_digabung": 0, "metode": "tidak perlu (1 bagian)"}
    assert len(data["keputusan"]) == 2


def test_poin_bermakna_sama_dari_bagian_berbeda_digabung():
    a = poin("Seminar dummy dipindah ke aula utama", 0, detik=100, kutipan="kita pindah ke aula utama")
    b = poin("Lokasi seminar dummy berubah menjadi aula", 1, detik=700, kutipan="jadi di aula ya, bukan kelas",
             status="perlu_diperiksa", skor=60)
    data = notulen(keputusan=[a, b])
    r = gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0), b["isi"]: arah(0.97)}))
    assert r["jumlah_digabung"] == 1 and r["metode"] == "e5 + aturan"
    assert len(data["keputusan"]) == 1
    wakil = data["keputusan"][0]
    assert wakil["isi"] == a["isi"]  # wakil = yang terbukti
    # Poin lain tidak hilang: disimpan untuk diperiksa notulis
    assert wakil["digabung_dari"] == [{"kategori": "keputusan", "isi": b["isi"], "kutipan": b["kutipan"],
                                       "detik": 700, "status": "perlu_diperiksa"}]


def test_poin_dari_bagian_yang_sama_tidak_digabung():
    a, b = poin("Konsumsi dummy dipesan dari kantin", 0), poin("Konsumsi dummy dipesan dari kantin", 0)
    c = poin("Hal lain dummy", 1)
    data = notulen(poin_penting=[a, b, c])
    r = gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0)}))
    assert r["jumlah_digabung"] == 0 and len(data["poin_penting"]) == 3


@pytest.mark.parametrize("ubah", [
    {"penanggung_jawab": "Sari"},          # penanggung jawab beda
    {"tenggat": "Senin"},                  # tenggat beda
    {"isi": "Budi dummy mengirim 3 laporan keuangan"},  # angka beda
])
def test_tugas_bertentangan_tidak_digabung_walau_maknanya_mirip(ubah):
    a = poin("Budi dummy mengirim 2 laporan keuangan", 0, penanggung_jawab="Budi", tenggat="Jumat")
    b = {**poin("Budi dummy mengirim 2 laporan keuangan ke grup", 1, penanggung_jawab="Budi", tenggat="Jumat"),
         **ubah}
    data = notulen(tugas=[a, b])
    r = gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0), b["isi"]: arah(0.99)}))
    assert r["jumlah_digabung"] == 0 and len(data["tugas"]) == 2


def test_tugas_tanpa_pj_dan_tenggat_digabung_ke_versi_lengkap():
    a = poin("Mengirim laporan keuangan dummy", 0, detik=50, penanggung_jawab="tidak disebut", tenggat="")
    b = poin("Budi mengirim laporan keuangan dummy", 1, detik=900, penanggung_jawab="Budi",
             tenggat="Jumat depan")
    data = notulen(tugas=[a, b])
    r = gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0), b["isi"]: arah(0.96)}))
    assert r["jumlah_digabung"] == 1
    assert data["tugas"][0]["penanggung_jawab"] == "Budi"  # wakil = yang paling lengkap
    assert data["tugas"][0]["digabung_dari"][0]["isi"] == a["isi"]


def test_kemiripan_sedang_butuh_kata_kunci_yang_sama():
    a = poin("Pendaftaran peserta dummy ditutup lebih awal", 0)
    b = poin("Pendaftaran peserta dummy ditutup minggu ini", 1)
    c = poin("Spanduk acara dummy dicetak ulang", 1)
    sedang = (config.GABUNG_AMBANG_SEDANG + config.GABUNG_AMBANG_TINGGI) / 2
    peta = {a["isi"]: arah(1.0), b["isi"]: arah(sedang), c["isi"]: arah(sedang)}
    data = notulen(poin_penting=[a, b, c])
    r = gabung_poin_ganda(data, embed_dari(peta))
    # b punya kata kunci yang sama dengan a → digabung; c hanya mirip vektornya → tetap terpisah
    assert r["jumlah_digabung"] == 1
    assert sorted(p["isi"] for p in data["poin_penting"]) == sorted([a["isi"], c["isi"]])


def test_kata_topik_tidak_dihitung_sebagai_bukti_kesamaan():
    a = poin("Produksi kopi botol dihentikan", 0)
    b = poin("Penjualan kopi botol turun", 1)
    sedang = (config.GABUNG_AMBANG_SEDANG + config.GABUNG_AMBANG_TINGGI) / 2
    peta = {a["isi"]: arah(1.0), b["isi"]: arah(sedang)}

    # Tanpa poin lain: "kopi botol" masih dianggap kata pembeda → digabung
    data = notulen(poin_penting=[dict(a), dict(b)])
    assert gabung_poin_ganda(data, embed_dari(peta))["jumlah_digabung"] == 1

    # Rapat tentang kopi botol: kata itu muncul di banyak poin → bukan bukti → tidak digabung
    lain = [poin(f"Kopi botol dummy aspek{i} rincian{i}", i % 2) for i in range(8)]
    data = notulen(poin_penting=[dict(a), dict(b)] + lain)
    r = gabung_poin_ganda(data, embed_dari(peta))
    assert r["jumlah_digabung"] == 0 and {"kopi", "botol"} <= set(r["kata_topik"])


def test_beda_kategori_hanya_digabung_dengan_bukti_kuat():
    a = poin("Pendaftaran peserta dummy ditutup lebih awal", 0)
    b = poin("Pendaftaran peserta dummy ditutup minggu ini", 1)
    sedang = (config.GABUNG_AMBANG_SEDANG + config.GABUNG_AMBANG_TINGGI) / 2
    data = notulen(keputusan=[dict(a)], poin_penting=[dict(b)])
    assert gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0), b["isi"]: arah(sedang)}))[
        "jumlah_digabung"] == 0

    data = notulen(keputusan=[dict(a)], poin_penting=[dict(b)])
    assert gabung_poin_ganda(data, embed_dari({a["isi"]: arah(1.0), b["isi"]: arah(0.98)}))[
        "jumlah_digabung"] == 1
    assert len(data["keputusan"]) + len(data["poin_penting"]) == 1


def test_tidak_ada_rantai_kelompok():
    # a~b dan b~c, tetapi a≁c → c tidak boleh ikut kelompok a+b
    a, b, c = poin("Dummy alfa satu", 0), poin("Dummy beta dua", 1), poin("Dummy gama tiga", 2)
    t = math.acos(0.96)
    peta = {a["isi"]: [1.0, 0.0], b["isi"]: [math.cos(t), math.sin(t)],
            c["isi"]: [math.cos(2 * t), math.sin(2 * t)]}
    data = notulen(poin_penting=[a, b, c])
    r = gabung_poin_ganda(data, embed_dari(peta))
    assert r["jumlah_digabung"] == 1 and len(data["poin_penting"]) == 2


def test_embedding_gagal_tetap_menggabungkan_teks_yang_hampir_sama():
    def embed_rusak(teks):
        raise RuntimeError("model embedding dummy tidak tersedia")

    a = poin("Rapat berikutnya dummy diadakan hari Kamis", 0)
    b = poin("Rapat berikutnya dummy diadakan hari Kamis.", 1)
    c = poin("Pertemuan lanjutan dummy dijadwalkan Kamis", 1)
    data = notulen(keputusan=[a, b, c])
    r = gabung_poin_ganda(data, embed_rusak)
    assert r["metode"] == "aturan teks saja (embedding gagal)"
    assert r["jumlah_digabung"] == 1 and len(data["keputusan"]) == 2  # parafrase c tidak digabung tanpa e5


# ---------- Pemecahan transkrip seimbang ----------
def _ukuran(b):
    return sum(len(format_baris(s)) + 1 for s in b)


def test_pecah_transkrip_seimbang_tanpa_sisa_kecil():
    # Transkrip dummy sedikit di atas batas: harus jadi 2 bagian seimbang, bukan bagian besar + sisa kecil
    segmen = [{"id": i, "mulai_detik": i * 10.0, "selesai_detik": i * 10.0 + 9, "teks": f"kalimat dummy {i:03d} " * 3}
              for i in range(60)]
    total = _ukuran(segmen)
    bagian = pecah_transkrip(segmen, maks_karakter=total - 50, overlap_detik=20)
    assert len(bagian) == 2
    ukuran = [_ukuran(b) for b in bagian]
    assert min(ukuran) > 0.4 * max(ukuran)
    assert all(u <= total - 50 for u in ukuran)
    # Semua segmen tercakup dan ada tumpang tindih kecil di sambungan
    assert {s["id"] for b in bagian for s in b} == set(range(60))
    assert bagian[1][0]["mulai_detik"] < bagian[0][-1]["selesai_detik"]
