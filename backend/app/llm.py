"""Lapisan LLM yang bisa diganti lewat .env (LLM_PROVIDER=gemini|groq|ollama).

Semua pemanggil memakai `get_provider()` lalu `generate_json()` / `generate_text()`.
Kesalahan API diubah menjadi `LLMError` berbahasa Indonesia agar bisa ditampilkan di UI.
Setiap provider menghitung jumlah permintaan dan token (`provider.penggunaan`) untuk laporan kuota.
"""
import json
import logging
import os
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Callable, Optional, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from . import config

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Kesalahan LLM dengan pesan yang siap ditampilkan ke pengguna."""

    def __init__(self, pesan: str, bisa_diulang: bool = False, jeda_saran: Optional[float] = None,
                 perlu_dipecah: bool = False, karena_batas: bool = False):
        super().__init__(pesan)
        # 429 batas laju (token/permintaan per menit): jeda sebelum mencoba lagi dicatat terpisah
        # sebagai waktu tunggu batas (RQ2), bukan waktu kerja sistem
        self.karena_batas = karena_batas
        self.bisa_diulang = bisa_diulang
        self.jeda_saran = jeda_saran  # saran jeda (detik) dari server, mis. RetryInfo Gemini / retry-after Groq
        # Permintaan terlalu besar (batas token per menit) atau jawaban terpotong: ulangi dengan
        # transkrip yang dipecah lebih kecil, bukan dengan permintaan yang sama
        self.perlu_dipecah = perlu_dipecah


@dataclass
class Penggunaan:
    """Penghitung pemakaian LLM. `token_keluaran` sudah termasuk token penalaran (thinking/reasoning)."""

    permintaan: int = 0  # semua permintaan yang dikirim, termasuk yang gagal lalu diulang
    gagal: int = 0
    token_masuk: int = 0
    token_keluaran: int = 0
    token_penalaran: int = 0
    # Detik menunggu karena batas laju provider (429 token/permintaan per menit) sebelum mencoba lagi
    tunggu_batas_detik: float = 0.0

    def ke_dict(self) -> dict:
        return {**asdict(self), "token_total": self.token_masuk + self.token_keluaran}

    def selisih(self, awal: dict) -> dict:
        """Pemakaian sejak `awal` (hasil ke_dict() sebelumnya)."""
        return {k: (round(v - awal.get(k, 0), 2) if isinstance(v, float) else v - awal.get(k, 0))
                for k, v in self.ke_dict().items()}


class LLMProvider(ABC):
    nama: str = ""
    # Batas panjang transkrip per permintaan (karakter) bila provider punya batas sendiri
    # (mis. token per menit Groq). None = cukup NOTULEN_MAKS_KARAKTER.
    maks_karakter_transkrip: Optional[int] = None

    @property
    def penggunaan(self) -> Penggunaan:
        if "_penggunaan" not in self.__dict__:
            self._penggunaan = Penggunaan()
        return self._penggunaan

    @abstractmethod
    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        """Minta jawaban terstruktur yang divalidasi dengan model Pydantic `skema`."""

    @abstractmethod
    def generate_text(self, system: str, prompt: str) -> str:
        """Minta jawaban teks biasa."""


def panggil_dengan_retry(fungsi: Callable[[], T], percobaan: int, jeda_awal: float,
                         jeda_maks: float = 60.0,
                         tidur: Optional[Callable[[float], None]] = None,
                         penggunaan: Optional["Penggunaan"] = None) -> T:
    """Ulangi `fungsi` bila melempar LLMError(bisa_diulang=True), dengan jeda eksponensial.
    Jeda karena batas laju (LLMError.karena_batas) ditambahkan ke `penggunaan.tunggu_batas_detik`."""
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
                        ke, percobaan, str(e).rstrip("."), jeda)
            if e.karena_batas and penggunaan is not None:
                penggunaan.tunggu_batas_detik += jeda
            (tidur or time.sleep)(jeda)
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

        self.penggunaan.permintaan += 1
        try:
            resp = self.client.models.generate_content(
                model=self.model, contents=prompt, config=konfigurasi)
        except errors.APIError as e:
            self.penggunaan.gagal += 1
            raise _terjemahkan_error_gemini(e, self.model) from e
        except Exception as e:  # timeout / jaringan
            self.penggunaan.gagal += 1
            nama = type(e).__name__
            if "Timeout" in nama or "Connect" in nama or "Network" in nama or "Read" in nama:
                raise LLMError(f"Koneksi ke Gemini gagal atau terlalu lama ({nama}). "
                               "Periksa internet lalu coba lagi.", bisa_diulang=True) from e
            raise LLMError(f"Kesalahan tak terduga saat memanggil Gemini: {nama}: {str(e)[:200]}") from e
        meta = getattr(resp, "usage_metadata", None)
        if meta is not None:
            penalaran = getattr(meta, "thoughts_token_count", 0) or 0
            self.penggunaan.token_masuk += getattr(meta, "prompt_token_count", 0) or 0
            self.penggunaan.token_keluaran += (getattr(meta, "candidates_token_count", 0) or 0) + penalaran
            self.penggunaan.token_penalaran += penalaran
        teks = resp.text
        if not teks:
            self.penggunaan.gagal += 1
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
                                    self.percobaan, self.jeda_awal, penggunaan=self.penggunaan)

    def generate_text(self, system: str, prompt: str) -> str:
        konfigurasi = self._konfigurasi(system)
        return panggil_dengan_retry(lambda: self._panggil(prompt, konfigurasi),
                                    self.percobaan, self.jeda_awal, penggunaan=self.penggunaan)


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
    if detik < 60:
        return f"{max(int(round(detik)), 1)} detik"
    j, m = int(detik // 3600), int(detik % 3600 // 60)
    return f"{j} jam {m} menit" if j else f"{m} menit"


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
                        f"Detail: {pesan_asli}", bisa_diulang=True, jeda_saran=jeda, karena_batas=True)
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


# ---------- Groq ----------
GROQ_URL = "https://api.groq.com/openai/v1"
# Perkiraan karakter per token untuk transkrip Indonesia/Inggris (sengaja dibulatkan ke bawah, lihat LAPORAN)
KARAKTER_PER_TOKEN_GROQ = 3.0
# Token per permintaan yang dicadangkan untuk prompt sistem + skema JSON + jawaban (termasuk penalaran)
TOKEN_CADANGAN_GROQ = 4000


def perkiraan_karakter_transkrip(tpm: int) -> int:
    """Panjang transkrip per permintaan agar satu permintaan muat dalam batas token per menit (TPM)."""
    return int(max(tpm - TOKEN_CADANGAN_GROQ, 1000) * KARAKTER_PER_TOKEN_GROQ)


def skema_ketat(skema: dict) -> dict:
    """JSON schema Pydantic → bentuk yang diterima mode strict Groq: setiap objek wajib
    `additionalProperties: false` dan semua propertinya `required`. Kata kunci `title` dibuang (hemat token)."""

    def node(n):
        if isinstance(n, list):
            return [node(x) for x in n]
        if not isinstance(n, dict):
            return n
        hasil = {}
        for k, v in n.items():
            if k == "title":
                continue
            if k in ("properties", "$defs", "definitions") and isinstance(v, dict):
                hasil[k] = {nama: node(isi) for nama, isi in v.items()}  # nama properti tidak diubah
            else:
                hasil[k] = node(v)
        if hasil.get("type") == "object" or "properties" in hasil:
            hasil["additionalProperties"] = False
            hasil["required"] = list(hasil.get("properties", {}))
        return hasil

    return node(skema)


def _durasi(teks: str) -> Optional[float]:
    """Durasi gaya Groq ('7.66s', '1m26.4s', '2h3m', '500ms') atau angka detik → detik."""
    teks = (teks or "").strip()
    if not teks:
        return None
    try:
        return float(teks)
    except ValueError:
        pass
    bagian = re.findall(r"([\d.]+)(ms|h|m|s)", teks)
    if not bagian:
        return None
    return sum(float(a) * {"ms": 0.001, "h": 3600, "m": 60, "s": 1}[s] for a, s in bagian)


def _info_batas_groq(pesan: str) -> dict:
    """Dari pesan 429/413 Groq, mis. "... on tokens per day (TPD): Limit 200000, Used 199500,
    Requested 1500. Please try again in 5m12s." → jenis batas, angka, dan saran jeda."""
    info = {}
    cocok = re.search(r"per (?:minute|day) \((RPM|RPD|TPM|TPD)\)", pesan, re.I)
    if cocok:
        info["jenis"] = cocok.group(1).upper()
    for kunci, pola in (("batas", r"Limit:? (\d+)"), ("terpakai", r"Used:? (\d+)"),
                        ("diminta", r"Requested:? (\d+)")):
        cocok = re.search(pola, pesan)
        if cocok:
            info[kunci] = int(cocok.group(1))
    cocok = re.search(r"try again in ([\d.hms]+)", pesan)
    if cocok:
        info["coba_lagi"] = _durasi(cocok.group(1))
    return info


