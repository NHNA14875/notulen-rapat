"""Membuat rekaman rapat DUMMY (sintetis, TTS) untuk uji teknis.

BUKAN data uji penelitian. Naskah di bawah ini karangan, hanya untuk mengecek
bahwa pipeline (STT → notulen → chatbot) berjalan. Hasilnya disimpan di
data/dummy/dummy_rapat_pendek.mp3 beserta naskahnya (dummy_rapat_pendek.naskah.json).

Pemakaian (dari folder backend):
    .venv\\Scripts\\python.exe -m tests.buat_audio_dummy

Butuh internet (edge-tts). Bila gagal, dipakai suara SAPI lokal Windows (hanya bahasa Inggris).
"""
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.audio import cari_ffmpeg  # noqa: E402
from app.config import DATA_DIR  # noqa: E402

SUARA = {
    "Gadis": "id-ID-GadisNeural",
    "Ardi": "id-ID-ArdiNeural",
    "Jenny": "en-US-JennyNeural",
}

# (pembicara, teks) — label: dummy
NASKAH = [
    ("Gadis", "Selamat pagi semuanya. Kita mulai rapat persiapan seminar nasional himpunan mahasiswa. "
              "Agenda hari ini ada tiga: tanggal acara, pembicara, dan anggaran."),
    ("Ardi", "Terima kasih. Untuk tanggal, saya usulkan seminar diadakan hari Sabtu, dua puluh tujuh Februari, "
             "di aula utama kampus."),
    ("Gadis", "Ada yang keberatan? Kalau tidak ada, kita putuskan seminar dilaksanakan hari Sabtu, "
              "dua puluh tujuh Februari, di aula utama."),
    ("Ardi", "Setuju. Berikutnya soal pembicara. Kita sudah menghubungi dua dosen, tetapi satu orang "
             "belum memberi konfirmasi."),
    ("Jenny", "I can follow up with the second speaker by email. I will send the invitation letter before Friday."),
    ("Gadis", "Oke, terima kasih Jenny. Jadi Jenny bertanggung jawab mengirim surat undangan ke pembicara kedua "
              "paling lambat hari Jumat."),
    ("Ardi", "Untuk anggaran, total kebutuhan sekitar delapan juta rupiah. Sebagian besar untuk konsumsi "
             "dan sertifikat."),
    ("Gadis", "Delapan juta terlalu besar. Kita sepakati anggaran maksimal enam juta lima ratus ribu rupiah, "
              "dan biaya konsumsi dikurangi."),
    ("Ardi", "Baik. Saya akan merevisi rincian anggaran dan mengirimkannya ke grup paling lambat hari Rabu depan."),
    ("Gadis", "Satu lagi, publikasi di Instagram harus mulai minggu depan supaya pendaftar cukup banyak. "
              "Budi yang memegang publikasi, tetapi dia tidak hadir hari ini, nanti saya sampaikan."),
    ("Jenny", "Also, we should prepare a registration form. I think Google Form is enough for this event."),
    ("Gadis", "Setuju, kita pakai Google Form saja. Rapat berikutnya hari Senin jam tiga sore. "
              "Terima kasih semuanya, rapat saya tutup."),
]

JEDA_DETIK = 0.7


async def _edge_tts(teks: str, suara: str, tujuan: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(teks, suara).save(str(tujuan))


def _sapi(teks: str, tujuan: Path) -> None:
    skrip = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{tujuan}');$s.Speak($env:TEKS_TTS);$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", skrip], check=True,
                   env={**__import__("os").environ, "TEKS_TTS": teks})


def _durasi(ffmpeg: str, path: Path) -> float:
    out = subprocess.run([ffmpeg, "-i", str(path), "-f", "null", "-"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace").stderr
    # baris terakhir "time=00:00:05.23"
    waktu = [b for b in out.split() if b.startswith("time=")][-1][5:]
    j, m, d = waktu.split(":")
    return int(j) * 3600 + int(m) * 60 + float(d)


def main() -> None:
    ffmpeg = cari_ffmpeg()
    keluar = DATA_DIR / "dummy"
    keluar.mkdir(parents=True, exist_ok=True)
    tujuan = keluar / "dummy_rapat_pendek.mp3"
    metode = "edge-tts"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bagian = []
        for i, (pembicara, teks) in enumerate(NASKAH):
            p = tmp / f"{i:02d}.wav"
            try:
                mp3 = tmp / f"{i:02d}.mp3"
                asyncio.run(_edge_tts(teks, SUARA[pembicara], mp3))
                subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3),
                                "-ar", "24000", "-ac", "1", str(p)], check=True)
            except Exception as e:
                print(f"edge-tts gagal ({e}); memakai SAPI lokal")
                metode = "sapi"
                raw = tmp / f"{i:02d}_raw.wav"
                _sapi(teks, raw)
                subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(raw),
                                "-ar", "24000", "-ac", "1", str(p)], check=True)
            bagian.append(p)
        hening = tmp / "hening.wav"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "anullsrc=r=24000:cl=mono", "-t", str(JEDA_DETIK), str(hening)], check=True)
        daftar = tmp / "daftar.txt"
        naskah, t = [], 0.0
        baris = []
        for (pembicara, teks), p in zip(NASKAH, bagian):
            d = _durasi(ffmpeg, p)
            naskah.append({"pembicara": pembicara, "mulai_detik": round(t, 2),
                           "selesai_detik": round(t + d, 2), "teks": teks})
            t += d + JEDA_DETIK
            baris += [f"file '{p.as_posix()}'", f"file '{hening.as_posix()}'"]
        daftar.write_text("\n".join(baris), encoding="utf-8")
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(daftar), "-c:a", "libmp3lame", "-q:a", "4", str(tujuan)], check=True)
    (keluar / "dummy_rapat_pendek.naskah.json").write_text(json.dumps(
        {"label": "dummy", "metode_tts": metode, "naskah": naskah}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"Selesai: {tujuan} ({t:.1f} detik, {metode})")


if __name__ == "__main__":
    main()
