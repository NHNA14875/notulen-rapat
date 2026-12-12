"""Speech-to-text dengan Whisper lokal.

Urutan percobaan (sesuai rencana di CLAUDE.md):
1. faster-whisper di GPU (WHISPER_MODEL, float16)
2. openai-whisper di PyTorch cu128 (bila paketnya terpasang)
3. faster-whisper di CPU dengan model lebih kecil (WHISPER_CPU_MODEL, int8)
"""
import logging
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from . import config

log = logging.getLogger(__name__)
SAMPLE_RATE = 16000


@dataclass
class HasilTranskripsi:
    segmen: list  # [{id, mulai_detik, selesai_detik, teks, bahasa}]
    bahasa: str
    durasi_detik: float
    model: str
    device: str
    catatan: list = field(default_factory=list)


def _siapkan_dll_cuda() -> None:
    """Di Windows, pakai DLL cuBLAS/cuDNN bawaan PyTorch bila CTranslate2 membutuhkannya."""
    if os.name != "nt":
        return
    try:
        import torch  # noqa: F401

        lib = Path(torch.__file__).parent / "lib"
        if lib.is_dir():
            os.add_dll_directory(str(lib))
    except Exception:  # torch tidak wajib untuk jalur CPU
        pass


class _MesinFasterWhisper:
    def __init__(self, nama_model: str, device: str, compute_type: str):
        from faster_whisper import WhisperModel

        self.model = WhisperModel(nama_model, device=device, compute_type=compute_type)
        self.nama = f"faster-whisper/{nama_model}"
        self.device = f"{device}/{compute_type}"
        # Uji pemanasan: memastikan kernel GPU benar-benar bisa jalan
        segs, _ = self.model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="id")
        list(segs)

    def transkripsi(self, audio: np.ndarray, progres: Callable[[float], None]):
        multibahasa = config.WHISPER_LANGUAGE is None
        segs, info = self.model.transcribe(
            audio,
            language=config.WHISPER_LANGUAGE,
            multilingual=multibahasa,
            vad_filter=True,
            beam_size=5,
            condition_on_previous_text=False,  # mengurangi pengulangan/halusinasi
        )
        hasil = []
        for s in segs:
            teks = s.text.strip()
            if teks:
                hasil.append({"mulai_detik": round(s.start, 2),
                              "selesai_detik": round(s.end, 2), "teks": teks})
            if info.duration:
                progres(min(s.end / info.duration, 1.0))
        return hasil, info.language

    def deteksi_bahasa(self, potongan: np.ndarray) -> Optional[str]:
        bahasa, _prob, _semua = self.model.detect_language(audio=potongan)
        return bahasa


class _MesinOpenAIWhisper:
    def __init__(self, nama_model: str):
        import torch
        import whisper  # paket openai-whisper

        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch tidak melihat GPU")
        nama = "turbo" if nama_model == "large-v3-turbo" else nama_model
        self.model = whisper.load_model(nama, device="cuda")
        self.nama = f"openai-whisper/{nama}"
        self.device = "cuda/torch"

    def transkripsi(self, audio: np.ndarray, progres: Callable[[float], None]):
        hasil = self.model.transcribe(audio, language=config.WHISPER_LANGUAGE,
                                      condition_on_previous_text=False, fp16=True)
        progres(1.0)
        segmen = [{"mulai_detik": round(s["start"], 2), "selesai_detik": round(s["end"], 2),
                   "teks": s["text"].strip()} for s in hasil["segments"] if s["text"].strip()]
        return segmen, hasil.get("language", "")

    def deteksi_bahasa(self, potongan: np.ndarray) -> Optional[str]:
        import whisper

        mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(potongan),
                                          n_mels=self.model.dims.n_mels).to(self.model.device)
        _, probs = self.model.detect_language(mel)
        return max(probs, key=probs.get)


_mesin = None
_kunci_muat = threading.Lock()
_catatan_muat: list = []


def muat_mesin():
    """Memuat model sekali saja, dengan urutan cadangan. Catatan kegagalan disimpan untuk laporan."""
    global _mesin
    with _kunci_muat:
        if _mesin is not None:
            return _mesin
        percobaan = []
        if config.WHISPER_DEVICE.startswith("cuda"):
            _siapkan_dll_cuda()
            percobaan.append(("faster-whisper GPU",
                              lambda: _MesinFasterWhisper(config.WHISPER_MODEL, "cuda", "float16")))
            percobaan.append(("openai-whisper GPU",
                              lambda: _MesinOpenAIWhisper(config.WHISPER_MODEL)))
            percobaan.append(("faster-whisper CPU",
                              lambda: _MesinFasterWhisper(config.WHISPER_CPU_MODEL, "cpu", "int8")))
        else:
            percobaan.append(("faster-whisper CPU",
                              lambda: _MesinFasterWhisper(config.WHISPER_MODEL, "cpu", "int8")))
        for nama, buat in percobaan:
            try:
                _mesin = buat()
                log.info("Mesin STT dipakai: %s (%s)", _mesin.nama, _mesin.device)
                return _mesin
            except Exception as e:  # catat lalu coba cadangan berikutnya
                pesan = f"{nama} gagal: {type(e).__name__}: {str(e)[:300]}"
                log.warning(pesan)
                _catatan_muat.append(pesan)
        raise RuntimeError("Semua mesin Whisper gagal dimuat: " + " || ".join(_catatan_muat))


def _bahasa_per_segmen(mesin, audio: np.ndarray, segmen: list, bahasa_utama: str) -> None:
    for s in segmen:
        a = int(s["mulai_detik"] * SAMPLE_RATE)
        b = int(s["selesai_detik"] * SAMPLE_RATE)
        potongan = audio[a:b]
        if len(potongan) < SAMPLE_RATE:  # < 1 detik terlalu pendek untuk dideteksi
            s["bahasa"] = bahasa_utama
            continue
        try:
            s["bahasa"] = mesin.deteksi_bahasa(potongan) or bahasa_utama
        except Exception:
            s["bahasa"] = bahasa_utama


def bahasa_dominan(segmen: list) -> str:
    """Bahasa dengan total durasi bicara terbesar."""
    total: dict = {}
    for s in segmen:
        if s.get("bahasa"):
            total[s["bahasa"]] = total.get(s["bahasa"], 0.0) + s["selesai_detik"] - s["mulai_detik"]
    return max(total, key=total.get) if total else ""


def transkripsi(path_wav: Path, progres: Callable[[float], None] = lambda p: None) -> HasilTranskripsi:
    from faster_whisper import decode_audio

    mesin = muat_mesin()
    audio = decode_audio(str(path_wav), sampling_rate=SAMPLE_RATE)
    durasi = len(audio) / SAMPLE_RATE
    # 90% progres untuk transkripsi, 10% untuk deteksi bahasa per segmen
    segmen, bahasa = mesin.transkripsi(audio, lambda p: progres(p * 0.9))
    if config.WHISPER_LANG_PER_SEGMENT:
        _bahasa_per_segmen(mesin, audio, segmen, bahasa)
        bahasa = bahasa_dominan(segmen) or bahasa
    else:
        for s in segmen:
            s["bahasa"] = bahasa
    for i, s in enumerate(segmen):
        s["id"] = i
    progres(1.0)
    return HasilTranskripsi(segmen=segmen, bahasa=bahasa, durasi_detik=durasi,
                            model=mesin.nama, device=mesin.device, catatan=list(_catatan_muat))
