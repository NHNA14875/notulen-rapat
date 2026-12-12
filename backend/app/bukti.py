"""Verifikasi bukti notulen — dilakukan di kode, BUKAN oleh LLM.

Setiap poin notulen membawa `kutipan` dan `detik`. Kutipan dicocokkan (fuzzy) dengan
transkrip di jendela ±JENDELA_BUKTI_DETIK di sekitar detik yang disebut:
- skor ≥ ambang → status `terbukti`, detik dikoreksi ke segmen tempat kutipan dimulai
- selain itu     → status `perlu_diperiksa` (beserta alasan untuk notulis)
"""
import bisect
import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Optional

from rapidfuzz import fuzz

from . import config

TERBUKTI = "terbukti"
PERLU_DIPERIKSA = "perlu_diperiksa"
BAGIAN_BERBUKTI = ("keputusan", "tugas", "poin_penting")


def normalisasi(teks: str) -> str:
    """Huruf kecil, tanda baca jadi spasi, spasi dirapikan. 'Rp6.500.000,' → 'rp6 500 000'."""
    t = unicodedata.normalize("NFKC", teks or "").lower()
    t = re.sub(r"[\W_]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class HasilBukti:
    status: str
    skor: float
    detik: float
    alasan: str = ""
    saran_detik: Optional[float] = None


def _angka(teks: str) -> list[str]:
    return re.findall(r"\d+", teks)


def _cocokkan(kutipan_n: str, segmen: list) -> tuple[float, Optional[dict], str]:
    """Skor terbaik (0-100) kutipan di dalam gabungan teks `segmen`, segmen tempat kecocokan
    dimulai, dan teks segmen-segmen yang dilalui kecocokan itu."""
    bagian, offset, pos = [], [], 0
    for s in segmen:
        n = normalisasi(s["teks"])
        offset.append(pos)
        bagian.append(n)
        pos += len(n) + 1
    gabungan = " ".join(bagian)
    if not gabungan.strip() or not kutipan_n:
        return 0.0, None, ""
    if len(kutipan_n) > len(gabungan):
        # partial_ratio akan membalik arah (teks pendek dicari di dalam kutipan) sehingga
        # kutipan karangan yang memuat potongan asli bisa bernilai 100. Bandingkan utuh saja.
        return fuzz.ratio(kutipan_n, gabungan), segmen[0], gabungan
    al = fuzz.partial_ratio_alignment(kutipan_n, gabungan)
    # Lewati spasi di awal kecocokan agar tidak jatuh ke segmen sebelumnya
    awal = al.dest_start
    while awal < len(gabungan) and gabungan[awal] == " ":
        awal += 1
    idx = max(0, bisect.bisect_right(offset, awal) - 1)
    idx_akhir = max(idx, bisect.bisect_right(offset, max(awal, al.dest_end - 1)) - 1)
    return al.score, segmen[idx], " ".join(bagian[idx:idx_akhir + 1])


def verifikasi_kutipan(kutipan: str, detik: Optional[float], segmen: list,
                       ambang: Optional[float] = None, jendela: Optional[float] = None,
                       min_kata: Optional[int] = None) -> HasilBukti:
    ambang = config.AMBANG_BUKTI if ambang is None else ambang
    jendela = config.JENDELA_BUKTI_DETIK if jendela is None else jendela
    min_kata = config.MIN_KATA_KUTIPAN if min_kata is None else min_kata
    detik_awal = float(detik) if detik is not None else 0.0
    kutipan_n = normalisasi(kutipan)

    if not kutipan_n:
        return HasilBukti(PERLU_DIPERIKSA, 0.0, detik_awal, "Poin ini tidak punya kutipan.")
    if len(kutipan_n.split()) < min_kata:
        return HasilBukti(PERLU_DIPERIKSA, 0.0, detik_awal,
                          f"Kutipan terlalu pendek (kurang dari {min_kata} kata) untuk dijadikan bukti.")
    if not segmen:
        return HasilBukti(PERLU_DIPERIKSA, 0.0, detik_awal, "Transkrip kosong.")

    di_jendela = [s for s in segmen
                  if s["selesai_detik"] >= detik_awal - jendela and s["mulai_detik"] <= detik_awal + jendela]
    skor, seg, teks_cocok = _cocokkan(kutipan_n, di_jendela) if di_jendela else (0.0, None, "")
    skor = round(skor, 1)
    if seg is not None and skor >= ambang:
        # Fuzzy per karakter tidak peka terhadap satu digit yang berubah ("27" vs "28"),
        # jadi setiap angka di kutipan wajib ada persis di bagian transkrip yang cocok.
        ada = set(_angka(teks_cocok))
        beda = [a for a in _angka(kutipan_n) if a not in ada]
        if beda:
            return HasilBukti(PERLU_DIPERIKSA, skor, float(seg["mulai_detik"]),
                              f"Kalimatnya mirip transkrip di detik {seg['mulai_detik']:.0f}, tetapi angka "
                              f"{', '.join(beda)} tidak ada di sana. Periksa angka/tanggalnya.")
        return HasilBukti(TERBUKTI, skor, float(seg["mulai_detik"]))

    # Tidak cocok di sekitar detik yang disebut. Cari di seluruh transkrip hanya sebagai SARAN.
    skor_global, seg_global, _ = _cocokkan(kutipan_n, segmen)
    if seg_global is not None and skor_global >= ambang:
        return HasilBukti(
            PERLU_DIPERIKSA, skor, detik_awal,
            f"Kutipan tidak ditemukan di sekitar menit yang disebut, tetapi mirip dengan transkrip "
            f"di detik {seg_global['mulai_detik']:.0f}. Periksa apakah waktunya salah.",
            saran_detik=float(seg_global["mulai_detik"]))
    return HasilBukti(PERLU_DIPERIKSA, skor, detik_awal,
                      f"Kutipan tidak ditemukan di transkrip (kemiripan tertinggi {skor:.0f}, "
                      f"ambang {ambang:.0f}). Mungkin dikarang atau diparafrasekan oleh LLM.")


def verifikasi_notulen(notulen: dict, segmen: list, ambang: Optional[float] = None,
                       jendela: Optional[float] = None) -> dict:
    """Menambahkan status/skor/alasan ke setiap poin, mengoreksi detik. Mengubah `notulen` di tempat."""
    for bagian in BAGIAN_BERBUKTI:
        for poin in notulen.get(bagian, []):
            detik_llm = poin.get("detik_llm", poin.get("detik"))
            hasil = verifikasi_kutipan(poin.get("kutipan", ""), detik_llm, segmen, ambang, jendela)
            poin["detik_llm"] = detik_llm
            poin.update({k: v for k, v in asdict(hasil).items()})
    return notulen


def ringkasan_status(notulen: dict) -> dict:
    jumlah = {TERBUKTI: 0, PERLU_DIPERIKSA: 0}
    for bagian in BAGIAN_BERBUKTI:
        for poin in notulen.get(bagian, []):
            jumlah[poin.get("status", PERLU_DIPERIKSA)] = jumlah.get(poin.get("status"), 0) + 1
    return jumlah
