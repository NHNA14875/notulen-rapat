"""Chatbot tanya jawab rapat: cari potongan relevan → LLM → sumber diverifikasi di kode."""
import time
from typing import Optional

from pydantic import BaseModel, Field

from . import indeks, kuota
from .bukti import TERBUKTI, verifikasi_kutipan
from .ekspor import format_menit
from .llm import get_provider

TIDAK_DITEMUKAN = "Tidak ditemukan di rekaman."


class SumberLLM(BaseModel):
    potongan: int = Field(description="Nomor potongan konteks, misalnya 2 untuk [P2]")
    detik: float = Field(description="Angka detik di kurung siku pada baris tempat kutipan dimulai")
    kutipan: str = Field(description="Potongan teks yang disalin persis dari konteks, dalam bahasa aslinya")


class JawabanLLM(BaseModel):
    ditemukan: bool = Field(description="true bila jawabannya ada di konteks rekaman")
    jawaban: str = Field(description="Jawaban singkat dalam bahasa Indonesia")
    sumber: list[SumberLLM]


SYSTEM_CHAT = f"""Kamu adalah asisten yang menjawab pertanyaan tentang rapat HANYA berdasarkan potongan transkrip rekaman yang diberikan. Setiap potongan diberi label [P1], [P2], dan seterusnya, beserta judul rapat dan tanggalnya. Setiap baris transkrip diawali angka detik di kurung siku.

Aturan:
1. Jawab dalam bahasa Indonesia, singkat dan langsung (1-3 kalimat).
2. Gunakan HANYA informasi dari potongan transkrip. Jangan menebak atau memakai pengetahuan umum.
3. Jika jawabannya tidak ada di potongan transkrip, isi `ditemukan` = false, `jawaban` = "{TIDAK_DITEMUKAN}", dan `sumber` kosong.
4. Jika ditemukan, `sumber` WAJIB berisi minimal satu bukti untuk setiap fakta di jawaban: nomor potongan, detik baris tempat bukti dimulai, dan `kutipan` yang disalin PERSIS kata demi kata dari transkrip (5-25 kata, bahasa asli, jangan diterjemahkan).
5. Jika pertanyaan menyangkut beberapa rapat, sebutkan rapat mana untuk setiap fakta.
6. Transkrip mesin bisa mengandung salah dengar; jangan membetulkan isi kutipan."""


def buat_prompt(pertanyaan: str, potongan: list[dict], info_rapat: dict) -> str:
    bagian = []
    for i, p in enumerate(potongan, 1):
        r = info_rapat.get(p["rapat_id"], {})
        bagian.append(f"[P{i}] Rapat: \"{r.get('judul', '?')}\" ({r.get('tanggal', '?')}), "
                      f"menit {format_menit(p['mulai_detik'])}-{format_menit(p['selesai_detik'])}\n{p['teks']}")
    return "POTONGAN TRANSKRIP:\n\n" + "\n\n".join(bagian) + f"\n\nPERTANYAAN: {pertanyaan}"


def jawab(pertanyaan: str, rapat_id: Optional[int], info_rapat: dict, ambil_segmen,
          provider=None, k: int = 6) -> dict:
    """
    info_rapat: {rapat_id: {"judul", "tanggal"}} untuk rapat yang boleh dicari.
    ambil_segmen: fungsi rapat_id -> segmen transkrip (untuk verifikasi kutipan).
    """
    mulai = time.perf_counter()
    potongan = [p for p in indeks.cari(pertanyaan, rapat_id=rapat_id, k=k) if p["rapat_id"] in info_rapat]
    if not potongan:
        return {"ditemukan": False, "jawaban": TIDAK_DITEMUKAN, "sumber": [], "tanpa_sumber": False,
                "jawaban_dengan_sumber": TIDAK_DITEMUKAN, "jumlah_potongan": 0, "model": "-",
                "penggunaan_llm": {}, "waktu_server_detik": round(time.perf_counter() - mulai, 2)}

    provider = provider or get_provider(tujuan="chat")
    awal = provider.penggunaan.ke_dict()
    with kuota.dicatat(provider, "chat", rapat_id):  # batas harian + catatan token per hari
        hasil = provider.generate_json(SYSTEM_CHAT, buat_prompt(pertanyaan, potongan, info_rapat), JawabanLLM)

    sumber, cache_segmen = [], {}
    if hasil.ditemukan:
        for s in hasil.sumber:
            if not 1 <= s.potongan <= len(potongan):
                continue
            rid = potongan[s.potongan - 1]["rapat_id"]
            if rid not in cache_segmen:
                cache_segmen[rid] = ambil_segmen(rid)
            bukti = verifikasi_kutipan(s.kutipan, s.detik, cache_segmen[rid])
            sumber.append({"rapat_id": rid, "judul": info_rapat[rid]["judul"],
                           "tanggal": info_rapat[rid]["tanggal"], "detik": bukti.detik,
                           "kutipan": s.kutipan, "status": bukti.status, "skor": bukti.skor,
                           "alasan": bukti.alasan})
    teks = hasil.jawaban.strip() if hasil.ditemukan else TIDAK_DITEMUKAN
    terbukti = [s for s in sumber if s["status"] == TERBUKTI]
    rujukan = "; ".join(dict.fromkeys(f"{s['judul']}, menit {format_menit(s['detik'])}" for s in (terbukti or sumber)))
    return {
        "ditemukan": hasil.ditemukan,
        "jawaban": teks,
        "sumber": sumber,
        # Jawaban "ditemukan" tetapi tanpa satu pun kutipan yang terbukti → tampilkan peringatan
        "tanpa_sumber": hasil.ditemukan and not terbukti,
        "jawaban_dengan_sumber": f"{teks} (Sumber: {rujukan})" if hasil.ditemukan and rujukan else teks,
        "jumlah_potongan": len(potongan),
        "model": provider.nama,
        "penggunaan_llm": provider.penggunaan.selisih(awal),
        "waktu_server_detik": round(time.perf_counter() - mulai, 2),
    }