def _ribuan(n) -> str:
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else "?"


def _sensor(teks: str) -> str:
    """ID organisasi Groq tidak perlu tampil di UI/log."""
    return re.sub(r"org_[A-Za-z0-9]+", "org_…", teks)


_SARAN_KUOTA_GROQ = ("Pilihan: tunggu, ganti GROQ_MODEL ke model lain, naikkan tier di "
                     "https://console.groq.com/settings/billing, atau pakai LLM_PROVIDER=gemini/ollama.")


def _terjemahkan_error_groq(kode: int, headers, badan: str, model: str) -> LLMError:
    try:
        err = json.loads(badan).get("error") or {}
    except (ValueError, AttributeError):
        err = {}
    if not isinstance(err, dict):
        err = {"message": str(err)}
    pesan_asli = _sensor(str(err.get("message") or badan or ""))[:400]
    kode_err = str(err.get("code") or "")
    kecil = pesan_asli.lower()

    if kode == 413 or "request too large" in kecil:
        # Satu permintaan saja sudah melebihi batas token per menit: mengulang tidak ada gunanya
        info = _info_batas_groq(pesan_asli)
        return LLMError(
            f"Permintaan terlalu besar untuk batas Groq (diminta {_ribuan(info.get('diminta'))} token, batas "
            f"{_ribuan(info.get('batas'))} token/menit). Transkrip perlu dipecah lebih kecil "
            "(atur GROQ_MAKS_KARAKTER_TRANSKRIP di .env).", perlu_dipecah=True)

    if kode == 429:
        info = _info_batas_groq(pesan_asli)
        jenis = info.get("jenis")
        jeda = info.get("coba_lagi") or _durasi(headers.get("retry-after", ""))
        if jenis is None and headers.get("x-ratelimit-remaining-requests") == "0":
            jenis = "RPD"  # header *-requests selalu tentang permintaan per hari
        sisa = f" Coba lagi dalam ±{_format_jam(jeda)}." if jeda else ""
        if jenis == "RPD":
            return LLMError(
                f"Kuota harian Groq untuk model '{model}' habis ({_ribuan(info.get('batas'))} permintaan/hari)."
                f"{sisa} {_SARAN_KUOTA_GROQ}")
        if jenis == "TPD":
            return LLMError(
                f"Kuota token harian Groq untuk model '{model}' habis (terpakai {_ribuan(info.get('terpakai'))} "
                f"dari {_ribuan(info.get('batas'))} token/hari; permintaan ini butuh ±{_ribuan(info.get('diminta'))} "
                f"token).{sisa} {_SARAN_KUOTA_GROQ}")
        if jenis in ("RPM", "TPM"):
            satuan = "permintaan" if jenis == "RPM" else "token"
            return LLMError(
                f"Batas {satuan} Groq per menit tercapai ({_ribuan(info.get('batas'))} {satuan}/menit). "
                "Sistem menunggu sebentar lalu mencoba lagi otomatis.",
                bisa_diulang=True, jeda_saran=(jeda + 1) if jeda else None, karena_batas=True)
        if jeda and jeda > 120:
            # Jenis batas tidak dikenali, tetapi server meminta menunggu lama: jangan diulang
            return LLMError(f"Batas pemakaian Groq tercapai.{sisa} {_SARAN_KUOTA_GROQ} Detail: {pesan_asli}")
        return LLMError(f"Batas pemakaian Groq tercapai (429). Sistem mencoba lagi otomatis. Detail: {pesan_asli}",
                        bisa_diulang=True, jeda_saran=jeda, karena_batas=True)

    if kode == 401:
        return LLMError(f"GROQ_API_KEY ditolak (401). Periksa API key di .env. Detail: {pesan_asli}")
    if kode == 403:
        return LLMError(f"Akses ke Groq ditolak (403). Detail: {pesan_asli}")
    if kode == 404 or kode_err == "model_not_found":
        return LLMError(f"Model '{model}' tidak ditemukan di Groq ({kode}). Periksa GROQ_MODEL di .env "
                        "(daftar model: https://console.groq.com/docs/models).")
    if kode_err == "model_decommissioned" or "decommissioned" in kecil:
        return LLMError(f"Model '{model}' sudah dihentikan oleh Groq. Ganti GROQ_MODEL di .env "
                        "(daftar model: https://console.groq.com/docs/models).")
    if kode == 400 and (kode_err == "json_validate_failed" or
                        ("json" in kecil and ("schema" in kecil or "generate" in kecil))):
        return LLMError(f"Jawaban Groq tidak sesuai format JSON yang diminta. Detail: {pesan_asli}",
                        bisa_diulang=True)
    if kode == 422:
        return LLMError(f"Groq gagal memproses permintaan (422). Detail: {pesan_asli}", bisa_diulang=True)
    if kode == 498:
        return LLMError("Kapasitas Groq sedang penuh (498). Sistem mencoba lagi otomatis.", bisa_diulang=True)
    if kode >= 500:
        return LLMError(f"Server Groq sedang sibuk/bermasalah ({kode}). Detail: {pesan_asli}", bisa_diulang=True)
    if kode == 400:
        return LLMError(f"Permintaan ditolak Groq (400). Detail: {pesan_asli}")
    return LLMError(f"Kesalahan Groq ({kode}). Detail: {pesan_asli}")


