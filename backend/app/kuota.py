"""Catatan pemakaian token LLM per hari dan batas harian opsional untuk aplikasi ini.

Setiap penyusunan notulen dan setiap pertanyaan chatbot dicatat satu baris di
DATA_DIR/penggunaan_llm.jsonl (tanggal menurut Asia/Jakarta, tujuan, model, jumlah permintaan dan token),
termasuk yang gagal di tengah jalan. Tidak ada isi rapat yang ditulis ke file ini.

LLM_BATAS_TOKEN_HARIAN (kosong/0 = tanpa batas) menghentikan permintaan LLM BARU bila pemakaian
hari ini sudah mencapai batas, agar kuota gratis tidak habis di tengah uji. Batas ini lunak:
permintaan yang sudah berjalan tetap diselesaikan, jadi totalnya bisa sedikit melewati batas.
"""
import json
import logging
import os
import threading
from contextlib import contextmanager
from typing import Optional

from . import config, waktu
from .llm import LLMError, LLMProvider

log = logging.getLogger(__name__)
_kunci = threading.Lock()
_KOLOM = ("permintaan", "gagal", "token_masuk", "token_keluaran", "token_penalaran", "token_total")


def _path():
    return config.DATA_DIR / "penggunaan_llm.jsonl"


def batas_harian() -> int:
    try:
        return int(float(os.getenv("LLM_BATAS_TOKEN_HARIAN", "") or 0))
    except ValueError:
        return 0


# Batas token per hari akun Groq (TPD). Groq tidak mengirimkannya lewat header, jadi dibaca dari GROQ_TPD.
# Nilai bawaan dari dokumentasi Groq (console.groq.com/docs/rate-limits, dibaca 14 Desember 2026), belum
# diverifikasi untuk akun gratis ini; atur GROQ_TPD bila angka di console.groq.com/settings/limits berbeda.
_TPD_BAWAAN_GROQ = {"openai/gpt-oss-120b": 200_000}


def batas_penyedia() -> Optional[dict]:
    """Batas harian penyedia LLM (hanya keterangan; yang menghentikan permintaan adalah LLM_BATAS_TOKEN_HARIAN)."""
    if config.LLM_PROVIDER != "groq":
        return None
    teks = os.getenv("GROQ_TPD", "").strip()
    try:
        tpd = int(float(teks)) if teks else _TPD_BAWAAN_GROQ.get(config.GROQ_MODEL)
    except ValueError:
        tpd = None
    if not tpd:
        return None
    return {"nama": "Groq", "model": config.GROQ_MODEL, "token_harian": tpd, "dari_env": bool(teks)}


def _hari_ini() -> str:
    return waktu.hari_ini()  # hari berganti pukul 00.00 WIB, di server mana pun


def catat(tujuan: str, model: str, penggunaan: dict, rapat_id: Optional[int] = None) -> None:
    if not penggunaan or not penggunaan.get("permintaan"):
        return
    baris = {"waktu": waktu.sekarang().isoformat(timespec="seconds"), "tanggal": _hari_ini(),
             "tujuan": tujuan, "rapat_id": rapat_id, "model": model,
             **{k: int(penggunaan.get(k, 0)) for k in _KOLOM}}
    try:
        with _kunci, open(_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(baris, ensure_ascii=False) + "\n")
    except OSError as e:  # pencatatan tidak boleh menggagalkan notulen/chat
        log.warning("Gagal mencatat pemakaian LLM: %s", e)


def ringkasan(tanggal: Optional[str] = None) -> dict:
    """Total pemakaian pada satu tanggal (bawaan: hari ini), juga per tujuan dan per model."""
    tanggal = tanggal or _hari_ini()
    total = dict.fromkeys(_KOLOM, 0)
    per_tujuan: dict = {}
    per_model: dict = {}
    if _path().exists():
        with _kunci, open(_path(), encoding="utf-8") as f:
            for teks in f:
                try:
                    b = json.loads(teks)
                except json.JSONDecodeError:
                    continue
                if b.get("tanggal") != tanggal:
                    continue
                for wadah in (total, per_tujuan.setdefault(b["tujuan"], dict.fromkeys(_KOLOM, 0)),
                              per_model.setdefault(b["model"], dict.fromkeys(_KOLOM, 0))):
                    for k in _KOLOM:
                        wadah[k] += b.get(k, 0)
    batas = batas_harian()
    return {"tanggal": tanggal, "total": total, "per_tujuan": per_tujuan, "per_model": per_model,
            "batas_token_harian": batas or None,
            "sisa_token": max(0, batas - total["token_total"]) if batas else None}


def cek_batas() -> None:
    batas = batas_harian()
    if not batas:
        return
    dipakai = ringkasan()["total"]["token_total"]
    if dipakai >= batas:
        raise LLMError(
            f"Batas pemakaian harian aplikasi tercapai: {dipakai:,} dari {batas:,} token hari ini "
            "(LLM_BATAS_TOKEN_HARIAN di .env). Lanjutkan besok, atau naikkan batasnya bila kuota "
            "penyedia LLM masih cukup.".replace(",", "."))


@contextmanager
def dicatat(provider: LLMProvider, tujuan: str, rapat_id: Optional[int] = None):
    """Cek batas harian, lalu catat pemakaian blok ini, termasuk bila blok gagal di tengah jalan."""
    cek_batas()
    awal = provider.penggunaan.ke_dict()
    try:
        yield
    finally:
        catat(tujuan, provider.nama, provider.penggunaan.selisih(awal), rapat_id)
