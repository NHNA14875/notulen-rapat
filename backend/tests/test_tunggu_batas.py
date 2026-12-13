"""Waktu tunggu batas laju provider (429 per menit) dicatat TERPISAH dari waktu kerja sistem (RQ2, Fase 7).
Semua respons tiruan (dummy); tidak ada panggilan API sungguhan."""
import subprocess
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import stt
from app.audio import cari_ffmpeg
from app.llm import LLMError, Penggunaan, panggil_dengan_retry
from app.notulen import NotulenLLM
from tests.bantuan import masuk
from tests.test_llm_groq import RPM, TPM, Server, _galat, _ok
from tests.test_llm_groq import _provider as groq_llm
from tests.test_stt_groq import Server as ServerSTT
from tests.test_stt_groq import _provider as groq_stt
from tests.test_stt_groq import _verbose, _wav


def test_retry_hanya_menghitung_jeda_karena_batas():
    p, tidur = Penggunaan(), []
    galat = iter([LLMError("TPM", bisa_diulang=True, jeda_saran=7.5, karena_batas=True),
                  LLMError("server sibuk 503", bisa_diulang=True)])

    def fungsi():
        e = next(galat, None)
        if e:
            raise e
        return "ok"

    assert panggil_dengan_retry(fungsi, 5, 1.0, tidur=tidur.append, penggunaan=p) == "ok"
    assert len(tidur) == 2 and tidur[0] >= 7.5
    assert p.tunggu_batas_detik == tidur[0]  # jeda 503 tidak dihitung sebagai tunggu batas
    assert p.selisih(Penggunaan().ke_dict())["tunggu_batas_detik"] == round(tidur[0], 2)


def test_groq_llm_menunggu_tpm_dan_rpm_tercatat(jeda):  # noqa: F811
    server = Server(_galat(429, TPM), _galat(429, RPM), _ok({"ringkasan": "dummy", "keputusan": [], "tugas": [],
                                                              "poin_penting": []}))
    prov = groq_llm(server)
    prov.generate_json("sys", "prompt dummy", NotulenLLM)
    assert len(jeda) == 2 and jeda[0] >= 8.5 and jeda[1] >= 3  # saran server + 1 detik
    assert prov.penggunaan.tunggu_batas_detik == pytest.approx(sum(jeda))


def test_groq_llm_error_server_bukan_tunggu_batas(jeda):  # noqa: F811
    server = Server(_galat(503, "server dummy sibuk", code="service_unavailable"),
                    _ok({"ringkasan": "d", "keputusan": [], "tugas": [], "poin_penting": []}))
    prov = groq_llm(server)
    prov.generate_json("sys", "prompt", NotulenLLM)
    assert len(jeda) == 1 and prov.penggunaan.tunggu_batas_detik == 0


def test_stt_groq_mencatat_tunggu_batas(tmp_path):
    jeda = []
    server = ServerSTT(
        httpx.Response(429, json={"error": {"message": "Rate limit reached for model `whisper-large-v3-turbo` "
                                            "on requests per minute (RPM): Limit 20, Used 20, Requested 1. "
                                            "Please try again in 2.5s."}}),
        httpx.Response(200, json=_verbose([(0, 1, "halo", -0.1, 0)])))
    h = groq_stt(server, tidur=jeda.append).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert h.tunggu_batas_detik == 3.5 and any("Menunggu batas" in c for c in h.catatan)


@pytest.fixture
def mp3(tmp_path):
    f = tmp_path / "dummy.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=2", str(f)], check=True)
    return f


def test_rapat_dan_chat_menyimpan_tunggu_batas_terpisah(mp3, monkeypatch, llm_palsu):
    from app.main import app

    segmen = [{"id": 0, "mulai_detik": 0.0, "selesai_detik": 6.0, "teks": "Kita sepakati rapat berikutnya hari Senin."}]
    monkeypatch.setattr(stt, "transkripsi", lambda path_wav, progres=lambda p: None: stt.HasilTranskripsi(
        segmen=[dict(s) for s in segmen], bahasa="id", durasi_detik=2.0, model="palsu", device="cloud",
        tunggu_batas_detik=7.0))

    def notulen_dengan_tunggu(prompt):
        llm_palsu.penggunaan.tunggu_batas_detik += 12.0  # seolah menunggu batas token per menit
        return {"ringkasan": "dummy", "keputusan": [{"isi": "Rapat berikutnya Senin.", "kutipan":
                "rapat berikutnya hari Senin", "detik": 1}], "tugas": [], "poin_penting": []}

    llm_palsu.jawaban = [notulen_dengan_tunggu]
    with TestClient(app) as c:
        masuk(c)
        with open(mp3, "rb") as f:
            rid = c.post("/api/rapat", files={"file": ("d.mp3", f)}, data={"judul": "dummy tunggu",
                                                                           "jenis": "kampus"}).json()["id"]
        mulai = time.time()
        while (r := c.get(f"/api/rapat/{rid}").json())["status"] not in ("selesai", "gagal"):
            assert time.time() - mulai < 20
            time.sleep(0.1)
        assert r["status"] == "selesai", r["pesan"]
        assert r["tunggu_batas_stt_detik"] == 7.0 and r["tunggu_batas_notulen_detik"] == 12.0
        assert r["waktu_indeks_detik"] >= 0 and r["waktu_notulen_detik"] > 0

        n = c.get(f"/api/rapat/{rid}/notulen", params={"draf": "true"}).json()
        assert n["draf"]["keputusan"][0]["isi"] == "Rapat berikutnya Senin."
        assert n["isi"]["meta"]["penggunaan_llm"]["tunggu_batas_detik"] == 12.0
        assert "draf" not in c.get(f"/api/rapat/{rid}/notulen").json()

        def chat_dengan_tunggu(prompt):
            llm_palsu.penggunaan.tunggu_batas_detik += 5.0
            return {"ditemukan": True, "jawaban": "Senin.", "sumber": [{"potongan": 1, "detik": 1,
                                                                        "kutipan": "rapat berikutnya hari Senin"}]}

        llm_palsu.jawaban = [chat_dengan_tunggu]
        res = c.post("/api/chat", json={"pertanyaan": "Kapan rapat berikutnya?", "rapat_id": rid}).json()
        assert res["tunggu_batas_detik"] == 5.0
        assert c.get(f"/api/chat?rapat_id={rid}").json()[-1]["tunggu_batas_detik"] == 5.0
