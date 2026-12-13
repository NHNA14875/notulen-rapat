"""Unit test penyusunan notulen, retry LLM, dan penanganan error. Semua data DUMMY."""
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk

from app import stt
from app.audio import cari_ffmpeg
from app.llm import GeminiProvider, LLMError, _terjemahkan_error_gemini, panggil_dengan_retry
from app.notulen import buat_prompt, pecah_transkrip, susun_notulen
from tests.test_bukti import SEGMEN

JAWABAN_DUMMY = {
    "ringkasan": "Rapat dummy membahas seminar.",
    "keputusan": [
        {"isi": "Anggaran maksimal Rp6,5 juta", "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000",
         "detik": 76.6},
        {"isi": "Seminar diadakan di gedung rektorat", "kutipan": "seminar diadakan di gedung rektorat lantai lima",
         "detik": 20},
    ],
    "tugas": [{"penanggung_jawab": "Ardi", "isi": "Merevisi rincian anggaran", "tenggat": "Rabu depan",
               "kutipan": "saya akan merevisi rincian anggaran dan mengirimkannya ke grup", "detik": 84.3}],
    "poin_penting": [],
}


def test_prompt_berisi_detik_dan_judul():
    p = buat_prompt(SEGMEN[:3], judul="dummy rapat", tanggal="2026-01-01")
    assert "Judul rapat: dummy rapat" in p
    assert "[3.1] Kita mulai rapat persiapan Seminar Nasional Himpunan Mahasiswa." in p
    assert "bagian" not in p.lower()


def test_susun_notulen_memverifikasi_setiap_poin(llm_palsu):
    llm_palsu.jawaban = [JAWABAN_DUMMY]
    n = susun_notulen(SEGMEN, judul="dummy")
    assert n["ringkasan"] == "Rapat dummy membahas seminar."
    status = {p["isi"]: p["status"] for p in n["keputusan"]}
    assert status == {"Anggaran maksimal Rp6,5 juta": "terbukti",
                      "Seminar diadakan di gedung rektorat": "perlu_diperiksa"}
    assert [p["detik"] for p in n["keputusan"]] == sorted(p["detik"] for p in n["keputusan"])
    assert n["tugas"][0]["status"] == "terbukti"
    assert all(p["id"] and p["sumber"] == "sistem" for p in n["keputusan"] + n["tugas"])
    assert n["meta"]["jumlah_status"] == {"terbukti": 2, "perlu_diperiksa": 1}
    assert n["meta"]["model"] == "palsu/dummy"
    assert n["meta"]["jumlah_bagian"] == 1


def test_transkrip_kosong_tidak_memanggil_llm(llm_palsu):
    n = susun_notulen([])
    assert llm_palsu.prompt == []
    assert n["keputusan"] == [] and "kosong" in n["ringkasan"].lower()


def test_pecah_transkrip_panjang_dengan_tumpang_tindih():
    bagian = pecah_transkrip(SEGMEN, maks_karakter=250, overlap_detik=5)
    assert len(bagian) > 1
    assert all(sum(len(f"[{s['mulai_detik']:.1f}] {s['teks']}") + 1 for s in b) <= 250 for b in bagian)
    # Semua segmen tetap tercakup, berurutan
    ids = sorted({s["id"] for b in bagian for s in b})
    assert ids == [s["id"] for s in SEGMEN]


def test_transkrip_panjang_dipecah_lalu_digabung_tanpa_duplikat(llm_palsu):
    poin_sama = {"isi": "Anggaran maksimal Rp6,5 juta", "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000",
                 "detik": 76.6}
    jawaban_bagian = lambda prompt: {  # noqa: E731
        "ringkasan": "ringkasan bagian", "keputusan": [poin_sama], "tugas": [], "poin_penting": []}
    # Jawaban terakhir untuk ringkasan gabungan
    n_bagian = len(pecah_transkrip(SEGMEN, 250, 30))
    llm_palsu.jawaban = [jawaban_bagian] * n_bagian + [{"ringkasan": "Ringkasan gabungan dummy."}]
    n = susun_notulen(SEGMEN, maks_karakter=250)
    assert n["meta"]["jumlah_bagian"] == n_bagian > 1
    assert len(n["keputusan"]) == 1  # duplikat antarbagian dibuang
    assert n["ringkasan"] == "Ringkasan gabungan dummy."
    assert "Ini bagian 1 dari" in llm_palsu.prompt[0]
    # Bagian berikutnya diberi daftar poin yang sudah dicatat agar tidak ditulis ulang
    assert "SUDAH DICATAT" not in llm_palsu.prompt[0]
    assert "- [keputusan] Anggaran maksimal Rp6,5 juta" in llm_palsu.prompt[1]


# ---------- Retry & error ----------
def test_retry_berhasil_setelah_gagal_sementara():
    hitung = {"n": 0}
    jeda = []

    def fungsi():
        hitung["n"] += 1
        if hitung["n"] < 3:
            raise LLMError("server sibuk", bisa_diulang=True)
        return "ok"

    assert panggil_dengan_retry(fungsi, percobaan=5, jeda_awal=2, tidur=jeda.append) == "ok"
    assert hitung["n"] == 3 and len(jeda) == 2 and jeda[1] > jeda[0]


