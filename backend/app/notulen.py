"""Penyusunan notulen berbukti dari transkrip bertanda waktu."""
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Callable, Optional

from pydantic import BaseModel, Field

from . import config, kuota
from .bukti import BAGIAN_BERBUKTI, ringkasan_status, verifikasi_notulen
from .gabung import Embed, gabung_poin_ganda
from .llm import LLMError, LLMProvider, get_provider

log = logging.getLogger(__name__)
# Batas bawah pemecahan ulang otomatis (karakter per bagian)
MAKS_KARAKTER_MINIMUM = 2000


# ---------- Skema structured output ----------
class Keputusan(BaseModel):
    isi: str = Field(description="Isi keputusan, dalam bahasa Indonesia")
    kutipan: str = Field(description="Potongan teks yang disalin persis dari transkrip, dalam bahasa aslinya")
    detik: float = Field(description="Angka detik di kurung siku pada baris tempat kutipan dimulai")


class Tugas(BaseModel):
    penanggung_jawab: str = Field(description="Nama/pihak yang ditugaskan, atau 'tidak disebut'")
    isi: str = Field(description="Isi tugas, dalam bahasa Indonesia")
    tenggat: str = Field(description="Batas waktu seperti yang diucapkan; string kosong bila tidak ada")
    kutipan: str = Field(description="Potongan teks yang disalin persis dari transkrip, dalam bahasa aslinya")
    detik: float = Field(description="Angka detik di kurung siku pada baris tempat kutipan dimulai")


class PoinPenting(BaseModel):
    isi: str = Field(description="Isi poin penting, dalam bahasa Indonesia")
    kutipan: str = Field(description="Potongan teks yang disalin persis dari transkrip, dalam bahasa aslinya")
    detik: float = Field(description="Angka detik di kurung siku pada baris tempat kutipan dimulai")


class NotulenLLM(BaseModel):
    ringkasan: str = Field(description="Ringkasan rapat 3-5 kalimat dalam bahasa Indonesia")
    keputusan: list[Keputusan]
    tugas: list[Tugas]
    poin_penting: list[PoinPenting]


class RingkasanGabungan(BaseModel):
    ringkasan: str = Field(description="Ringkasan rapat 3-5 kalimat dalam bahasa Indonesia")


# ---------- Prompt ----------
SYSTEM_NOTULEN = """Kamu adalah notulis rapat yang teliti dan jujur. Kamu menerima transkrip rapat hasil speech-to-text. Setiap baris diawali angka detik mulai di dalam kurung siku, misalnya "[83.4] teks".

Susun notulen dengan aturan berikut:
1. Bahasa: tulis `ringkasan` dan semua `isi`, `penanggung_jawab`, dan `tenggat` dalam bahasa Indonesia, walaupun rapat memakai bahasa Inggris, bahasa daerah, atau campuran.
2. Kutipan: setiap poin WAJIB punya `kutipan`, yaitu potongan teks 5-25 kata yang disalin PERSIS kata demi kata dari transkrip, dalam bahasa aslinya. Jangan menerjemahkan, meringkas, membetulkan ejaan, atau menggabungkan kalimat dari tempat yang berbeda. Ambil kutipan dari satu baris transkrip bila memungkinkan. Kutipan harus memuat inti poin (tindakan yang diputuskan, angka, nama, atau tenggat), bukan hanya kalimat pembuka seperti "masalahnya ada tiga".
3. Detik: `detik` adalah angka di kurung siku pada baris tempat kutipan dimulai.
4. Kejujuran: jangan menambah informasi yang tidak ada di transkrip (nama, tanggal, angka, alasan). Jika tidak yakin suatu informasi benar-benar ada di transkrip, jangan ditulis. Jika informasinya ada tetapi tidak yakin apakah sudah diputuskan, tulis sebagai poin_penting, bukan keputusan.
5. Kategori:
   - keputusan: hal yang disepakati atau ditetapkan dalam rapat. Termasuk ketika pemimpin rapat menyetujui suatu usulan atau menyatakan apa yang akan dilakukan (misalnya "saya setuju dengan usulan ..., jadi kita akan ...", "diputuskan ...", "itu keputusan rapat hari ini") dan tidak ada yang menolak. Yang dicatat adalah ISI keputusannya (apa yang akan dilakukan), bukan kalimat yang hanya menyatakan bahwa keputusan sudah dibuat. Bila pemimpin rapat menutup pembahasan dengan "apakah semua setuju dengan keputusan ini?" atau "itu keputusan rapat hari ini", maka hal-hal yang ia nyatakan akan dilakukan tepat sebelumnya adalah keputusan. Keputusan sering muncul menjelang akhir rapat dan sering dibacakan ulang dalam kesimpulan; periksa bagian itu dengan teliti.
   - tugas: pekerjaan yang harus dilakukan oleh orang, jabatan, atau divisi tertentu (misalnya "Ardi akan mengirim ...", "manajer keuangan harus ...", "divisi pemasaran menyiapkan ..."). Kalimat seperti itu tetap ditulis sebagai tugas walaupun diucapkan bersama keputusan. `penanggung_jawab` = nama, jabatan, atau divisi yang disebut di transkrip (tulis "tidak disebut" bila tidak ada). `tenggat` = batas waktu persis seperti yang diucapkan, misalnya "hari Jumat" atau "paling lambat Rabu depan" (string kosong bila tidak ada).
   - poin_penting: informasi penting lain yang bukan keputusan atau tugas: fakta, angka, masalah, penyebab, dan usulan yang belum disetujui.
   Jangan menulis hal yang sama di dua kategori.
6. Kelengkapan: baca transkrip dari awal sampai akhir. Catat setiap masalah, penyebab, angka penting, usulan, keputusan, dan tugas. Bila pembicara menyebut beberapa hal satu per satu (misalnya tiga masalah atau tiga usulan), tulis setiap hal sebagai poin sendiri. Satu poin berisi satu hal; jangan tambahkan poin yang hanya menyebut jumlahnya ("ada tiga masalah").
7. Tanpa pengulangan: bila hal yang sama diucapkan lagi (misalnya dalam kesimpulan atau pembacaan notulensi), tulis sekali saja dengan kutipan yang paling jelas. Isi kesimpulan bukan poin baru, kecuali kesimpulan itu menegaskan keputusan atau tugas.
8. Jangan mencatat basa-basi dan prosedur rapat: salam, ucapan terima kasih, permintaan maaf, ajakan semangat, pembukaan atau penutupan rapat, mempersilakan orang berbicara, menyerahkan kembali kepada pemimpin rapat, pembacaan notulensi itu sendiri, dan obrolan setelah rapat ditutup.
9. Ringkasan: 3-5 kalimat tentang tujuan rapat dan hasil utamanya (keputusan dan tugas).
10. Transkrip mesin bisa mengandung salah dengar. Jangan menebak kata yang tidak jelas.
11. Daftar boleh kosong bila memang tidak ada isinya."""

