"""Unit test Fase 5: pemotongan, pencarian hibrida, chatbot bersumber. Semua data DUMMY,
embedding palsu (conftest) dan LLM palsu."""
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk

from app import chatbot, indeks, stt
from app.audio import cari_ffmpeg
from app.llm import LLMError
from tests.test_bukti import SEGMEN

INFO = {1: {"judul": "Rapat dummy seminar", "tanggal": "2026-02-01"}}


def test_potong_transkrip_60_detik_dengan_tumpang_tindih():
    pot = indeks.potong_transkrip(SEGMEN, durasi=60, overlap=10)
    assert len(pot) >= 3
    for p in pot:
        assert p["selesai_detik"] - p["mulai_detik"] <= 60 or len(p["segmen"]) == 1
    # Semua segmen tercakup dan potongan berurutan
    assert {s["id"] for p in pot for s in p["segmen"]} == {s["id"] for s in SEGMEN}
    assert [p["mulai_detik"] for p in pot] == sorted(p["mulai_detik"] for p in pot)
    assert indeks.potong_transkrip([]) == []


def test_tumpang_tindih_mengulang_segmen_di_batas():
    segmen = [{"id": i, "mulai_detik": i * 10.0, "selesai_detik": i * 10.0 + 9, "teks": f"kalimat {i}"}
              for i in range(20)]  # dummy: 200 detik, segmen 10 detik
    pot = indeks.potong_transkrip(segmen, durasi=60, overlap=10)
    for a, b in zip(pot, pot[1:]):
        assert b["segmen"][0]["id"] <= a["segmen"][-1]["id"]  # ada segmen yang diulang
        assert b["segmen"][0]["id"] > a["segmen"][0]["id"]  # tetap maju


def test_bm25_dan_rrf():
    dok = ["anggaran konsumsi dikurangi", "rapat berikutnya hari senin", "budi memegang publikasi instagram"]
    assert indeks.peringkat_bm25("siapa memegang publikasi", dok)[0] == 2
    assert indeks.peringkat_bm25("xyz", dok) == []
    assert indeks.gabung_rrf([["a", "b", "c"], ["c", "a"]])[0] == "a"


def test_indeks_dan_cari_dengan_filter_rapat():
    indeks.indeks_rapat(101, SEGMEN)
    indeks.indeks_rapat(102, [{"id": 0, "mulai_detik": 0, "selesai_detik": 5, "teks": "rapat lain tentang futsal"}])
    hasil = indeks.cari("berapa anggaran maksimal", rapat_id=101, k=2)
    assert hasil and all(h["rapat_id"] == 101 for h in hasil)
    assert any("anggaran maksimal" in h["teks"] for h in hasil)
    semua = indeks.cari("futsal", k=3)
    assert any(h["rapat_id"] == 102 for h in semua)
    indeks.hapus_indeks(101)
    indeks.hapus_indeks(102)
    assert indeks.cari("anggaran", rapat_id=101) == []


def _segmen(rid):
    return SEGMEN


def test_jawaban_bersumber_terverifikasi(llm_palsu):
    indeks.indeks_rapat(1, SEGMEN)
    llm_palsu.jawaban = [lambda prompt: {
        "ditemukan": True, "jawaban": "Anggaran maksimal Rp6,5 juta.",
        "sumber": [{"potongan": 1, "detik": 70, "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000"},
                   {"potongan": 99, "detik": 0, "kutipan": "nomor potongan tidak ada"}]}]
    h = chatbot.jawab("Berapa anggaran maksimal?", 1, INFO, _segmen)
    assert "[P1] Rapat: \"Rapat dummy seminar\" (2026-02-01)" in llm_palsu.prompt[0]
    assert "PERTANYAAN: Berapa anggaran maksimal?" in llm_palsu.prompt[0]
    assert h["ditemukan"] and not h["tanpa_sumber"]
    assert len(h["sumber"]) == 1  # potongan 99 diabaikan
    s = h["sumber"][0]
    assert s["status"] == "terbukti" and s["detik"] == 76.6 and s["judul"] == "Rapat dummy seminar"
    assert h["jawaban_dengan_sumber"] == "Anggaran maksimal Rp6,5 juta. (Sumber: Rapat dummy seminar, menit 1:16)"
    indeks.hapus_indeks(1)


def test_jawaban_dengan_kutipan_karangan_diberi_peringatan(llm_palsu):
    indeks.indeks_rapat(1, SEGMEN)
    llm_palsu.jawaban = [{"ditemukan": True, "jawaban": "Anggaran sepuluh juta.",
                          "sumber": [{"potongan": 1, "detik": 70, "kutipan": "anggaran disetujui sepuluh juta rupiah"}]}]
    h = chatbot.jawab("Berapa anggaran?", 1, INFO, _segmen)
    assert h["tanpa_sumber"] is True
    assert h["sumber"][0]["status"] == "perlu_diperiksa"
    indeks.hapus_indeks(1)


