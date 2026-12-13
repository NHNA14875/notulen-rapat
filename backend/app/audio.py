"""Konversi audio dengan ffmpeg ke WAV 16 kHz mono."""
import os
import shutil
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

from . import config


class AudioError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def cari_ffmpeg() -> str:
    """Urutan pencarian: FFMPEG_PATH di .env → PATH → folder paket winget."""
    if config.FFMPEG_PATH and Path(config.FFMPEG_PATH).is_file():
        return config.FFMPEG_PATH
    di_path = shutil.which("ffmpeg")
    if di_path:
        return di_path
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet"
    for pola in ("Links/ffmpeg.exe", "Packages/Gyan.FFmpeg*/**/bin/ffmpeg.exe"):
        for kandidat in winget.glob(pola):
            if kandidat.is_file():
                return str(kandidat)
    raise AudioError(
        "ffmpeg tidak ditemukan. Pasang dengan `winget install Gyan.FFmpeg` "
        "atau isi FFMPEG_PATH di .env."
    )


def ke_wav_16k(sumber: Path, tujuan: Path) -> float:
    """Konversi file audio apa pun ke WAV PCM 16 kHz mono. Mengembalikan durasi (detik)."""
    perintah = [
        cari_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(sumber), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(tujuan),
    ]
    hasil = subprocess.run(perintah, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    if hasil.returncode != 0 or not tujuan.exists():
        pesan = (hasil.stderr or "").strip().splitlines()[-3:]
        raise AudioError("Gagal mengonversi audio: " + " | ".join(pesan))
    return durasi_wav(tujuan)


def ke_flac(sumber: Path, tujuan: Path, mulai: float | None = None, durasi: float | None = None) -> None:
    """FLAC 16 kHz mono (lossless, ±setengah ukuran WAV) untuk STT cloud. Bisa memotong [mulai, mulai+durasi]."""
    potong = []
    if mulai is not None:
        potong += ["-ss", f"{mulai:.3f}"]
    if durasi is not None:
        potong += ["-t", f"{durasi:.3f}"]
    perintah = [cari_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *potong, "-i", str(sumber),
                "-vn", "-ac", "1", "-ar", "16000", "-c:a", "flac", str(tujuan)]
    hasil = subprocess.run(perintah, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if hasil.returncode != 0 or not tujuan.exists():
        pesan = (hasil.stderr or "").strip().splitlines()[-3:]
        raise AudioError("Gagal membuat FLAC untuk STT cloud: " + " | ".join(pesan))


def durasi_wav(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())