SYSTEM_GABUNG = """Kamu menerima beberapa ringkasan dari bagian-bagian berurutan satu rapat yang sama. Gabungkan menjadi satu ringkasan 3-5 kalimat dalam bahasa Indonesia. Jangan menambah informasi yang tidak ada di ringkasan bagian."""


def format_baris(s: dict) -> str:
    return f"[{s['mulai_detik']:.1f}] {s['teks']}"


def buat_prompt(segmen: list, judul: str = "", tanggal: str = "", ke: int = 1, total: int = 1,
                sudah_dicatat: Optional[list[tuple[str, str]]] = None) -> str:
    """`sudah_dicatat` = [(kategori, isi)] dari bagian sebelumnya, agar kesimpulan di bagian akhir
    tidak ditulis ulang sebagai poin baru."""
    kepala = []
    if judul:
        kepala.append(f"Judul rapat: {judul}")
    if tanggal:
        kepala.append(f"Tanggal rapat: {tanggal}")
    if total > 1:
        kepala.append(
            f"Ini bagian {ke} dari {total} transkrip (detik {segmen[0]['mulai_detik']:.0f}-"
            f"{segmen[-1]['selesai_detik']:.0f}). Tulis hanya poin yang ada di bagian ini; "
            "ringkasan cukup untuk bagian ini saja.")
    if sudah_dicatat:
        kepala += ["", "POIN YANG SUDAH DICATAT DARI BAGIAN SEBELUMNYA (jangan ditulis ulang, kecuali bagian "
                       "ini memutuskan atau menugaskannya):"]
        kepala += [f"- [{k}] {isi}" for k, isi in sudah_dicatat]
    return "\n".join(kepala + ["", "TRANSKRIP:"] + [format_baris(s) for s in segmen])


# ---------- Pemecahan & penggabungan transkrip panjang ----------
def pecah_transkrip(segmen: list, maks_karakter: int, overlap_detik: float) -> list[list]:
    """Pecah per batas segmen agar tiap bagian ≤ maks_karakter, dengan sedikit tumpang tindih.
    Ukuran bagian diseimbangkan: 12.216 karakter dengan batas 12.000 menjadi 2 × ±6.100,
    bukan 12.000 + sisa kecil yang hampir seluruhnya berupa daerah tumpang tindih."""
    total = sum(len(format_baris(s)) + 1 for s in segmen)
    if total > maks_karakter and segmen:
        n = math.ceil(total / maks_karakter)
        durasi = max(segmen[-1]["selesai_detik"] - segmen[0]["mulai_detik"], 1.0)
        tambahan_overlap = total / durasi * overlap_detik  # karakter yang diulang di awal tiap bagian
        maks_karakter = min(maks_karakter, math.ceil(total / n + tambahan_overlap))
    bagian, kini, ukuran = [], [], 0
    for s in segmen:
        panjang = len(format_baris(s)) + 1
        if kini and ukuran + panjang > maks_karakter:
            bagian.append(kini)
            batas = kini[-1]["selesai_detik"] - overlap_detik
            sisa = [x for x in kini if x["mulai_detik"] >= batas]
            ukuran_sisa = sum(len(format_baris(x)) + 1 for x in sisa)
            if ukuran_sisa + panjang > maks_karakter // 2:  # tumpang tindih tidak boleh mendominasi
                sisa, ukuran_sisa = [], 0
            kini, ukuran = sisa, ukuran_sisa
        kini.append(s)
        ukuran += panjang
    if kini:
        bagian.append(kini)
    return bagian


