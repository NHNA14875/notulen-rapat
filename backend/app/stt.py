"""Lapisan speech-to-text yang bisa diganti lewat .env (STT_PROVIDER=local|gemini|groq).

Semua provider WAJIB mengembalikan segmen dengan format yang sama:
    {id, mulai_detik, selesai_detik, teks, bahasa}
`rapikan_segmen()` menegakkan format itu, jadi setiap provider memanggilnya sebelum mengembalikan hasil.
"""
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from . import config

SAMPLE_RATE = 16000


@dataclass
class HasilTranskripsi:
    segmen: list  # [{id, mulai_detik, selesai_detik, teks, bahasa}]
    bahasa: str  # bahasa dominan (kode ISO 639-1, mis. "id", "en")
    durasi_detik: float
    model: str
    device: str
    catatan: list = field(default_factory=list)
    tunggu_batas_detik: float = 0.0  # jeda karena batas laju provider cloud (429), dicatat terpisah (RQ2)


class STTProvider(ABC):
    nama: str = ""

    @abstractmethod
    def transkripsi(self, path_wav: Path,
                    progres: Callable[[float], None] = lambda p: None) -> HasilTranskripsi:
        """Transkripsi WAV 16 kHz mono. `progres` dipanggil dengan nilai 0..1."""


def rapikan_segmen(segmen: list, bahasa_bawaan: str = "") -> list:
    """Format segmen seragam untuk semua provider: urut waktu, teks tidak kosong,
    detik float ≥ 0 (2 desimal), selesai ≥ mulai, bahasa huruf kecil, id berurutan dari 0."""
    hasil = []
    for s in sorted(segmen, key=lambda x: float(x["mulai_detik"])):
        teks = str(s.get("teks", "")).strip()
        if not teks:
            continue
        mulai = max(0.0, round(float(s["mulai_detik"]), 2))
        selesai = max(mulai, round(float(s["selesai_detik"]), 2))
        bahasa = str(s.get("bahasa") or bahasa_bawaan or "").strip().lower()
        hasil.append({"mulai_detik": mulai, "selesai_detik": selesai, "teks": teks, "bahasa": bahasa})
    for i, s in enumerate(hasil):
        s["id"] = i
    return hasil


def bahasa_dominan(segmen: list) -> str:
    """Bahasa dengan total durasi bicara terbesar."""
    total: dict = {}
    for s in segmen:
        if s.get("bahasa"):
            total[s["bahasa"]] = total.get(s["bahasa"], 0.0) + s["selesai_detik"] - s["mulai_detik"]
    return max(total, key=total.get) if total else ""


_provider_lokal = None


def nama_provider() -> str:
    load_dotenv(config.ROOT_DIR / ".env", override=True)
    return os.getenv("STT_PROVIDER", "local").strip().lower() or "local"


def get_stt_provider() -> STTProvider:
    """Membaca ulang .env setiap kali. Provider lokal disimpan agar model Whisper hanya dimuat sekali."""
    global _provider_lokal
    nama = nama_provider()
    if nama == "local":
        if _provider_lokal is None:
            from .stt_local import LocalWhisperProvider

            _provider_lokal = LocalWhisperProvider()
        return _provider_lokal
    if nama == "groq":
        from .stt_groq import GroqSTTProvider

        return GroqSTTProvider.dari_env()
    if nama == "gemini":
        # Keputusan Fase 6b: Gemini tidak dipakai lagi (gratis hanya 20 permintaan/hari, data free tier
        # dipakai Google). Interface tetap terbuka bila nanti dibutuhkan.
        raise RuntimeError("STT_PROVIDER=gemini tidak diimplementasikan (lihat LAPORAN Fase 6b). "
                           "Pakai STT_PROVIDER=local atau groq.")
    raise RuntimeError(f"STT_PROVIDER '{nama}' tidak dikenal. Pilih local atau groq.")


def transkripsi(path_wav: Path, progres: Callable[[float], None] = lambda p: None) -> HasilTranskripsi:
    return get_stt_provider().transkripsi(path_wav, progres)
