"""Penggabungan poin ganda ANTARBAGIAN transkrip (rapat panjang yang dipecah per bagian).

Poin dari bagian yang berbeda bisa menyatakan hal yang sama: ucapan di daerah tumpang tindih
terbaca dua kali, atau keputusan yang diulang pemimpin rapat di bagian lain. Poin dianggap sama bila:

  Syarat wajib (semua):
    - berasal dari bagian yang berbeda (poin dari satu bagian sudah dipisahkan oleh LLM)
    - penanggung jawab cocok (atau salah satunya "tidak disebut")
    - tenggat cocok (atau salah satunya kosong)
    - angka tidak bertentangan (mis. "8 juta" vs "6.500.000")
  Lalu salah satu:
    - isi atau kutipan hampir sama persis (rapidfuzz ≥ 90)
    - kemiripan makna e5 ≥ GABUNG_AMBANG_TINGGI
    - kemiripan makna e5 ≥ GABUNG_AMBANG_SEDANG dan kata kunci pembeda isi banyak yang sama
      (kata topik yang muncul di banyak poin rapat itu, mis. nama produk, tidak dihitung)
  Poin beda kategori (mis. keputusan vs poin penting) hanya digabung dengan bukti kuat
  (isi/kutipan hampir sama atau e5 ≥ GABUNG_AMBANG_TINGGI).

Poin wakil = yang terbukti dan paling lengkap. Poin lain TIDAK dibuang begitu saja: disimpan di
`digabung_dari` (isi, kutipan, menit, status) agar notulis tetap bisa memeriksanya.
"""
import logging
import re
from collections import Counter
from typing import Callable, Optional

from rapidfuzz import fuzz

from . import config
from .bukti import BAGIAN_BERBUKTI, TERBUKTI, normalisasi

log = logging.getLogger(__name__)
Embed = Callable[[list[str]], list[list[float]]]

# Kata umum yang tidak membedakan isi poin
_KATA_UMUM = set("""
yang dan di ke dari untuk pada dengan akan sudah telah ini itu dalam sebagai oleh atau juga harus bisa
agar supaya namun tetapi karena serta tersebut ada adalah para semua setiap lebih masih belum tidak
rapat diputuskan disepakati ditetapkan diputuskan sepakat dijadwalkan direncanakan perlu akan tentang
paling lambat sebelum sesudah setelah hari tanggal jam pukul nanti sekitar sebesar maksimal minimal
the and to of for by in on is be will we should
""".split())
# Kata pengisi di tenggat; yang tersisa adalah inti waktunya (nama hari, tanggal, bulan, ...)
_PENGISI_TENGGAT = set("""
paling lambat sebelum sesudah setelah hari tanggal pada akhir awal jam pukul nanti ini ke di depan
selambat lambatnya the by before on at next end of
""".split())
_TIDAK_DISEBUT = {"", "-", "tidak disebut", "tidak disebutkan", "belum ditentukan", "tidak ada"}
_PRIORITAS_KATEGORI = {"tugas": 0, "keputusan": 1, "poin_penting": 2}


def _kata_kunci(teks: str) -> set[str]:
    # 6 huruf pertama sebagai akar kata kasar: "mengirim"/"mengirimkannya" → "mengir"
    return {w[:6] for w in normalisasi(teks).split() if len(w) > 2 and not w.isdigit() and w not in _KATA_UMUM}


def tumpang_kata(a: str, b: str, abaikan: frozenset = frozenset()) -> float:
    """Koefisien tumpang tindih kata kunci: |A∩B| / min(|A|, |B|). Minimal 2 kata yang sama."""
    ka, kb = _kata_kunci(a) - abaikan, _kata_kunci(b) - abaikan
    sama = len(ka & kb)
    return sama / min(len(ka), len(kb)) if ka and kb and sama >= 2 else 0.0


def kata_topik(teks: list[str]) -> frozenset:
    """Kata yang muncul di banyak poin satu rapat (≥ GABUNG_KATA_TOPIK bagian dari semua poin).
    Kata seperti ini (mis. "kopi", "botol" di rapat tentang penjualan kopi botol) tidak membedakan poin."""
    if len(teks) < 8:
        return frozenset()
    df = Counter(w for t in teks for w in _kata_kunci(t))
    return frozenset(w for w, c in df.items() if c / len(teks) >= config.GABUNG_KATA_TOPIK)


def angka_cocok(a: str, b: str) -> bool:
    """Bertentangan hanya bila keduanya punya angka dan tidak ada satu pun yang sama."""
    na, nb = set(re.findall(r"\d+", a or "")), set(re.findall(r"\d+", b or ""))
    return not (na and nb and not (na & nb))


def pj_cocok(a: str, b: str) -> bool:
    na, nb = normalisasi(a), normalisasi(b)
    if na in _TIDAK_DISEBUT or nb in _TIDAK_DISEBUT:
        return True
    return bool(set(na.split()) & set(nb.split())) or fuzz.token_set_ratio(na, nb) >= 85


