"""Unit test GroqProvider dengan respons HTTP TIRUAN (httpx.MockTransport).
Tidak ada permintaan ke Groq sungguhan, jadi kuota tidak terpakai. Semua data DUMMY."""
import json
from types import SimpleNamespace

import httpx
import pytest

from app import llm
from app.chatbot import JawabanLLM
from app.llm import (GeminiProvider, GroqProvider, LLMError, _durasi, _terjemahkan_error_groq,
                     perkiraan_karakter_transkrip, skema_ketat)
from app.notulen import NotulenLLM, RingkasanGabungan, susun_notulen
from tests.test_bukti import SEGMEN
from tests.test_notulen import JAWABAN_DUMMY

HEADER_BATAS = {"x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": "997",
                "x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "5200"}


def _ok(isi, finish="stop", usage=None):
    konten = isi if isinstance(isi, str) else json.dumps(isi)
    return httpx.Response(200, headers=HEADER_BATAS, json={
        "choices": [{"index": 0, "message": {"role": "assistant", "content": konten}, "finish_reason": finish}],
        "usage": usage or {"prompt_tokens": 1200, "completion_tokens": 800,
                           "completion_tokens_details": {"reasoning_tokens": 300}}})


def _galat(kode, pesan, jenis="tokens", code="rate_limit_exceeded", headers=None):
    return httpx.Response(kode, headers=headers or {},
                          json={"error": {"message": pesan, "type": jenis, "code": code}})


# Pesan 429/413 dummy mengikuti format pesan error Groq (ID organisasi dummy)
TPM = ("Rate limit reached for model `model-dummy` in organization `org_dummy123` service tier `on_demand` "
       "on tokens per minute (TPM): Limit 8000, Used 7000, Requested 2500. Please try again in 7.5s.")
RPM = ("Rate limit reached for model `model-dummy` in organization `org_dummy123` service tier `on_demand` "
       "on requests per minute (RPM): Limit 30, Used 30, Requested 1. Please try again in 2s.")
RPD = ("Rate limit reached for model `model-dummy` in organization `org_dummy123` service tier `on_demand` "
       "on requests per day (RPD): Limit 1000, Used 1000, Requested 1. Please try again in 1m26.4s.")
TPD = ("Rate limit reached for model `model-dummy` in organization `org_dummy123` service tier `on_demand` "
       "on tokens per day (TPD): Limit 200000, Used 199500, Requested 2100. Please try again in 2h5m30s.")
BESAR = ("Request too large for model `model-dummy` in organization `org_dummy123` service tier `on_demand` "
         "on tokens per minute (TPM): Limit 8000, Requested 12034, please reduce your message size and try again.")


class Server:
    """Transport tiruan: mengembalikan respons berurutan dan mencatat setiap permintaan."""

    def __init__(self, *respons):
        self.respons = list(respons)
        self.permintaan = []

    def __call__(self, request: httpx.Request):
        self.permintaan.append(request)
        r = self.respons.pop(0)
        return r(request) if callable(r) else r


def _provider(server, **kw):
    kw.setdefault("percobaan", 3)
    return GroqProvider("kunci-dummy", "model-dummy", 10, kw.pop("percobaan"), 1, None,
                        transport=httpx.MockTransport(server), **kw)


@pytest.fixture
def jeda(monkeypatch):
    """Retry tidak benar-benar tidur; lama jeda dicatat."""
    dicatat = []
    monkeypatch.setattr(llm.time, "sleep", dicatat.append)
    return dicatat


# ---------- Permintaan & structured output ----------
def test_generate_json_mengirim_skema_strict_dan_mencatat_token():
    server = Server(_ok({"ringkasan": "Ringkasan dummy."}))
    p = _provider(server, reasoning_effort="LOW", maks_token_keluaran=4096)
    hasil = p.generate_json("sistem dummy", "prompt dummy", RingkasanGabungan)
    assert hasil.ringkasan == "Ringkasan dummy."

    req = server.permintaan[0]
    assert req.url == "https://api.groq.com/openai/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer kunci-dummy"
    badan = json.loads(req.content)
    assert badan["model"] == "model-dummy"
    assert badan["reasoning_effort"] == "low"
    assert badan["max_completion_tokens"] == 4096
    assert [m["role"] for m in badan["messages"]] == ["system", "user"]
    fmt = badan["response_format"]
    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"]["name"] == "RingkasanGabungan" and fmt["json_schema"]["strict"] is True
    assert fmt["json_schema"]["schema"]["additionalProperties"] is False

    assert p.penggunaan.ke_dict() == {"permintaan": 1, "gagal": 0, "token_masuk": 1200, "token_keluaran": 800,
                                      "token_penalaran": 300, "token_total": 2000}
    assert p.info_batas == {"sisa_permintaan_hari": 997, "batas_permintaan_hari": 1000,
                            "sisa_token_menit": 5200, "batas_token_menit": 8000}


def test_tanpa_reasoning_effort_parameter_tidak_dikirim():
    server = Server(_ok("teks dummy"))
    assert _provider(server).generate_text("s", "p") == "teks dummy"
    badan = json.loads(server.permintaan[0].content)
    assert "reasoning_effort" not in badan and "response_format" not in badan and "temperature" not in badan


@pytest.mark.parametrize("skema", [NotulenLLM, JawabanLLM, RingkasanGabungan])
def test_skema_ketat_semua_objek_tertutup_dan_wajib(skema):
    hasil = skema_ketat(skema.model_json_schema())
    objek = []

    def kumpulkan(n):
        if isinstance(n, dict):
            if "properties" in n:
                objek.append(n)
            for k, v in n.items():
                if k == "properties":
                    for isi in v.values():
                        kumpulkan(isi)
                elif k != "required":
                    kumpulkan(v)
        elif isinstance(n, list):
            for x in n:
                kumpulkan(x)

    kumpulkan(hasil)
    assert objek
    for o in objek:
        assert o["additionalProperties"] is False
        assert sorted(o["required"]) == sorted(o["properties"])
    assert '"title"' not in json.dumps({k: v for k, v in hasil.items() if k != "properties"})


def test_skema_ketat_tidak_membuang_properti_bernama_title():
    from pydantic import BaseModel

    class Dummy(BaseModel):
        title: str
        isi: str

    hasil = skema_ketat(Dummy.model_json_schema())
    assert set(hasil["properties"]) == {"title", "isi"}
    assert "title" not in hasil["properties"]["title"]  # kata kunci title di dalamnya tetap dibuang
    assert hasil["required"] == ["title", "isi"]


# ---------- Batas per menit: diulang otomatis ----------
def test_batas_token_per_menit_diulang_dengan_jeda_dari_server(jeda):
    server = Server(_galat(429, TPM, headers={"retry-after": "8"}), _ok({"ringkasan": "ok"}))
    p = _provider(server)
    assert p.generate_json("s", "p", RingkasanGabungan).ringkasan == "ok"
    assert len(server.permintaan) == 2
    assert jeda[0] >= 8.5  # 7.5 detik dari pesan + 1 detik pengaman
    assert p.penggunaan.permintaan == 2 and p.penggunaan.gagal == 1


@pytest.mark.parametrize("pesan,satuan", [(TPM, "token"), (RPM, "permintaan")])
def test_terjemahan_batas_per_menit(pesan, satuan):
    e = _terjemahkan_error_groq(429, {}, json.dumps({"error": {"message": pesan}}), "model-dummy")
    assert e.bisa_diulang is True and e.jeda_saran is not None
    assert f"Batas {satuan} Groq per menit" in str(e)


# ---------- Batas per hari: TIDAK diulang ----------
def test_kuota_permintaan_harian_tidak_diulang(jeda):
    server = Server(_galat(429, RPD, jenis="requests"))
    with pytest.raises(LLMError) as info:
        _provider(server, percobaan=5).generate_json("s", "p", RingkasanGabungan)
    assert len(server.permintaan) == 1 and jeda == []
    pesan = str(info.value)
    assert "Kuota harian Groq" in pesan and "1.000 permintaan/hari" in pesan and "1 menit" in pesan
    assert "org_dummy123" not in pesan


def test_kuota_token_harian_tidak_diulang(jeda):
    server = Server(_galat(429, TPD))
    with pytest.raises(LLMError) as info:
        _provider(server, percobaan=5).generate_json("s", "p", RingkasanGabungan)
    assert len(server.permintaan) == 1 and jeda == []
    pesan = str(info.value)
    assert info.value.bisa_diulang is False
    assert "token harian" in pesan and "199.500 dari 200.000 token/hari" in pesan and "2.100" in pesan
    assert "2 jam 5 menit" in pesan


def test_429_tanpa_jenis_tetapi_sisa_permintaan_harian_nol_dianggap_kuota_harian():
    e = _terjemahkan_error_groq(429, {"x-ratelimit-remaining-requests": "0", "retry-after": "300"},
                                "{}", "model-dummy")
    assert e.bisa_diulang is False and "Kuota harian Groq" in str(e) and "5 menit" in str(e)


def test_429_tanpa_jenis_dengan_jeda_lama_tidak_diulang():
    e = _terjemahkan_error_groq(429, {"retry-after": "3600"},
                                json.dumps({"error": {"message": "limit dummy"}}), "model-dummy")
    assert e.bisa_diulang is False and "1 jam 0 menit" in str(e)


def test_429_tanpa_jenis_dengan_jeda_pendek_diulang():
    e = _terjemahkan_error_groq(429, {"retry-after": "3"},
                                json.dumps({"error": {"message": "limit dummy"}}), "model-dummy")
    assert e.bisa_diulang is True and e.jeda_saran == 3.0


# ---------- Permintaan terlalu besar & jawaban terpotong ----------
def test_permintaan_terlalu_besar_minta_dipecah_tanpa_retry(jeda):
    server = Server(_galat(413, BESAR))
    with pytest.raises(LLMError) as info:
        _provider(server).generate_json("s", "p", RingkasanGabungan)
    assert info.value.perlu_dipecah is True and info.value.bisa_diulang is False
    assert len(server.permintaan) == 1
    assert "12.034" in str(info.value) and "8.000" in str(info.value)


def test_jawaban_terpotong_minta_dipecah():
    server = Server(_ok('{"ringkasan": "terpot', finish="length"))
    with pytest.raises(LLMError, match="terpotong") as info:
        _provider(server).generate_json("s", "p", RingkasanGabungan)
    assert info.value.perlu_dipecah is True and len(server.permintaan) == 1


def test_notulen_dipecah_ulang_otomatis_bila_terlalu_besar(llm_palsu, monkeypatch):
    def terlalu_besar(prompt):
        raise LLMError("terlalu besar (dummy)", perlu_dipecah=True)

    monkeypatch.setattr("app.notulen.MAKS_KARAKTER_MINIMUM", 300)
    llm_palsu.jawaban = [terlalu_besar]  # permintaan pertama ditolak, berikutnya jawaban bawaan
    llm_palsu.maks_karakter_transkrip = 1000
    panjang = sum(len(f"[{s['mulai_detik']:.1f}] {s['teks']}") + 1 for s in SEGMEN)
    assert 500 < panjang <= 1000  # transkrip dummy muat 1 bagian di batas 1000, tetapi tidak di 500
    n = susun_notulen(SEGMEN)
    assert n["meta"]["maks_karakter_bagian"] == 500
    assert n["meta"]["jumlah_bagian"] >= 2
    assert "Ini bagian" not in llm_palsu.prompt[0] and "Ini bagian 1 dari" in llm_palsu.prompt[1]


def test_notulen_tidak_dipecah_tanpa_batas(llm_palsu):
    def terlalu_besar(prompt):
        raise LLMError("terlalu besar (dummy)", perlu_dipecah=True)

    llm_palsu.jawaban = [terlalu_besar]
    with pytest.raises(LLMError, match="terlalu besar"):
        susun_notulen(SEGMEN, maks_karakter=1500)  # sudah di bawah batas minimum: jangan dipecah lagi


# ---------- Error lain ----------
@pytest.mark.parametrize("kode,badan,diulang,kata", [
    (401, {"error": {"message": "Invalid API Key", "code": "invalid_api_key"}}, False, "GROQ_API_KEY ditolak"),
    (404, {"error": {"message": "The model `x` does not exist", "code": "model_not_found"}}, False,
     "tidak ditemukan"),
    (400, {"error": {"message": "The model `x` has been decommissioned", "code": "model_decommissioned"}},
     False, "dihentikan"),
    (400, {"error": {"message": "Failed to generate JSON", "code": "json_validate_failed"}}, True, "format JSON"),
    (400, {"error": {"message": "Generated JSON does not match the expected schema. Please adjust your prompt."}},
     True, "format JSON"),
    (400, {"error": {"message": "invalid parameter dummy"}}, False, "ditolak Groq (400)"),
    (498, {"error": {"message": "flex capacity"}}, True, "penuh"),
    (503, {"error": {"message": "over capacity"}}, True, "sibuk"),
    (500, "bukan json", True, "sibuk"),
])
def test_terjemahan_error_groq(kode, badan, diulang, kata):
    teks = badan if isinstance(badan, str) else json.dumps(badan)
    e = _terjemahkan_error_groq(kode, {}, teks, "model-dummy")
    assert e.bisa_diulang is diulang and kata in str(e)


def test_koneksi_putus_diulang_lalu_berhasil(jeda):
    def putus(request):
        raise httpx.ConnectError("dummy")

    server = Server(putus, _ok("ok"))
    assert _provider(server).generate_text("s", "p") == "ok"
    assert len(jeda) == 1


def test_groq_tanpa_api_key_memberi_pesan_jelas():
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        GroqProvider("", "", 10, 1, 1, None)


@pytest.mark.parametrize("teks,detik", [("7.66s", 7.66), ("1m26.4s", 86.4), ("2h5m30s", 7530), ("500ms", 0.5),
                                        ("12", 12.0), ("", None), ("abc", None)])
def test_durasi_gaya_groq(teks, detik):
    assert _durasi(teks) == (pytest.approx(detik) if detik is not None else None)


def test_batas_transkrip_dihitung_dari_tpm():
    assert perkiraan_karakter_transkrip(8000) < perkiraan_karakter_transkrip(30000)
    assert _provider(Server()).maks_karakter_transkrip == perkiraan_karakter_transkrip(8000)
    assert _provider(Server(), maks_karakter_transkrip=5000).maks_karakter_transkrip == 5000


# ---------- Ujung ke ujung dengan respons tiruan ----------
def test_notulen_lewat_groq_tiruan_terverifikasi_dan_mencatat_pemakaian():
    server = Server(_ok(JAWABAN_DUMMY))
    n = susun_notulen(SEGMEN, judul="dummy", provider=_provider(server))
    assert n["meta"]["model"] == "groq/model-dummy"
    assert n["meta"]["jumlah_status"] == {"terbukti": 2, "perlu_diperiksa": 1}
    assert n["meta"]["penggunaan_llm"]["permintaan"] == 1
    assert n["meta"]["penggunaan_llm"]["token_total"] == 2000
    skema = json.loads(server.permintaan[0].content)["response_format"]["json_schema"]
    assert skema["name"] == "NotulenLLM"


def test_get_provider_memilih_groq_dan_pengaturan_chat(monkeypatch):
    monkeypatch.setattr(llm, "load_dotenv", lambda *a, **k: None)  # jangan baca .env asli
    for k, v in {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "kunci-dummy", "GROQ_MODEL": "model-dummy",
                 "GROQ_REASONING_EFFORT": "medium", "GROQ_REASONING_EFFORT_CHAT": "high",
                 "GROQ_MAX_COMPLETION_TOKENS": "3000", "GROQ_TPM": "30000", "GROQ_STRICT": "false",
                 "GROQ_MAKS_KARAKTER_TRANSKRIP": ""}.items():
        monkeypatch.setenv(k, v)
    p = llm.get_provider()
    assert isinstance(p, GroqProvider) and p.nama == "groq/model-dummy"
    assert p.reasoning_effort == "medium" and p.maks_token_keluaran == 3000 and p.strict is False
    assert p.maks_karakter_transkrip == perkiraan_karakter_transkrip(30000)
    assert llm.get_provider(tujuan="chat").reasoning_effort == "high"
    monkeypatch.delenv("GROQ_REASONING_EFFORT")
    monkeypatch.delenv("GROQ_REASONING_EFFORT_CHAT")
    assert llm.get_provider().reasoning_effort == "low"  # bawaan hemat kuota
    monkeypatch.setenv("LLM_PROVIDER", "tidak-ada")
    with pytest.raises(LLMError, match="groq"):
        llm.get_provider()


def test_gemini_juga_mencatat_token(monkeypatch):
    p = GeminiProvider("kunci-dummy", "model-dummy", 10, 1, 1, None)
    resp = SimpleNamespace(text='{"ringkasan": "dummy"}', candidates=None, prompt_feedback=None,
                           usage_metadata=SimpleNamespace(prompt_token_count=100, candidates_token_count=40,
                                                          thoughts_token_count=25))
    monkeypatch.setattr(p.client.models, "generate_content", lambda **k: resp)
    assert p.generate_json("s", "p", RingkasanGabungan).ringkasan == "dummy"
    assert p.penggunaan.ke_dict() == {"permintaan": 1, "gagal": 0, "token_masuk": 100, "token_keluaran": 65,
                                      "token_penalaran": 25, "token_total": 165}
