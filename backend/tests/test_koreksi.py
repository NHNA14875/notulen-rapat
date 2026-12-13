"""Unit test Fase 4: koreksi notulis, persetujuan, pencatatan waktu, ekspor. Semua data DUMMY."""
import copy
import io
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk

from app import stt
from app.audio import cari_ffmpeg
from app.routes_notulen import NotulenEdit, statistik_koreksi, terapkan_edit
from tests.test_bukti import SEGMEN
from tests.test_notulen import JAWABAN_DUMMY

NOTULEN_DUMMY = {
    "ringkasan": "Ringkasan dummy.",
    "keputusan": [
        {"id": "k1", "sumber": "sistem", "isi": "Anggaran maksimal Rp6,5 juta",
         "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000", "detik": 76.6, "detik_llm": 70,
         "status": "terbukti", "skor": 100.0},
        {"id": "k2", "sumber": "sistem", "isi": "Keputusan karangan", "kutipan": "kalimat yang tidak pernah diucapkan",
         "detik": 20, "detik_llm": 20, "status": "perlu_diperiksa", "skor": 40.0},
    ],
    "tugas": [{"id": "t1", "sumber": "sistem", "isi": "Revisi anggaran", "penanggung_jawab": "tidak disebut",
               "tenggat": "Rabu depan", "kutipan": "saya akan merevisi rincian anggaran", "detik": 84.3,
               "detik_llm": 84.3, "status": "terbukti", "skor": 100.0}],
    "poin_penting": [],
    "meta": {"model": "palsu/dummy"},
}


def _edit(n: dict, **ubah) -> NotulenEdit:
    data = {"ringkasan": n["ringkasan"]}
    for b in ("keputusan", "tugas", "poin_penting"):
        data[b] = [{k: p.get(k, "") for k in ("id", "isi", "kutipan", "detik", "penanggung_jawab", "tenggat")}
                   for p in n[b]]
    data.update(ubah)
    return NotulenEdit.model_validate(data)


def test_tanpa_perubahan_status_dan_detik_tetap():
    hasil = terapkan_edit(copy.deepcopy(NOTULEN_DUMMY), _edit(NOTULEN_DUMMY), SEGMEN)
    k1 = hasil["keputusan"][0]
    assert k1["status"] == "terbukti" and k1["detik"] == 76.6 and k1["detik_llm"] == 70
    assert not k1.get("diedit")
    assert hasil["meta"]["model"] == "palsu/dummy"
    assert statistik_koreksi(NOTULEN_DUMMY, hasil)["dipertahankan_tanpa_ubah"] == 3


def test_notulis_membetulkan_kutipan_lalu_diverifikasi_ulang():
    e = _edit(NOTULEN_DUMMY)
    e.keputusan[1].isi = "Seminar diadakan Sabtu 27 Februari"
    e.keputusan[1].kutipan = "kita putuskan seminar di lasanakan hari Sabtu, 27 Februari"
    e.keputusan[1].detik = 28
    hasil = terapkan_edit(copy.deepcopy(NOTULEN_DUMMY), e, SEGMEN)
    k2 = next(p for p in hasil["keputusan"] if p["id"] == "k2")
    assert k2["status"] == "terbukti"
    assert k2["detik"] == 27.4 and k2["detik_llm"] == 28  # anchor baru dari notulis
    assert k2["diedit"] is True and k2["sumber"] == "sistem"


def test_hapus_tambah_pindah_kategori():
    e = _edit(NOTULEN_DUMMY)
    # hapus k2, pindahkan t1 ke poin penting, tambah poin baru tanpa kutipan
    k1 = e.keputusan[0]
    t1 = e.tugas[0]
    e = NotulenEdit(ringkasan="Ringkasan baru", keputusan=[k1], tugas=[],
                    poin_penting=[t1, {"isi": "Poin tambahan notulis", "kutipan": "", "detik": 0},
                                  {"isi": "   ", "kutipan": "", "detik": 0}])
    hasil = terapkan_edit(copy.deepcopy(NOTULEN_DUMMY), e, SEGMEN)
    assert [p["id"] for p in hasil["keputusan"]] == ["k1"]
    assert hasil["tugas"] == []
    pindah, baru = hasil["poin_penting"]
    assert pindah["id"] == "t1" and pindah["diedit"] is True and "penanggung_jawab" not in pindah
    assert baru["sumber"] == "notulis" and baru["status"] == "perlu_diperiksa" and baru["id"]
    s = statistik_koreksi(NOTULEN_DUMMY, hasil)
    assert s == {"poin_sistem": 3, "dipertahankan_tanpa_ubah": 1, "diedit": 1, "dihapus": 1,
                 "ditambah_notulis": 1, "ringkasan_diedit": True}


def test_edit_kolom_tugas():
    e = _edit(NOTULEN_DUMMY)
    e.tugas[0].penanggung_jawab = "Ardi"
    hasil = terapkan_edit(copy.deepcopy(NOTULEN_DUMMY), e, SEGMEN)
    t1 = hasil["tugas"][0]
    assert t1["penanggung_jawab"] == "Ardi" and t1["diedit"] is True
    assert t1["status"] == "terbukti" and t1["detik_llm"] == 84.3  # bukti tidak diubah