def tenggat_cocok(a: str, b: str) -> bool:
    ka = {w for w in normalisasi(a).split() if w not in _PENGISI_TENGGAT}
    kb = {w for w in normalisasi(b).split() if w not in _PENGISI_TENGGAT}
    if not ka or not kb:
        return True
    return bool(ka & kb)


def _hampir_sama(a: dict, b: dict) -> bool:
    if fuzz.token_set_ratio(normalisasi(a["isi"]), normalisasi(b["isi"])) >= 90:
        return True
    ka, kb = normalisasi(a.get("kutipan", "")), normalisasi(b.get("kutipan", ""))
    return bool(ka and kb) and fuzz.ratio(ka, kb) >= 90


def _kos(u, v) -> float:
    return float(sum(x * y for x, y in zip(u, v)))  # vektor sudah dinormalisasi


def _mutu(p: dict, kategori: str) -> tuple:
    """Urutan pemilihan poin wakil: terbukti, lalu paling lengkap."""
    lengkap = 0
    if kategori == "tugas":
        lengkap = (normalisasi(p.get("penanggung_jawab", "")) not in _TIDAK_DISEBUT) + bool(p.get("tenggat"))
    return (p.get("status") == TERBUKTI, lengkap, p.get("skor", 0), len(p.get("isi", "")))


def _embed_bawaan(teks: list[str]) -> list[list[float]]:
    from . import indeks

    return indeks.get_embedder().simetris(teks)


def gabung_poin_ganda(data: dict, embed: Optional[Embed] = None) -> dict:
    """Gabungkan poin bermakna sama dari bagian yang berbeda. Setiap poin wajib punya `_bagian`.
    Mengubah `data` di tempat; mengembalikan ringkasan {jumlah_digabung, metode}."""
    poin = [(k, p) for k in BAGIAN_BERBUKTI for p in data.get(k, [])]
    if len({p.get("_bagian") for _, p in poin}) < 2:
        return {"jumlah_digabung": 0, "metode": "tidak perlu (1 bagian)"}

    metode = "e5 + aturan"
    vektor = None
    try:
        vektor = (embed or _embed_bawaan)([p["isi"] for _, p in poin])
    except Exception as e:  # model embedding tidak tersedia: tetap jalan dengan aturan teks saja
        log.warning("Embedding untuk penggabungan poin gagal (%s); hanya memakai kemiripan teks.", e)
        metode = "aturan teks saja (embedding gagal)"

    tinggi, sedang, min_kata = config.GABUNG_AMBANG_TINGGI, config.GABUNG_AMBANG_SEDANG, config.GABUNG_MIN_KATA
    topik = kata_topik([p["isi"] for _, p in poin])

    def sama(i: int, j: int) -> Optional[float]:
        (ki, a), (kj, b) = poin[i], poin[j]
        if not angka_cocok(a["isi"], b["isi"]):
            return None
        if "tugas" in (ki, kj) and not (pj_cocok(a.get("penanggung_jawab", ""), b.get("penanggung_jawab", ""))
                                       and tenggat_cocok(a.get("tenggat", ""), b.get("tenggat", ""))):
            return None
        kos = _kos(vektor[i], vektor[j]) if vektor is not None else 0.0
        if _hampir_sama(a, b):
            return max(kos, 1.0)
        if kos >= tinggi:
            return kos
        if ki == kj and kos >= sedang and tumpang_kata(a["isi"], b["isi"], topik) >= min_kata:
            return kos
        return None

    # Kelompok: daftar indeks poin. Satu kelompok tidak boleh berisi dua poin dari bagian yang sama.
    kelompok: list[list[int]] = []
    for i in range(len(poin)):
        terbaik, skor_terbaik = None, -1.0
        for g in kelompok:
            if poin[i][1].get("_bagian") in {poin[j][1].get("_bagian") for j in g}:
                continue
            # Wajib cocok dengan SEMUA anggota kelompok (mencegah rantai a~b, b~c, a≁c)
            skor = [sama(i, j) for j in g]
            if all(s is not None for s in skor) and min(skor) > skor_terbaik:
                terbaik, skor_terbaik = g, min(skor)
        if terbaik is None:
            kelompok.append([i])
        else:
            terbaik.append(i)

    hasil = {k: [] for k in BAGIAN_BERBUKTI}
    jumlah = 0
    for g in kelompok:
        wakil = max(g, key=lambda i: (_mutu(poin[i][1], poin[i][0]), -_PRIORITAS_KATEGORI[poin[i][0]]))
        kategori, p = poin[wakil]
        lain = sorted((i for i in g if i != wakil), key=lambda i: poin[i][1].get("detik", 0))
        if lain:
            jumlah += len(lain)
            p["digabung_dari"] = p.get("digabung_dari", []) + [
                {"kategori": poin[i][0], "isi": poin[i][1]["isi"], "kutipan": poin[i][1].get("kutipan", ""),
                 "detik": poin[i][1].get("detik", 0), "status": poin[i][1].get("status", "")} for i in lain]
        hasil[kategori].append(p)
    for k in BAGIAN_BERBUKTI:
        data[k] = hasil[k]
    return {"jumlah_digabung": jumlah, "metode": metode, "kata_topik": sorted(topik)}