def test_retry_menyerah_dengan_pesan_jelas():
    def fungsi():
        raise LLMError("Kuota habis", bisa_diulang=True)

    with pytest.raises(LLMError, match="sudah dicoba 3 kali"):
        panggil_dengan_retry(fungsi, percobaan=3, jeda_awal=1, tidur=lambda s: None)


def test_error_tidak_bisa_diulang_langsung_dilempar():
    hitung = {"n": 0}

    def fungsi():
        hitung["n"] += 1
        raise LLMError("API key salah")

    with pytest.raises(LLMError, match="API key salah"):
        panggil_dengan_retry(fungsi, percobaan=5, jeda_awal=1, tidur=lambda s: None)
    assert hitung["n"] == 1


@pytest.mark.parametrize("kode,diulang,kata", [
    (429, True, "per menit"), (503, True, "sibuk"), (401, False, "API key"),
    (404, False, "tidak ditemukan"), (400, False, "ditolak")])
def test_terjemahan_error_gemini(kode, diulang, kata):
    from google.genai import errors

    kelas = errors.ClientError if kode < 500 else errors.ServerError
    e = kelas(kode, {"error": {"code": kode, "message": "dummy", "status": "X"}})
    hasil = _terjemahkan_error_gemini(e, "model-dummy")
    assert hasil.bisa_diulang is diulang
    assert kata in str(hasil)


def test_kuota_harian_tidak_diulang_dan_menyebut_waktu_pulih():
    from google.genai import errors

    detail = {"error": {"code": 429, "message": "dummy", "status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
            {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier", "quotaValue": "20"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "49622s"}]}}
    hasil = _terjemahkan_error_gemini(errors.ClientError(429, detail), "model-dummy")
    assert hasil.bisa_diulang is False
    assert "harian" in str(hasil) and "20 permintaan/hari" in str(hasil) and "13 jam 47 menit" in str(hasil)


def test_kuota_per_menit_memakai_saran_jeda_server():
    from google.genai import errors

    detail = {"error": {"code": 429, "message": "dummy", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
            {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "quotaValue": "5"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "31s"}]}}
    e = _terjemahkan_error_gemini(errors.ClientError(429, detail), "model-dummy")
    assert e.bisa_diulang is True and e.jeda_saran == 31.0
    jeda, hitung = [], {"n": 0}

    def fungsi():
        hitung["n"] += 1
        if hitung["n"] == 1:
            raise e
        return "ok"

    assert panggil_dengan_retry(fungsi, percobaan=3, jeda_awal=1, tidur=jeda.append) == "ok"
    assert jeda[0] == 31.0


def test_gemini_tanpa_api_key_memberi_pesan_jelas():
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        GeminiProvider("", "", 10, 1, 1, None)


# ---------- Pipeline: kegagalan LLM tidak merusak transkrip ----------
def _tunggu(client, rapat_id, batas=20):
    mulai = time.time()
    while time.time() - mulai < batas:
        r = client.get(f"/api/rapat/{rapat_id}").json()
        if r["status"] in ("selesai", "gagal"):
            return r
        time.sleep(0.1)
    raise AssertionError("Pekerjaan tidak selesai")


def test_llm_gagal_lalu_proses_ulang_tanpa_transkripsi_ulang(tmp_path, monkeypatch, llm_palsu):
    from app.main import app

    mp3 = tmp_path / "dummy.mp3"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=2", str(mp3)], check=True)
    panggilan_stt = {"n": 0}

    def stt_palsu(path_wav, progres=lambda p: None):
        panggilan_stt["n"] += 1
        return stt.HasilTranskripsi(segmen=[dict(s) for s in SEGMEN], bahasa="id", durasi_detik=2.0,
                                    model="palsu", device="cpu")

    monkeypatch.setattr(stt, "transkripsi", stt_palsu)
    llm_palsu.error = LLMError("Kuota Gemini habis (429). (sudah dicoba 5 kali)", bisa_diulang=True)
    with TestClient(app) as client:
        masuk(client)
        with open(mp3, "rb") as f:
            rid = client.post("/api/rapat", files={"file": ("dummy.mp3", f)},
                              data={"judul": "dummy", "jenis": "kampus"}).json()["id"]
        r = _tunggu(client, rid)
        assert r["status"] == "gagal"
        assert "Transkrip sudah tersimpan" in r["pesan"] and "Kuota" in r["pesan"]
        assert len(client.get(f"/api/rapat/{rid}/transkrip").json()) == len(SEGMEN)
        assert client.get(f"/api/rapat/{rid}/notulen").status_code == 404

        llm_palsu.error = None
        llm_palsu.jawaban = [JAWABAN_DUMMY]
        assert client.post(f"/api/rapat/{rid}/ulang").status_code == 200
        r = _tunggu(client, rid)
        assert r["status"] == "selesai", r["pesan"]
        assert panggilan_stt["n"] == 1  # tidak mentranskripsi ulang
        n = client.get(f"/api/rapat/{rid}/notulen").json()
        assert n["status"] == "draf"
        assert n["isi"]["meta"]["jumlah_status"]["terbukti"] == 2
        assert "2 poin terbukti, 1 perlu diperiksa" in r["pesan"]
