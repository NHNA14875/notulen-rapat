"""Unit test Fase 2. Semua data di sini dummy (nada sinus + transkrip palsu)."""
import json
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk

from app import config, stt
from app.audio import cari_ffmpeg, durasi_wav, ke_wav_16k
from app.main import app


@pytest.fixture
def mp3_dummy(tmp_path):
    """Nada sinus 3 detik stereo 44,1 kHz sebagai mp3 (dummy)."""
    path = tmp_path / "dummy_nada.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=3:sample_rate=44100", "-ac", "2",
                    str(path)], check=True)
    return path


def test_konversi_ke_wav_16k_mono(mp3_dummy, tmp_path):
    import wave

    tujuan = tmp_path / "keluar.wav"
    durasi = ke_wav_16k(mp3_dummy, tujuan)
    assert 2.9 < durasi < 3.2
    with wave.open(str(tujuan)) as w:
        assert w.getframerate() == 16000
        assert w.getnchannels() == 1
    assert durasi == durasi_wav(tujuan)


def test_bahasa_dominan_berdasarkan_durasi():
    segmen = [  # dummy
        {"mulai_detik": 0, "selesai_detik": 10, "bahasa": "id"},
        {"mulai_detik": 10, "selesai_detik": 14, "bahasa": "en"},
        {"mulai_detik": 14, "selesai_detik": 21, "bahasa": "en"},
        {"mulai_detik": 21, "selesai_detik": 23, "bahasa": "jw"},
    ]
    assert stt.bahasa_dominan(segmen) == "en"  # en 11 detik > id 10 detik
    segmen[0]["selesai_detik"] = 12
    assert stt.bahasa_dominan(segmen) == "id"  # id 12 detik > en 11 detik
    assert stt.bahasa_dominan([]) == ""


def _tunggu(client, rapat_id, batas=20):
    mulai = time.time()
    while time.time() - mulai < batas:
        r = client.get(f"/api/rapat/{rapat_id}").json()
        if r["status"] in ("selesai", "gagal"):
            return r
        time.sleep(0.1)
    raise AssertionError("Pekerjaan tidak selesai")


def test_unggah_dan_transkripsi_dengan_stt_palsu(mp3_dummy, monkeypatch):
    segmen_palsu = [  # dummy
        {"id": 0, "mulai_detik": 0.0, "selesai_detik": 1.5, "teks": "Halo semua.", "bahasa": "id"},
        {"id": 1, "mulai_detik": 1.5, "selesai_detik": 3.0, "teks": "Let's start.", "bahasa": "en"},
    ]

    def stt_palsu(path_wav, progres=lambda p: None):
        progres(0.5)
        progres(1.0)
        return stt.HasilTranskripsi(segmen=segmen_palsu, bahasa="id", durasi_detik=3.0,
                                    model="palsu", device="cpu")

    monkeypatch.setattr(stt, "transkripsi", stt_palsu)
    with TestClient(app) as client:
        masuk(client)
        with open(mp3_dummy, "rb") as f:
            res = client.post("/api/rapat", files={"file": ("dummy_nada.mp3", f)},
                              data={"judul": "dummy rapat", "tanggal": "2026-01-01",
                                    "jenis": "kampus"})
        assert res.status_code == 200, res.text
        rapat_id = res.json()["id"]
        r = _tunggu(client, rapat_id)
        assert r["status"] == "selesai", r["pesan"]
        assert r["bahasa"] == "id"
        assert 2.9 < r["durasi_detik"] < 3.2
        segmen = client.get(f"/api/rapat/{rapat_id}/transkrip").json()
        assert [s["teks"] for s in segmen] == ["Halo semua.", "Let's start."]
        assert segmen[1]["bahasa"] == "en"
        disimpan = json.loads((config.TRANSKRIP_DIR / f"{rapat_id}.json").read_text("utf-8"))
        assert disimpan[0]["mulai_detik"] == 0.0
        assert client.get(f"/api/rapat/{rapat_id}/audio").status_code == 200
        assert client.delete(f"/api/rapat/{rapat_id}").json() == {"ok": True}
        assert client.get(f"/api/rapat/{rapat_id}").status_code == 404


def test_tolak_format_tidak_didukung():
    with TestClient(app) as client:
        masuk(client)
        res = client.post("/api/rapat", files={"file": ("catatan.txt", b"bukan audio")},
                          data={"judul": "dummy", "jenis": "kampus"})
        assert res.status_code == 400


def test_status_gagal_bila_audio_rusak():
    with TestClient(app) as client:
        masuk(client)
        res = client.post("/api/rapat", files={"file": ("rusak.mp3", b"bukan audio sungguhan")},
                          data={"judul": "dummy rusak", "jenis": "lainnya"})
        r = _tunggu(client, res.json()["id"])
        assert r["status"] == "gagal"
        assert "gagal mengonversi audio" in r["pesan"].lower()