def gabungkan(hasil_bagian: list[NotulenLLM], provider: Optional[LLMProvider]) -> dict:
    """Kumpulkan poin semua bagian (ditandai `_bagian`) dan susun ringkasan gabungan.
    Poin ganda antarbagian digabung SETELAH diverifikasi (lihat gabung.py)."""
    data = {"ringkasan": "", "keputusan": [], "tugas": [], "poin_penting": []}
    for i, h in enumerate(hasil_bagian):
        for nama in BAGIAN_BERBUKTI:
            for poin in getattr(h, nama):
                data[nama].append({**poin.model_dump(), "_bagian": i})
    if len(hasil_bagian) == 1:
        data["ringkasan"] = hasil_bagian[0].ringkasan
    else:
        teks = "\n\n".join(f"Bagian {i + 1}: {h.ringkasan}" for i, h in enumerate(hasil_bagian))
        data["ringkasan"] = provider.generate_json(SYSTEM_GABUNG, teks, RingkasanGabungan).ringkasan
    return data


# ---------- Fungsi utama ----------
def susun_notulen(segmen: list, judul: str = "", tanggal: str = "",
                  provider: Optional[LLMProvider] = None, maks_karakter: Optional[int] = None,
                  progres: Callable[[float], None] = lambda p: None, embed: Optional[Embed] = None,
                  rapat_id: Optional[int] = None) -> dict:
    """Transkrip → notulen terverifikasi (dict siap disimpan sebagai JSON)."""
    mulai = time.perf_counter()
    maks = maks_karakter or config.NOTULEN_MAKS_KARAKTER
    penggunaan: dict = {}
    if not segmen:
        data = {"ringkasan": "Transkrip kosong: tidak ada ucapan yang terdeteksi di rekaman.",
                "keputusan": [], "tugas": [], "poin_penting": []}
        nama_model, jumlah_bagian = "-", 0
    else:
        provider = provider or get_provider()
        nama_model = provider.nama
        awal = provider.penggunaan.ke_dict()
        if provider.maks_karakter_transkrip:  # mis. batas token per menit Groq
            maks = min(maks, provider.maks_karakter_transkrip)
        with kuota.dicatat(provider, "notulen", rapat_id):  # batas harian + catatan token per hari
            while True:
                bagian = pecah_transkrip(segmen, maks, config.NOTULEN_OVERLAP_DETIK)
                try:
                    hasil = []
                    for i, b in enumerate(bagian):
                        sudah = [(k, p.isi) for h in hasil for k in BAGIAN_BERBUKTI for p in getattr(h, k)]
                        prompt = buat_prompt(b, judul, tanggal, i + 1, len(bagian), sudah)
                        hasil.append(provider.generate_json(SYSTEM_NOTULEN, prompt, NotulenLLM))
                        progres((i + 1) / (len(bagian) + 1))
                    break
                except LLMError as e:
                    # Permintaan terlalu besar / jawaban terpotong: pecah transkrip jadi bagian yang lebih kecil
                    if not e.perlu_dipecah or maks <= MAKS_KARAKTER_MINIMUM:
                        raise
                    maks = max(maks // 2, MAKS_KARAKTER_MINIMUM)
                    log.warning("%s Transkrip dipecah ulang: maksimal %d karakter per bagian.", e, maks)
            jumlah_bagian = len(bagian)
            data = gabungkan(hasil, provider)
        penggunaan = provider.penggunaan.selisih(awal)

    verifikasi_notulen(data, segmen)
    gabung = gabung_poin_ganda(data, embed) if jumlah_bagian > 1 else {"jumlah_digabung": 0}
    for nama in BAGIAN_BERBUKTI:
        data[nama].sort(key=lambda p: p.get("detik", 0))
        for p in data[nama]:
            p.pop("_bagian", None)
            p["id"] = uuid.uuid4().hex[:10]
            p["sumber"] = "sistem"
    data["meta"] = {
        "model": nama_model,
        "jumlah_bagian": jumlah_bagian,
        "maks_karakter_bagian": maks,
        "poin_digabung": gabung,
        # Jumlah permintaan dan token LLM untuk notulen ini (termasuk percobaan ulang)
        "penggunaan_llm": penggunaan,
        "ambang_bukti": config.AMBANG_BUKTI,
        "jendela_bukti_detik": config.JENDELA_BUKTI_DETIK,
        "jumlah_status": ringkasan_status(data),
        "waktu_proses_detik": round(time.perf_counter() - mulai, 2),
        "dibuat_pada": datetime.now(timezone.utc).isoformat(),
    }
    progres(1.0)
    return data