# ---------- Alur API lengkap ----------
@pytest.fixture
def klien_dengan_notulen(tmp_path, monkeypatch, llm_palsu):
    from app.main import app

    mp3 = tmp_path / "dummy.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=2", str(mp3)], check=True)
    monkeypatch.setattr(stt, "transkripsi", lambda path_wav, progres=lambda p: None: stt.HasilTranskripsi(
        segmen=[dict(s) for s in SEGMEN], bahasa="id", durasi_detik=2.0, model="palsu", device="cpu"))
    llm_palsu.jawaban = [JAWABAN_DUMMY]
    with TestClient(app) as client:
        masuk(client)
        with open(mp3, "rb") as f:
            rid = client.post("/api/rapat", files={"file": ("dummy.mp3", f)},
                              data={"judul": "Rapat dummy “uji” ekspor", "tanggal": "2026-02-27",
                                    "jenis": "kampus"}).json()["id"]
        mulai = time.time()
        while client.get(f"/api/rapat/{rid}").json()["status"] != "selesai":
            assert time.time() - mulai < 20
            time.sleep(0.1)
        yield client, rid


def test_alur_koreksi_setujui_ekspor(klien_dengan_notulen):
    client, rid = klien_dengan_notulen
    url = f"/api/rapat/{rid}/notulen"
    assert client.get(f"/api/rapat/{rid}").json()["selesai_pada"]

    n = client.get(url).json()
    assert n["status"] == "draf" and n["dibuka_pertama_pada"] is None

    pertama = client.post(f"{url}/buka").json()["dibuka_pertama_pada"]
    assert pertama and client.post(f"{url}/buka").json()["dibuka_pertama_pada"] == pertama  # idempoten

    assert client.post(f"{url}/waktu", json={"detik": 15}).json()["durasi_aktif_detik"] == 15
    assert client.post(f"{url}/waktu", json={"detik": 9999}).json()["durasi_aktif_detik"] == 135  # dibatasi 120
    assert client.post(f"{url}/waktu", json={"detik": -50}).json()["durasi_aktif_detik"] == 135

    # Belum disetujui → tidak bisa diekspor
    assert client.get(f"{url}/ekspor?format=docx").status_code == 409

    isi = n["isi"]
    isi["keputusan"] = [p for p in isi["keputusan"] if p["status"] == "terbukti"]  # hapus yang karangan
    isi["poin_penting"].append({"isi": "Poin tambahan dari notulis", "kutipan": "", "detik": 0})
    n = client.put(url, json=isi).json()
    assert n["statistik_koreksi"]["dihapus"] == 1 and n["statistik_koreksi"]["ditambah_notulis"] == 1

    n = client.post(f"{url}/setujui", json={"detik": 5}).json()
    assert n["status"] == "disetujui" and n["durasi_aktif_detik"] == 140
    assert n["durasi_total_detik"] >= 0 and n["disetujui_pada"]

    # Sudah disetujui → tidak bisa diedit, waktu tidak bertambah
    assert client.put(url, json=isi).status_code == 409
    assert client.post(f"{url}/waktu", json={"detik": 10}).json()["durasi_aktif_detik"] == 140

    docx = client.get(f"{url}/ekspor?format=docx")
    assert docx.status_code == 200 and "Notulen" in docx.headers["content-disposition"]
    from docx import Document

    teks = "\n".join(p.text for p in Document(io.BytesIO(docx.content)).paragraphs)
    teks += "\n".join(c.text for t in Document(io.BytesIO(docx.content)).tables
                      for r in t.rows for c in r.cells)
    assert "Rapat dummy “uji” ekspor" in teks and "27 Februari 2026" in teks
    assert "Kita sepakati anggaran maksimal Rp6.500.000" in teks and "1:16" in teks
    assert "Poin tambahan dari notulis" in teks and "[ditambahkan notulis]" in teks
    assert "Seminar diadakan di gedung rektorat" not in teks  # poin yang dihapus tidak ikut

    pdf = client.get(f"{url}/ekspor?format=pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    from pypdf import PdfReader

    teks_pdf = " ".join(h.extract_text() for h in PdfReader(io.BytesIO(pdf.content)).pages)
    teks_pdf = " ".join(teks_pdf.split())
    assert "NOTULEN RAPAT" in teks_pdf and "Rapat dummy “uji” ekspor" in teks_pdf
    assert "Merevisi rincian anggaran" in teks_pdf and "Poin tambahan dari notulis" in teks_pdf

    # Jam persetujuan di berkas ekspor selalu WIB, tidak mengikuti zona waktu server
    from datetime import datetime

    from app.ekspor import format_waktu

    disetujui = format_waktu(datetime.fromisoformat(n["disetujui_pada"].replace("Z", "+00:00")))
    assert disetujui.endswith(" WIB") and disetujui in teks and disetujui in teks_pdf

    # Edit lagi → draf, waktu aktif berlanjut, disetujui ulang
    assert client.post(f"{url}/buka-kembali").json()["status"] == "draf"
    assert client.post(f"{url}/waktu", json={"detik": 10}).json()["durasi_aktif_detik"] == 150
    n = client.post(f"{url}/setujui").json()
    assert n["status"] == "disetujui" and n["durasi_aktif_detik"] == 150
    assert client.post(f"{url}/buat-ulang").status_code == 409  # sudah disetujui