class GroqProvider(LLMProvider):
    """LLM cloud lewat Groq (API kompatibel OpenAI, dipanggil langsung dengan httpx).

    Structured output memakai `response_format` json_schema dengan `strict: true` (constrained decoding),
    jadi jawaban selalu sesuai skema pada model yang mendukung (gpt-oss, qwen3.8)."""

    def __init__(self, api_key: str, model: str, timeout_detik: float, percobaan: int, jeda_awal: float,
                 temperature: Optional[float], reasoning_effort: str = "", strict: bool = True,
                 maks_token_keluaran: int = 8192, tpm: int = 8000,
                 maks_karakter_transkrip: Optional[int] = None, url: str = GROQ_URL, transport=None):
        import httpx

        if not api_key or not model:
            raise LLMError("Groq belum dikonfigurasi: isi GROQ_API_KEY dan GROQ_MODEL di file .env, "
                           "lalu klik 'Proses ulang'.")
        self.model = model
        self.nama = f"groq/{model}"
        self.url = url.rstrip("/")
        self.percobaan = percobaan
        self.jeda_awal = jeda_awal
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort.strip().lower()
        self.strict = strict
        self.maks_token_keluaran = maks_token_keluaran
        self.maks_karakter_transkrip = maks_karakter_transkrip or perkiraan_karakter_transkrip(tpm)
        self.info_batas: dict = {}  # header x-ratelimit-* terakhir (sisa permintaan/hari, sisa token/menit)
        # API key hanya disimpan di header klien, tidak pernah dicetak
        self._http = httpx.Client(transport=transport, timeout=timeout_detik,
                                  headers={"Authorization": f"Bearer {api_key}"})

    def _catat(self, usage: dict, headers) -> None:
        p = self.penggunaan
        p.token_masuk += int(usage.get("prompt_tokens") or 0)
        p.token_keluaran += int(usage.get("completion_tokens") or 0)
        p.token_penalaran += int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        for nama, kunci in (("sisa_permintaan_hari", "x-ratelimit-remaining-requests"),
                            ("batas_permintaan_hari", "x-ratelimit-limit-requests"),
                            ("sisa_token_menit", "x-ratelimit-remaining-tokens"),
                            ("batas_token_menit", "x-ratelimit-limit-tokens")):
            if headers.get(kunci, "").isdigit():
                self.info_batas[nama] = int(headers[kunci])
        # Waktu pulih (mis. "2m59.56s" / "7.66s"), berguna untuk merencanakan uji berikutnya
        for nama, kunci in (("pulih_permintaan_hari", "x-ratelimit-reset-requests"),
                            ("pulih_token_menit", "x-ratelimit-reset-tokens")):
            if headers.get(kunci):
                self.info_batas[nama] = headers[kunci]

    def _panggil(self, system: str, prompt: str, response_format: Optional[dict] = None) -> str:
        import httpx

        badan = {"model": self.model, "max_completion_tokens": self.maks_token_keluaran,
                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if self.temperature is not None:
            badan["temperature"] = self.temperature
        if self.reasoning_effort:
            badan["reasoning_effort"] = self.reasoning_effort
        if response_format:
            badan["response_format"] = response_format
        self.penggunaan.permintaan += 1
        try:
            r = self._http.post(f"{self.url}/chat/completions", json=badan)
        except httpx.TimeoutException as e:
            self.penggunaan.gagal += 1
            raise LLMError(f"Groq tidak menjawab dalam batas waktu ({type(e).__name__}). "
                           "Periksa internet lalu coba lagi.", bisa_diulang=True) from e
        except httpx.HTTPError as e:
            self.penggunaan.gagal += 1
            raise LLMError(f"Koneksi ke Groq gagal ({type(e).__name__}). Periksa internet lalu coba lagi.",
                           bisa_diulang=True) from e
        if r.status_code >= 400:
            self.penggunaan.gagal += 1
            log.warning("Groq menolak permintaan (%d): %s", r.status_code, _sensor(r.text[:400]))
            raise _terjemahkan_error_groq(r.status_code, r.headers, r.text, self.model)
        try:
            data = r.json()
            pilihan = data["choices"][0]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            self.penggunaan.gagal += 1
            raise LLMError(f"Jawaban Groq tidak bisa dibaca: {r.text[:200]}", bisa_diulang=True) from e
        self._catat(data.get("usage") or {}, r.headers)
        teks = (pilihan.get("message") or {}).get("content") or ""
        alasan = pilihan.get("finish_reason")
        if alasan == "length":
            self.penggunaan.gagal += 1
            raise LLMError(
                f"Jawaban Groq terpotong karena mencapai batas {self.maks_token_keluaran} token keluaran "
                "(GROQ_MAX_COMPLETION_TOKENS). Naikkan batas itu, turunkan GROQ_REASONING_EFFORT, "
                "atau pecah transkrip lebih kecil.", perlu_dipecah=True)
        if not teks.strip():
            self.penggunaan.gagal += 1
            raise LLMError(f"Groq mengembalikan jawaban kosong ({alasan or 'tanpa alasan'}).", bisa_diulang=True)
        return teks

    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        fmt = {"type": "json_schema", "json_schema": {
            "name": skema.__name__, "strict": self.strict, "schema": skema_ketat(skema.model_json_schema())}}
        return panggil_dengan_retry(lambda: _validasi(self._panggil(system, prompt, fmt), skema),
                                    self.percobaan, self.jeda_awal, penggunaan=self.penggunaan)

    def generate_text(self, system: str, prompt: str) -> str:
        return panggil_dengan_retry(lambda: self._panggil(system, prompt), self.percobaan, self.jeda_awal,
                                    penggunaan=self.penggunaan)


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
        self.penggunaan.permintaan += 1
        try:
            r = httpx.post(f"{self.url}/api/chat", json=badan, timeout=self.timeout)
        except httpx.HTTPError as e:
            self.penggunaan.gagal += 1
            raise LLMError(f"Tidak bisa terhubung ke Ollama di {self.url} ({type(e).__name__}). "
                           "Pastikan Ollama berjalan.", bisa_diulang=True) from e
        if r.status_code >= 400:
            self.penggunaan.gagal += 1
        if r.status_code == 404:
            raise LLMError(f"Model Ollama '{self.model}' belum diunduh. Jalankan: ollama pull {self.model}")
        if r.status_code >= 400:
            raise LLMError(f"Ollama error {r.status_code}: {r.text[:200]}", bisa_diulang=r.status_code >= 500)
        data = r.json()
        self.penggunaan.token_masuk += int(data.get("prompt_eval_count") or 0)
        self.penggunaan.token_keluaran += int(data.get("eval_count") or 0)
        return data["message"]["content"]

    def generate_json(self, system: str, prompt: str, skema: Type[T]) -> T:
        return panggil_dengan_retry(
            lambda: _validasi(self._chat(system, prompt, skema.model_json_schema()), skema),
            self.percobaan, self.jeda_awal)

    def generate_text(self, system: str, prompt: str) -> str:
        return panggil_dengan_retry(lambda: self._chat(system, prompt), self.percobaan, self.jeda_awal)


def _env(nama: str) -> str:
    return os.getenv(nama, "").strip()


def _env_tujuan(nama: str, tujuan: str) -> str:
    """Untuk chatbot, NAMA_CHAT (mis. GROQ_REASONING_EFFORT_CHAT) didahulukan bila diisi."""
    return (_env(f"{nama}_CHAT") if tujuan == "chat" else "") or _env(nama)


def get_provider(tujuan: str = "notulen") -> LLMProvider:
    """Membaca ulang .env setiap kali, agar perubahan API key/model tidak perlu restart server.
    `tujuan="chat"` memakai pengaturan *_CHAT (tingkat thinking/reasoning khusus chatbot) bila diisi."""
    load_dotenv(config.ROOT_DIR / ".env", override=True)
    nama = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    timeout = float(os.getenv("LLM_TIMEOUT_DETIK", "") or 300)
    percobaan = int(os.getenv("LLM_PERCOBAAN", "") or 5)
    jeda = float(os.getenv("LLM_JEDA_AWAL_DETIK", "") or 5)
    suhu = os.getenv("LLM_TEMPERATURE", "").strip()
    temperature = float(suhu) if suhu else None  # kosong = bawaan model
    if nama == "gemini":
        return GeminiProvider(_env("GEMINI_API_KEY"), _env("GEMINI_MODEL"), timeout, percobaan, jeda, temperature,
                              _env_tujuan("GEMINI_THINKING_LEVEL", tujuan))
    if nama == "groq":
        return GroqProvider(
            _env("GROQ_API_KEY"), _env("GROQ_MODEL"), timeout, percobaan, jeda, temperature,
            # Bawaan "low": hemat kuota token harian (lihat LAPORAN); "medium" = bawaan model gpt-oss
            reasoning_effort=_env_tujuan("GROQ_REASONING_EFFORT", tujuan) or "low",
            strict=_env("GROQ_STRICT").lower() not in ("0", "false", "tidak", "no"),
            maks_token_keluaran=int(_env("GROQ_MAX_COMPLETION_TOKENS") or 8192),
            tpm=int(_env("GROQ_TPM") or 8000),
            maks_karakter_transkrip=int(_env("GROQ_MAKS_KARAKTER_TRANSKRIP") or 0) or None)
    if nama == "ollama":
        return OllamaProvider(_env("OLLAMA_MODEL"), os.getenv("OLLAMA_URL", config.OLLAMA_URL), timeout,
                              percobaan, jeda, temperature)
    raise LLMError(f"LLM_PROVIDER '{nama}' tidak dikenal. Pilih 'gemini', 'groq', atau 'ollama'.")
