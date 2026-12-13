r"""Uji STT cloud Groq (whisper-large-v3-turbo) dengan API sungguhan. TIDAK memakai token LLM,
tetapi memakai kuota detik audio Groq (ASH/ASD) sebesar ±durasi audio (+ bagian celah yang dikirim ulang).

Bawaan: audio dummy data/dummy/dummy_rapat_pendek.mp3. Bila ada <nama>.naskah.json di sebelahnya (naskah TTS,
label dummy), teks hasil dibandingkan dengan naskah itu. --lokal ikut menjalankan Whisper lokal sebagai pembanding.
Rekaman di data/uji/ ditolak: rekaman itu khusus untuk uji akhir.

    cd backend
    .\.venv\Scripts\python.exe -m tests.manual.uji_stt_groq [audio] [--lokal] [--bahasa id]
"""
import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from rapidfuzz import fuzz

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
load_dotenv(ROOT / ".env", override=True)

from app.audio import ke_wav_16k  # noqa: E402
from app.stt_groq import GroqSTTProvider  # noqa: E402


class TransportCatat(httpx.HTTPTransport):
    """Menyimpan status dan header batas dari setiap respons (tanpa isi permintaan/kunci)."""

    def __init__(self):
        super().__init__()
        self.log = []

    def handle_request(self, request):
        r = super().handle_request(request)
        batas = {k: v for k, v in r.headers.items() if k.startswith("x-ratelimit")}
        self.log.append({"status": r.status_code, **batas})
        return r


def normal(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower())).strip()


def ringkas(nama, hasil, detik, acuan):
    teks = " ".join(s["teks"] for s in hasil.segmen)
    baris = f"{nama:6} {len(hasil.segmen):3} segmen, {detik:6.1f} s ({hasil.durasi_detik / detik:5.0f}x), " \
            f"akhir segmen terakhir {hasil.segmen[-1]['selesai_detik']:.1f} s"
    if acuan:
        baris += f", kemiripan dengan naskah {fuzz.ratio(normal(teks), normal(acuan)):.1f}"
    print(baris)
    return teks


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", nargs="?", default=str(ROOT / "data" / "dummy" / "dummy_rapat_pendek.mp3"))
    ap.add_argument("--lokal", action="store_true", help="bandingkan dengan Whisper lokal")
    ap.add_argument("--bahasa", default=None, help="paksa bahasa (mis. id); bawaan deteksi otomatis")
    a = ap.parse_args()

    audio = Path(a.audio).resolve()
    if (ROOT / "data" / "uji").resolve() in audio.parents:
        sys.exit("Rekaman data/uji/ khusus untuk uji akhir. Pakai rekaman dummy atau latihan.")
    naskah_path = audio.with_name(audio.stem + ".naskah.json")
    acuan = None
    if naskah_path.exists():
        acuan = " ".join(b["teks"] for b in json.loads(naskah_path.read_text(encoding="utf-8"))["naskah"])

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        durasi = ke_wav_16k(audio, wav)
        print(f"Audio: {audio.name}, {durasi:.1f} s")

        transport = TransportCatat()
        groq = GroqSTTProvider.dari_env()
        groq._transport = transport
        if a.bahasa:
            groq.bahasa = a.bahasa
        t0 = time.perf_counter()
        hasil = groq.transkripsi(wav)
        teks_groq = ringkas("groq", hasil, time.perf_counter() - t0, acuan)
        for c in hasil.catatan:
            print("   catatan:", c)
        for i, log in enumerate(transport.log, 1):
            print(f"   permintaan {i}: status {log.pop('status')}, " + ", ".join(f"{k[12:]}={v}" for k, v in log.items()))
        print("   bahasa:", hasil.bahasa, "| per segmen:", sorted({s["bahasa"] for s in hasil.segmen}))
        print("   3 segmen terakhir:")
        for s in hasil.segmen[-3:]:
            print(f"     [{s['mulai_detik']:6.1f}–{s['selesai_detik']:6.1f}] {s['teks']}")

        if a.lokal:
            from app.stt_local import LocalWhisperProvider
            lokal = LocalWhisperProvider()
            t0 = time.perf_counter()
            hl = lokal.transkripsi(wav)
            teks_lokal = ringkas("lokal", hl, time.perf_counter() - t0, acuan)
            print(f"Kemiripan teks groq vs lokal: {fuzz.ratio(normal(teks_groq), normal(teks_lokal)):.1f}")


if __name__ == "__main__":
    main()
