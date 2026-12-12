"""Lapisan LLM yang bisa diganti lewat .env (LLM_PROVIDER=gemini|ollama).

Semua pemanggil memakai `get_provider()` lalu `generate_json()` / `generate_text()`.
Kesalahan API diubah menjadi `LLMError` berbahasa Indonesia agar bisa ditampilkan di UI.
"""
import logging
import os
import random
import re
import time
from abc import ABC, abstractmethod
from typing import Callable, Optional, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from . import config

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Kesalahan LLM dengan pesan yang siap ditampilkan ke pengguna."""

    def __init__(self, pesan: str, bisa_diulang: bool = False, jeda_saran: Optional[float] = None):
        super().__init__(pesan)
        self.bisa_diulang = bisa_diulang
        self.jeda_saran = jeda_saran  # saran jeda (detik) dari server, mis. RetryInfo Gemini


class LLMProvider(ABC):
    nama: str = ""

    @abstractmethod
    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        """Minta jawaban terstruktur yang divalidasi dengan model Pydantic `skema`."""

    @abstractmethod
    def generate_text(self, system: str, prompt: str) -> str:
        """Minta jawaban teks biasa."""


def panggil_dengan_retry(fungsi: Callable[[], T], percobaan: int, jeda_awal: float,
                         jeda_maks: float = 60.0,
                         tidur: Callable[[float], None] = time.sleep) -> T:
    """Ulangi `fungsi` bila melempar LLMError(bisa_diulang=True), dengan jeda eksponensial."""
    for ke in range(1, percobaan + 1):
        try:
            return fungsi()
        except LLMError as e:
            if not e.bisa_diulang or ke == percobaan:
                if e.bisa_diulang:
                    raise LLMError(f"{e} (sudah dicoba {percobaan} kali)", bisa_diulang=True) from e
                raise
            jeda = min(jeda_maks, jeda_awal * (2 ** (ke - 1))) * (0.8 + 0.4 * random.random())
            if e.jeda_saran:
                jeda = min(jeda_maks, max(jeda, e.jeda_saran))
            log.warning("LLM gagal (percobaan %d/%d): %s. Mencoba lagi dalam %.0f detik.",
                        ke, percobaan, e, jeda)
            tidur(jeda)
    raise AssertionError("tidak terjangkau")


def _validasi(teks: str, skema: Type[T]) -> T:
    try:
        return skema.model_validate_json(teks)
    except ValidationError as e:
        # Jawaban terpotong/tidak sesuai skema: biasanya berhasil bila diulang
        raise LLMError(f"Jawaban LLM tidak sesuai format JSON yang diminta: {str(e)[:200]}",
                       bisa_diulang=True) from e


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, timeout_detik: float, percobaan: int,
                 jeda_awal: float, temperature: Optional[float], thinking_level: str = ""):
        from google import genai
        from google.genai import types

        if not api_key or not model:
            raise LLMError("Gemini belum dikonfigurasi: isi GEMINI_API_KEY dan GEMINI_MODEL di file .env, "
                           "lalu klik 'Proses ulang'.")
        self._types = types
        # Retry bawaan SDK dimatikan (attempts=1); retry diatur sendiri agar pesannya jelas
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(
            timeout=int(timeout_detik * 1000), retry_options=types.HttpRetryOptions(attempts=1)))
        self.model = model
        self.nama = f"gemini/{model}"
        self.percobaan = percobaan
        self.jeda_awal = jeda_awal
        self.temperature = temperature
        self.thinking_level = thinking_level.upper()

    def _konfigurasi(self, system: str, **lain):
        if self.thinking_level:  # kosong = bawaan model
            lain["thinking_config"] = self._types.ThinkingConfig(thinking_level=self.thinking_level)
        return self._types.GenerateContentConfig(
            system_instruction=system, temperature=self.temperature, **lain)

    def _panggil(self, prompt: str, konfigurasi) -> str:
        from google.genai import errors

        try:
            resp = self.client.models.generate_content(
                model=self.model, contents=prompt, config=konfigurasi)
        except errors.APIError as e:
            raise _terjemahkan_error_gemini(e, self.model) from e
        except Exception as e:  # timeout / jaringan
            nama = type(e).__name__
            if "Timeout" in nama or "Connect" in nama or "Network" in nama or "Read" in nama:
                raise LLMError(f"Koneksi ke Gemini gagal atau terlalu lama ({nama}). "
                               "Periksa internet lalu coba lagi.", bisa_diulang=True) from e
            raise LLMError(f"Kesalahan tak terduga saat memanggil Gemini: {nama}: {str(e)[:200]}") from e
        teks = resp.text
        if not teks:
            alasan = ""
            if resp.candidates:
                alasan = str(resp.candidates[0].finish_reason)
            elif resp.prompt_feedback:
                alasan = str(resp.prompt_feedback.block_reason)
            raise LLMError(f"Gemini mengembalikan jawaban kosong ({alasan or 'tanpa alasan'}).",
                           bisa_diulang=True)
        return teks

    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        konfigurasi = self._konfigurasi(system, response_mime_type="application/json",
                                        response_json_schema=skema.model_json_schema())
        return panggil_dengan_retry(lambda: _validasi(self._panggil(prompt, konfigurasi), skema),
                                    self.percobaan, self.jeda_awal)

    def generate_text(self, system: str, prompt: str) -> str:
        konfigurasi = self._konfigurasi(system)
        return panggil_dengan_retry(lambda: self._panggil(prompt, konfigurasi),
                                    self.percobaan, self.jeda_awal)


def _info_kuota(e) -> tuple[str, str, Optional[float]]:
    """(quotaId, quotaValue, retryDelay detik) dari detail error 429 Gemini, bila ada."""
    kuota_id, nilai, jeda = "", "", None
    detail = getattr(e, "details", None)
    if isinstance(detail, dict):
        for d in detail.get("error", {}).get("details", []) or []:
            jenis = str(d.get("@type", ""))
            if jenis.endswith("QuotaFailure") and d.get("violations"):
                kuota_id = str(d["violations"][0].get("quotaId", ""))
                nilai = str(d["violations"][0].get("quotaValue", ""))
            elif jenis.endswith("RetryInfo"):
                cocok = re.fullmatch(r"([\d.]+)s", str(d.get("retryDelay", "")))
                jeda = float(cocok.group(1)) if cocok else None
    return kuota_id, nilai, jeda


def _format_jam(detik: float) -> str:
    j, m = int(detik // 3600), int(detik % 3600 // 60)
    return f"{j} jam {m} menit" if j else f"{max(m, 1)} menit"


def _terjemahkan_error_gemini(e, model: str) -> LLMError:
    kode = getattr(e, "code", 0) or 0
    pesan_asli = (getattr(e, "message", "") or str(e))[:200]
    if kode == 429:
        kuota_id, nilai, jeda = _info_kuota(e)
        if "PerDay" in kuota_id:
            # Kuota harian: mengulang dalam hitungan detik tidak ada gunanya
            sisa = f" Kuota pulih dalam ±{_format_jam(jeda)}." if jeda else ""
            return LLMError(
                f"Kuota harian Gemini untuk model '{model}' habis ({nilai or '?'} permintaan/hari pada akun ini)."
                f"{sisa} Pilihan: tunggu, ganti GEMINI_MODEL ke model lain, aktifkan billing di Google AI Studio, "
                "atau pakai LLM_PROVIDER=ollama.")
        return LLMError("Batas permintaan Gemini per menit tercapai (429). Sistem mencoba lagi otomatis. "
                        f"Detail: {pesan_asli}", bisa_diulang=True, jeda_saran=jeda)
    if kode in (500, 502, 503, 504):
        return LLMError(f"Server Gemini sedang sibuk/bermasalah ({kode}). Detail: {pesan_asli}",
                        bisa_diulang=True)
    if kode in (401, 403) or (kode == 400 and "api key" in pesan_asli.lower()):
        return LLMError(f"GEMINI_API_KEY ditolak ({kode}). Periksa API key di .env. Detail: {pesan_asli}")
    if kode == 404:
        return LLMError(f"Model '{model}' tidak ditemukan (404). Periksa GEMINI_MODEL di .env.")
    if kode == 400:
        return LLMError(f"Permintaan ditolak Gemini (400). Detail: {pesan_asli}")
    return LLMError(f"Kesalahan Gemini ({kode}). Detail: {pesan_asli}", bisa_diulang=kode >= 500)


class OllamaProvider(LLMProvider):
    """LLM lokal lewat Ollama (http://127.0.0.1:11434)."""

    def __init__(self, model: str, url: str, timeout_detik: float, percobaan: int, jeda_awal: float,
                 temperature: Optional[float]):
        if not model:
            raise LLMError("Ollama belum dikonfigurasi: isi OLLAMA_MODEL di file .env.")
        self.model = model
        self.url = url.rstrip("/")
        self.nama = f"ollama/{model}"
        self.timeout = timeout_detik
        self.percobaan = percobaan
        self.jeda_awal = jeda_awal
        self.temperature = temperature

    def _chat(self, system: str, prompt: str, format_=None) -> str:
        import httpx

        badan = {"model": self.model, "stream": False,
                 "messages": [{"role": "system", "content": system},
                              {"role": "user", "content": prompt}]}
        if format_ is not None:
            badan["format"] = format_
        if self.temperature is not None:
            badan["options"] = {"temperature": self.temperature}
        try:
            r = httpx.post(f"{self.url}/api/chat", json=badan, timeout=self.timeout)
        except httpx.HTTPError as e:
            raise LLMError(f"Tidak bisa terhubung ke Ollama di {self.url} ({type(e).__name__}). "
                           "Pastikan Ollama berjalan.", bisa_diulang=True) from e
        if r.status_code == 404:
            raise LLMError(f"Model Ollama '{self.model}' belum diunduh. Jalankan: ollama pull {self.model}")
        if r.status_code >= 400:
            raise LLMError(f"Ollama error {r.status_code}: {r.text[:200]}", bisa_diulang=r.status_code >= 500)
        return r.json()["message"]["content"]

    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        return panggil_dengan_retry(
            lambda: _validasi(self._chat(system, prompt, skema.model_json_schema()), skema),
            self.percobaan, self.jeda_awal)

    def generate_text(self, system: str, prompt: str) -> str:
        return panggil_dengan_retry(lambda: self._chat(system, prompt), self.percobaan, self.jeda_awal)


def get_provider(thinking_level: Optional[str] = None) -> LLMProvider:
    """Membaca ulang .env setiap kali, agar perubahan API key/model tidak perlu restart server.
    `thinking_level` menimpa GEMINI_THINKING_LEVEL (dipakai chatbot)."""
    load_dotenv(config.ROOT_DIR / ".env", override=True)
    nama = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    timeout = float(os.getenv("LLM_TIMEOUT_DETIK", "") or 300)
    percobaan = int(os.getenv("LLM_PERCOBAAN", "") or 5)
    jeda = float(os.getenv("LLM_JEDA_AWAL_DETIK", "") or 5)
    suhu = os.getenv("LLM_TEMPERATURE", "").strip()
    temperature = float(suhu) if suhu else None  # kosong = bawaan model
    if nama == "gemini":
        return GeminiProvider(os.getenv("GEMINI_API_KEY", "").strip(),
                              os.getenv("GEMINI_MODEL", "").strip(), timeout, percobaan, jeda, temperature,
                              thinking_level or os.getenv("GEMINI_THINKING_LEVEL", "").strip())
    if nama == "ollama":
        return OllamaProvider(os.getenv("OLLAMA_MODEL", "").strip(),
                              os.getenv("OLLAMA_URL", config.OLLAMA_URL), timeout, percobaan, jeda,
                              temperature)
    raise LLMError(f"LLM_PROVIDER '{nama}' tidak dikenal. Pilih 'gemini' atau 'ollama'.")