def test_tidak_ditemukan(llm_palsu):
    indeks.indeks_rapat(1, SEGMEN)
    llm_palsu.jawaban = [{"ditemukan": False, "jawaban": "apa pun", "sumber": []}]
    h = chatbot.jawab("Siapa juara liga?", 1, INFO, _segmen)
    assert h["jawaban"] == chatbot.TIDAK_DITEMUKAN and h["sumber"] == [] and not h["tanpa_sumber"]
    indeks.hapus_indeks(1)


def test_indeks_kosong_tidak_memanggil_llm(llm_palsu):
    h = chatbot.jawab("Apa saja?", 555, {555: {"judul": "x", "tanggal": "y"}}, _segmen)
    assert h["jawaban"] == chatbot.TIDAK_DITEMUKAN and llm_palsu.prompt == []


# ---------- API ----------
@pytest.fixture
def dua_rapat(tmp_path, monkeypatch):
    from app.main import app

    mp3 = tmp_path / "dummy.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=2", str(mp3)], check=True)
    teks = iter([SEGMEN, [{"id": 0, "mulai_detik": 1.0, "selesai_detik": 6.0,
                           "teks": "Kita sepakati lapangan futsal dipesan untuk hari Kamis malam"}]])
    monkeypatch.setattr(stt, "transkripsi", lambda path_wav, progres=lambda p: None: stt.HasilTranskripsi(
        segmen=[dict(s) for s in next(teks)], bahasa="id", durasi_detik=2.0, model="palsu", device="cpu"))
    with TestClient(app) as client:
        masuk(client)
        ids = []
        for judul in ("Rapat seminar dummy", "Rapat futsal dummy"):
            with open(mp3, "rb") as f:
                ids.append(client.post("/api/rapat", files={"file": ("d.mp3", f)},
                                       data={"judul": judul, "jenis": "organisasi"}).json()["id"])
            mulai = time.time()
            while client.get(f"/api/rapat/{ids[-1]}").json()["status"] not in ("selesai", "gagal"):
                assert time.time() - mulai < 20
                time.sleep(0.1)
        yield client, ids


def test_api_chat_satu_dan_semua_rapat(dua_rapat, llm_palsu):
    client, (r1, r2) = dua_rapat
    assert client.get(f"/api/rapat/{r1}").json()["diindeks"] is True

    llm_palsu.jawaban = [{"ditemukan": True, "jawaban": "Rp6,5 juta.",
                          "sumber": [{"potongan": 1, "detik": 76, "kutipan": "anggaran maksimal Rp6.500.000"}]}]
    res = client.post("/api/chat", json={"pertanyaan": "Berapa anggaran maksimal?", "rapat_id": r1}).json()
    assert res["id"] and res["sumber"][0]["rapat_id"] == r1 and res["sumber"][0]["status"] == "terbukti"
    assert "Rapat futsal dummy" not in llm_palsu.prompt[-1]  # hanya rapat yang dipilih

    assert client.post(f"/api/chat/{res['id']}/waktu", json={"detik": 3.21}).json()["waktu_tampil_detik"] == 3.21
    riwayat = client.get(f"/api/chat?rapat_id={r1}").json()
    assert riwayat[-1]["pertanyaan"] == "Berapa anggaran maksimal?" and riwayat[-1]["waktu_tampil_detik"] == 3.21

    # Mode semua rapat: sumber bisa dari rapat lain
    def jawab_futsal(prompt):
        assert "Rapat futsal dummy" in prompt
        nomor = next(i for i, bagian in enumerate(prompt.split("[P")[1:], 1) if "futsal" in bagian)
        return {"ditemukan": True, "jawaban": "Kamis malam.",
                "sumber": [{"potongan": nomor, "detik": 1, "kutipan": "lapangan futsal dipesan untuk hari Kamis malam"}]}

    llm_palsu.jawaban = [jawab_futsal]
    res = client.post("/api/chat", json={"pertanyaan": "Kapan futsal?"}).json()
    assert res["rapat_id"] is None and res["sumber"][0]["rapat_id"] == r2
    assert "Rapat futsal dummy, menit 0:01" in res["jawaban_dengan_sumber"]
    assert client.get("/api/chat").json()[-1]["pertanyaan"] == "Kapan futsal?"

    # Error LLM → 502 dengan pesan jelas, aplikasi tidak crash
    llm_palsu.error = LLMError("Kuota Gemini habis (429).", bisa_diulang=True)
    res = client.post("/api/chat", json={"pertanyaan": "Apa saja?", "rapat_id": r1})
    assert res.status_code == 502 and "Kuota" in res.json()["detail"]
    llm_palsu.error = None

    assert client.post("/api/chat", json={"pertanyaan": "  ", "rapat_id": r1}).status_code == 400
    assert client.post("/api/chat", json={"pertanyaan": "x", "rapat_id": 9999}).status_code == 404

    # Hapus rapat → indeksnya ikut terhapus
    client.delete(f"/api/rapat/{r2}")
    assert indeks.cari("futsal", rapat_id=r2) == []
    client.delete(f"/api/rapat/{r1}")
