"""Unit test catatan pemakaian token harian dan batas harian (kuota.py). Pemakaian di sini DUMMY."""
import pytest
from fastapi.testclient import TestClient

from tests.bantuan import masuk

from app import kuota
from app.chatbot import jawab
from app.llm import LLMError
from app.notulen import susun_notulen
from tests.conftest import LLMPalsu
from tests.test_bukti import SEGMEN


class LLMBerhitung(LLMPalsu):
    """LLM palsu yang mencatat pemakaian token dummy seperti provider sungguhan."""

    nama = "palsu/berhitung-dummy"

    def __init__(self, *a, token=1000, **k):
        super().__init__(*a, **k)
        self.token = token

    def generate_json(self, system, prompt, skema):
        self.penggunaan.permintaan += 1
        self.penggunaan.token_masuk += self.token
        return super().generate_json(system, prompt, skema)


@pytest.fixture(autouse=True)
def buku_kosong(tmp_path, monkeypatch):
    monkeypatch.setattr(kuota, "_path", lambda: tmp_path / "penggunaan_llm.jsonl")
    monkeypatch.delenv("LLM_BATAS_TOKEN_HARIAN", raising=False)


def test_notulen_dan_chat_tercatat_per_hari():
    llm = LLMBerhitung(token=1200)
    susun_notulen(SEGMEN, provider=llm, rapat_id=7)
    r = kuota.ringkasan()
    assert r["total"]["permintaan"] == 1 and r["total"]["token_total"] == 1200
    assert r["per_tujuan"]["notulen"]["token_total"] == 1200
    assert r["batas_token_harian"] is None and r["sisa_token"] is None
    assert kuota.ringkasan("2000-01-01")["total"]["token_total"] == 0


def test_pemakaian_tetap_tercatat_walau_llm_gagal_di_tengah():
    llm = LLMBerhitung(token=500, error=LLMError("dummy gagal"))
    with pytest.raises(LLMError):
        susun_notulen(SEGMEN, provider=llm)
    assert kuota.ringkasan()["total"]["token_total"] == 500


def test_batas_harian_menghentikan_permintaan_baru(monkeypatch):
    monkeypatch.setenv("LLM_BATAS_TOKEN_HARIAN", "1000")
    llm = LLMBerhitung(token=1500)
    susun_notulen(SEGMEN, provider=llm)  # di bawah batas saat dimulai → tetap jalan (batas lunak)
    with pytest.raises(LLMError, match="Batas pemakaian harian"):
        susun_notulen(SEGMEN, provider=llm)
    assert llm.penggunaan.permintaan == 1  # permintaan kedua tidak dikirim
    assert kuota.ringkasan()["sisa_token"] == 0


def test_chat_tercatat(monkeypatch):
    monkeypatch.setattr("app.chatbot.indeks.cari",
                        lambda q, rapat_id=None, k=6: [{"rapat_id": 1, "mulai_detik": 0, "selesai_detik": 60,
                                                        "teks": "dummy"}])
    llm = LLMBerhitung(token=300, jawaban=[{"ditemukan": False, "jawaban": "", "sumber": []}])
    jawab("pertanyaan dummy?", 1, {1: {"judul": "dummy", "tanggal": "2026-01-01"}}, lambda r: [], provider=llm)
    assert kuota.ringkasan()["per_tujuan"]["chat"]["token_total"] == 300


def test_endpoint_penggunaan_llm(monkeypatch):
    from app.main import app

    monkeypatch.setenv("LLM_BATAS_TOKEN_HARIAN", "150000")
    kuota.catat("notulen", "palsu/dummy", {"permintaan": 2, "token_masuk": 900, "token_total": 1000})
    with TestClient(app) as c:
        masuk(c)
        d = c.get("/api/penggunaan-llm").json()
    assert d["total"]["token_total"] == 1000 and d["sisa_token"] == 149000
    assert "batas_penyedia" in d


def test_batas_penyedia_groq(monkeypatch):
    monkeypatch.setattr(kuota.config, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(kuota.config, "GROQ_MODEL", "openai/gpt-oss-120b")
    monkeypatch.delenv("GROQ_TPD", raising=False)
    assert kuota.batas_penyedia() == {"nama": "Groq", "model": "openai/gpt-oss-120b", "token_harian": 200000,
                                      "dari_env": False}
    monkeypatch.setenv("GROQ_TPD", "500000")
    assert kuota.batas_penyedia()["token_harian"] == 500000 and kuota.batas_penyedia()["dari_env"]
    monkeypatch.setenv("GROQ_TPD", "bukan angka")
    assert kuota.batas_penyedia() is None
    monkeypatch.delenv("GROQ_TPD")
    monkeypatch.setattr(kuota.config, "GROQ_MODEL", "model/lain")  # batas model lain tidak ditebak
    assert kuota.batas_penyedia() is None
    monkeypatch.setattr(kuota.config, "LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GROQ_TPD", "500000")
    assert kuota.batas_penyedia() is None
