"""Unit test zona waktu (waktu.py). Tanggal "hari ini" dan jam yang ditampilkan selalu WIB (Asia/Jakarta),
tidak mengikuti jam server. Semua waktu dan data di sini DUMMY, dan jam dibekukan."""
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk
from tests.test_stt_pipeline import _tunggu

from app import ekspor, kuota, stt, waktu
from app.audio import cari_ffmpeg
from app.main import app

UTC = timezone.utc
SUBUH = datetime(2030, 2, 28, 22, 30, tzinfo=UTC)  # 1 Maret 2030 pukul 05.30 WIB (jauh dari hari ini)


def bekukan(monkeypatch, pada: datetime) -> None:
    monkeypatch.setattr(waktu, "_sekarang_utc", lambda: pada)


def test_subuh_wib_sudah_tanggal_baru(monkeypatch):
    bekukan(monkeypatch, SUBUH)
    assert SUBUH.date().isoformat() == "2030-02-28"  # tanggal UTC (cara lama, salah)
    assert waktu.hari_ini() == "2030-03-01"
    assert waktu.sekarang().strftime("%H:%M") == "05:30"
    assert waktu.sekarang().utcoffset() == timedelta(hours=7)


@pytest.mark.parametrize("utc, harap", [
    (datetime(2026, 12, 14, 16, 59, 59, tzinfo=UTC), "2026-12-14"),  # 23.59.59 WIB
    (datetime(2026, 12, 14, 17, 0, 0, tzinfo=UTC), "2026-12-15"),    # 00.00 WIB
    (datetime(2026, 12, 31, 17, 0, 0, tzinfo=UTC), "2027-01-01"),    # tahun baru WIB
])
def test_tanggal_berganti_pukul_nol_wib(monkeypatch, utc, harap):
    bekukan(monkeypatch, utc)
    assert waktu.hari_ini() == harap


def test_waktu_tanpa_zona_dianggap_utc():
    lokal = waktu.ke_lokal(datetime(2030, 2, 28, 22, 30))  # seperti dibaca dari SQLite
    assert lokal == SUBUH and (lokal.month, lokal.day, lokal.hour) == (3, 1, 5)


def test_data_zona_asia_jakarta_terpasang():
    # tzdata ada di requirements.txt; tanpa itu dipakai cadangan UTC+7 (test berikut)
    assert getattr(waktu.ZONA, "key", None) == "Asia/Jakarta"


def test_cadangan_utc_plus_7_bila_data_zona_tidak_ada(monkeypatch):
    def tidak_ada(nama):
        raise ZoneInfoNotFoundError(nama)

    monkeypatch.setattr(waktu, "ZoneInfo", tidak_ada)
    z = waktu._muat_zona()
    assert z.utcoffset(None) == timedelta(hours=7) and z.tzname(None) == "WIB"


@pytest.mark.parametrize("teks, sah", [
    ("2026-12-14", True), ("2028-02-29", True),
    ("2026-02-30", False), ("2027-02-29", False), ("14/12/2026", False), ("20261214", False),
    ("2026-12-14T00:00", False), (" 2026-12-14", False), ("", False), (None, False),
])
def test_tanggal_valid(teks, sah):
    assert waktu.tanggal_valid(teks) is sah


def test_jam_di_ekspor_notulen_selalu_wib():
    assert ekspor.format_waktu(SUBUH) == "1 Maret 2030 05:30 WIB"
    assert ekspor.format_waktu(datetime(2030, 2, 28, 22, 30)) == "1 Maret 2030 05:30 WIB"
    assert ekspor.format_waktu(None) == "-"


def test_pemakaian_llm_dicatat_pada_tanggal_wib(tmp_path, monkeypatch):
    monkeypatch.setattr(kuota, "_path", lambda: tmp_path / "penggunaan_llm.jsonl")
    bekukan(monkeypatch, SUBUH)
    kuota.catat("chat", "palsu/dummy", {"permintaan": 1, "token_total": 700})
    baris = json.loads((tmp_path / "penggunaan_llm.jsonl").read_text("utf-8"))
    assert baris["tanggal"] == "2030-03-01" and baris["waktu"] == "2030-03-01T05:30:00+07:00"
    r = kuota.ringkasan()
    assert r["tanggal"] == "2030-03-01" and r["total"]["token_total"] == 700


@pytest.fixture
def mp3_pendek(tmp_path):
    """Nada 1 detik sebagai mp3 (dummy)."""
    path = tmp_path / "dummy_nada.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=1", str(path)], check=True)
    return path


def _stt_palsu(monkeypatch):
    monkeypatch.setattr(stt, "transkripsi", lambda path_wav, progres=lambda p: None: stt.HasilTranskripsi(
        segmen=[{"id": 0, "mulai_detik": 0.0, "selesai_detik": 1.0, "teks": "Halo semua (dummy).", "bahasa": "id"}],
        bahasa="id", durasi_detik=1.0, model="palsu", device="cpu"))


@pytest.mark.parametrize("data", [{}, {"tanggal": ""}, {"tanggal": "   "}])
def test_unggah_tanpa_tanggal_memakai_tanggal_wib(mp3_pendek, monkeypatch, data):
    bekukan(monkeypatch, SUBUH)
    _stt_palsu(monkeypatch)
    with TestClient(app) as client:
        masuk(client)
        with open(mp3_pendek, "rb") as f:
            res = client.post("/api/rapat", files={"file": ("dummy.mp3", f)},
                              data={"judul": "dummy tanpa tanggal", "jenis": "kampus", **data})
        assert res.status_code == 200, res.text
        assert res.json()["tanggal"] == "2030-03-01"
        rid = res.json()["id"]
        assert _tunggu(client, rid)["status"] == "selesai"
        assert client.delete(f"/api/rapat/{rid}").json() == {"ok": True}


@pytest.mark.parametrize("tanggal", ["14/12/2026", "2026-02-30", "besok"])
def test_unggah_menolak_tanggal_tidak_valid(tanggal):
    with TestClient(app) as client:
        masuk(client)
        jumlah = len(client.get("/api/rapat").json())
        res = client.post("/api/rapat", files={"file": ("dummy.mp3", b"bukan audio (dummy)")},
                          data={"judul": "dummy", "tanggal": tanggal, "jenis": "kampus"})
        assert res.status_code == 400 and "YYYY-MM-DD" in res.json()["detail"]
        assert len(client.get("/api/rapat").json()) == jumlah  # tidak ada rapat yang tersimpan


def test_endpoint_memakai_zona_yang_sama():
    with TestClient(app) as client:
        masuk(client)
        assert client.get("/api/health").json()["zona_waktu"] == "Asia/Jakarta"
        assert client.get("/api/penggunaan-llm?tanggal=14-12-2026").status_code == 400
        assert client.get("/api/penggunaan-llm?tanggal=2026-12-14").json()["tanggal"] == "2026-12-14"


def test_zona_frontend_sama_dengan_backend():
    js = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "waktu.js").read_text("utf-8")
    m = re.search(r"export const ZONA_WAKTU = '([^']+)'", js)
    assert m and m.group(1) == waktu.NAMA_ZONA
