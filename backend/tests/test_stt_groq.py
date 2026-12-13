"""STT cloud Groq (Fase 6b) dengan respons HTTP tiruan (httpx.MockTransport): tanpa kuota. Audio dummy."""
import json
import math
import random
import struct
import wave

import httpx
import pytest

from app import stt_groq
from app.stt_groq import GroqSTTProvider, STTError, buang_ulangan, kode_bahasa, rencana_potongan


def _wav(path, detik, derau=False):
    """WAV 16 kHz mono dummy: nada 440 Hz, atau derau acak (sulit dikompres FLAC)."""
    acak = random.Random(1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        sampel = (int(acak.uniform(-20000, 20000)) if derau else int(8000 * math.sin(2 * math.pi * 440 * i / 16000))
                  for i in range(int(16000 * detik)))
        w.writeframes(b"".join(struct.pack("<h", s) for s in sampel))
    return path


def _verbose(segmen, bahasa="indonesian"):
    return {"task": "transcribe", "language": bahasa, "duration": 0, "text": " ".join(s[2] for s in segmen),
            "segments": [{"id": i, "seek": 0, "start": a, "end": b, "text": " " + t, "tokens": [1],
                          "temperature": 0.0, "avg_logprob": lp, "compression_ratio": 1.2, "no_speech_prob": ns}
                         for i, (a, b, t, lp, ns) in enumerate(segmen)]}


class Server:
    def __init__(self, *respons):
        self.respons = list(respons)
        self.permintaan = []

    def __call__(self, request):
        self.permintaan.append(request)
        r = self.respons.pop(0) if len(self.respons) > 1 else self.respons[0]
        return r(request) if callable(r) else r


def _provider(server, **kw):
    kw.setdefault("tidur", lambda d: None)
    kw.setdefault("celah_detik", 0)  # pemulihan celah diuji terpisah
    return GroqSTTProvider("kunci-dummy", transport=httpx.MockTransport(server), **kw)


def _form(request) -> str:
    return request.content.decode("latin-1")


# ---------- Fungsi murni ----------
def test_kode_bahasa_dari_nama_whisper():
    assert kode_bahasa("Indonesian") == "id" and kode_bahasa("english") == "en"
    assert kode_bahasa("javanese") == "jw" and kode_bahasa("sundanese") == "su"
    assert kode_bahasa("id") == "id" and kode_bahasa(None) == "" and kode_bahasa("klingon") == ""


def test_rencana_potongan_inti_tidak_bertumpuk():
    r = rencana_potongan(90.0, 3, 5.0)
    assert [(round(m, 2), round(p, 2)) for m, p, _, _ in r] == [(0.0, 35.0), (25.0, 40.0), (55.0, 35.0)]
    assert r[0][2] == -math.inf and r[-1][3] == math.inf
    assert [(a, b) for _, _, a, b in r][1] == (30.0, 60.0)


# ---------- Satu permintaan ----------
def test_transkripsi_satu_file_format_segmen_seragam(tmp_path):
    wav = _wav(tmp_path / "dummy.wav", 3.0)
    server = Server(httpx.Response(200, json=_verbose([
        (0.0, 1.4, "Selamat pagi semua.", -0.2, 0.01),
        (1.4, 2.2, "Terima kasih telah menonton.", -1.5, 0.9),  # halusinasi di bagian hening → dibuang
        (2.2, 2.9, "Kita mulai rapatnya.", -0.3, 0.02)])))
    progres = []
    h = _provider(server).transkripsi(wav, progres.append)

    assert [s["teks"] for s in h.segmen] == ["Selamat pagi semua.", "Kita mulai rapatnya."]
    assert all(set(s) == {"id", "mulai_detik", "selesai_detik", "teks", "bahasa"} for s in h.segmen)
    assert [s["bahasa"] for s in h.segmen] == ["id", "id"] and h.bahasa == "id"
    assert h.model == "groq/whisper-large-v3-turbo" and h.device == "cloud"
    assert 2.9 < h.durasi_detik < 3.1 and progres == [1.0]
    assert any("1 segmen tanpa ucapan dibuang" in c for c in h.catatan)

    (req,) = server.permintaan
    assert str(req.url) == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert req.headers["Authorization"] == "Bearer kunci-dummy"
    isi = _form(req)
    for nilai in ('name="model"\r\n\r\nwhisper-large-v3-turbo', 'name="response_format"\r\n\r\nverbose_json',
                  'filename="audio.flac"', "Content-Type: audio/flac", "fLaC"):
        assert nilai in isi
    assert 'name="language"' not in isi  # deteksi otomatis


def test_bahasa_dipaksa_lewat_whisper_language(tmp_path):
    server = Server(httpx.Response(200, json=_verbose([(0, 1, "halo", -0.1, 0.0)])))
    _provider(server, bahasa="ID").transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert 'name="language"\r\n\r\nid' in _form(server.permintaan[0])


# ---------- Pemecahan audio besar ----------
def test_audio_besar_dipecah_dan_segmen_tumpang_tindih_tidak_ganda(tmp_path, monkeypatch):
    wav = _wav(tmp_path / "d.wav", 1.0)
    # Rencana tetap (detik): inti [0,30) [30,60) [60,90), tumpang tindih 5 detik
    rencana = [(tmp_path / f"b{k}.flac", m, a, b) for k, (m, _, a, b) in enumerate(rencana_potongan(90, 3, 5))]
    monkeypatch.setattr(GroqSTTProvider, "_siapkan_potongan", lambda self, *a: rencana)
    for f, *_ in rencana:
        f.write_bytes(b"fLaC dummy")
    monkeypatch.setattr(stt_groq, "durasi_wav", lambda p: 90.0)
    # Detik lokal per potongan. Potongan 2 mulai di 25 s, potongan 3 di 55 s.
    server = Server(
        httpx.Response(200, json=_verbose([(0, 10, "satu", -0.1, 0), (27, 33, "batas A versi 1", -0.1, 0)])),
        httpx.Response(200, json=_verbose([(2, 8, "batas A versi 2", -0.1, 0),  # 27-33 s: tengah 30 → milik inti 2
                                           (10, 20, "dua", -0.1, 0),
                                           (31, 38, "batas B", -0.1, 0)], bahasa="english")),  # 56-63: tengah 59.5
        httpx.Response(200, json=_verbose([(1, 8, "batas B lagi", -0.1, 0),  # 56-63 s → milik inti 2, dibuang
                                           (20, 30, "tiga", -0.1, 0)])))
    progres = []
    h = _provider(server).transkripsi(wav, progres.append)

    assert [(s["mulai_detik"], s["teks"], s["bahasa"]) for s in h.segmen] == [
        (0.0, "satu", "id"), (27.0, "batas A versi 2", "en"), (35.0, "dua", "en"),
        (56.0, "batas B", "en"), (75.0, "tiga", "id")]
    assert len(server.permintaan) == 3 and progres == pytest.approx([1 / 3, 2 / 3, 1.0])
    assert any("3 potongan" in c for c in h.catatan)


def test_siapkan_potongan_dengan_ffmpeg_di_bawah_batas_ukuran(tmp_path):
    wav = _wav(tmp_path / "derau.wav", 12.0, derau=True)  # derau: FLAC ±370 KB
    p = _provider(Server(httpx.Response(200, json={})), maks_mb=0.15, overlap_detik=1.0)
    potongan = p._siapkan_potongan(wav, 12.0, tmp_path)
    assert len(potongan) >= 3
    assert all(f.stat().st_size <= p.maks_byte and f.read_bytes()[:4] == b"fLaC" for f, *_ in potongan)
    assert potongan[0][2] == -math.inf and potongan[-1][3] == math.inf


# ---------- Error dan batas ----------
def test_batas_per_menit_ditunggu_lalu_diulang(tmp_path):
    jeda = []
    server = Server(
        httpx.Response(429, json={"error": {"message": "Rate limit reached for model `whisper-large-v3-turbo` "
                                            "on requests per minute (RPM): Limit 20, Used 20, Requested 1. "
                                            "Please try again in 2.5s."}}),
        httpx.Response(200, json=_verbose([(0, 1, "halo", -0.1, 0)])))
    h = _provider(server, tidur=jeda.append).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert h.segmen[0]["teks"] == "halo" and jeda == [3.5] and len(server.permintaan) == 2


def test_batas_audio_per_hari_tidak_ditunggu(tmp_path):
    server = Server(httpx.Response(429, json={"error": {"message": (
        "Rate limit reached for model `whisper-large-v3-turbo` in organization `org_RAHASIA` on seconds of "
        "audio per day (ASD): Limit 28800, Used 28750, Requested 129. Please try again in 2h5m.")}}))
    with pytest.raises(STTError) as e:
        _provider(server).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert "detik audio per hari" in str(e.value) and "2 jam 5 menit" in str(e.value)
    assert "org_RAHASIA" not in str(e.value) and len(server.permintaan) == 1


@pytest.mark.parametrize("kode,cocok", [(401, "GROQ_API_KEY ditolak"), (404, "tidak ditemukan"),
                                        (413, "terlalu besar"), (400, "menolak audio")])
def test_error_yang_tidak_diulang(tmp_path, kode, cocok):
    server = Server(httpx.Response(kode, json={"error": {"message": "pesan dummy"}}))
    with pytest.raises(STTError, match=cocok):
        _provider(server).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert len(server.permintaan) == 1


def test_gangguan_server_dan_koneksi_diulang(tmp_path):
    def putus(request):
        raise httpx.ConnectError("dummy")

    jeda = []
    server = Server(httpx.Response(503, text="dummy"), putus,
                    httpx.Response(200, json=_verbose([(0, 1, "halo", -0.1, 0)])))
    h = _provider(server, tidur=jeda.append).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert h.segmen[0]["teks"] == "halo" and jeda == [5.0, 10.0]


def test_menyerah_setelah_jatah_percobaan(tmp_path):
    server = Server(httpx.Response(503, text="dummy"))
    with pytest.raises(STTError, match="setelah 2 percobaan"):
        _provider(server, percobaan=2).transkripsi(_wav(tmp_path / "d.wav", 1.0))


def test_tanpa_api_key_pesan_jelas():
    with pytest.raises(STTError, match="GROQ_API_KEY"):
        GroqSTTProvider("")


def test_api_key_tidak_pernah_muncul_di_pesan_error(tmp_path):
    server = Server(httpx.Response(400, text=json.dumps({"error": {"message": "bad request dummy"}})))
    with pytest.raises(STTError) as e:
        GroqSTTProvider("gsk_RAHASIA_DUMMY", transport=httpx.MockTransport(server),
                        tidur=lambda d: None).transkripsi(_wav(tmp_path / "d.wav", 1.0))
    assert "gsk_RAHASIA_DUMMY" not in str(e.value)


# ---------- Pemulihan celah (Whisper berhenti lebih awal setelah ganti bahasa) ----------
def test_celah_di_ujung_dikirim_ulang_dengan_bahasa_potongan(tmp_path):
    wav = _wav(tmp_path / "d.wav", 30.0)
    server = Server(
        # Respons utama berhenti di detik 10 walau audio 30 detik (pola yang terlihat di uji Groq sungguhan)
        httpx.Response(200, json=_verbose([(0, 5, "Pembukaan.", -0.1, 0), (5, 10, "This event.", -0.2, 0)])),
        # Celah 10-30 s dikirim mulai 9,5 s → detik lokal + 9,5
        httpx.Response(200, json=_verbose([(0.5, 5.0, "Rapat berikutnya hari Senin.", -0.1, 0),
                                           (6.0, 9.0, "Rapat ditutup.", -0.1, 0)])))
    h = _provider(server, celah_detik=8).transkripsi(wav)
    assert [(s["mulai_detik"], s["teks"]) for s in h.segmen] == [
        (0.0, "Pembukaan."), (5.0, "This event."), (10.0, "Rapat berikutnya hari Senin."), (15.5, "Rapat ditutup.")]
    assert len(server.permintaan) == 2
    assert 'name="language"' not in _form(server.permintaan[0])
    assert 'name="language"\r\n\r\nid' in _form(server.permintaan[1])  # bahasa potongan (Indonesian)
    assert any("10.0-30.0 s → 2 segmen" in c for c in h.catatan)


def test_celah_di_tengah_dan_jeda_pendek_tidak_dikirim_ulang(tmp_path):
    wav = _wav(tmp_path / "d.wav", 30.0)
    server = Server(
        httpx.Response(200, json=_verbose([(0, 4, "a", -0.1, 0), (8, 12, "b", -0.1, 0),  # jeda 4 s: biarkan
                                           (22, 29.5, "d", -0.1, 0)])),  # celah 12-22 s: dikirim ulang
        httpx.Response(200, json=_verbose([(1, 6, "c", -0.1, 0)])))
    h = _provider(server, celah_detik=8).transkripsi(wav)
    assert [s["teks"] for s in h.segmen] == ["a", "b", "c", "d"] and h.segmen[2]["mulai_detik"] == 12.5
    assert len(server.permintaan) == 2


def test_celah_tanpa_ucapan_tidak_menambah_segmen(tmp_path):
    wav = _wav(tmp_path / "d.wav", 30.0)
    server = Server(httpx.Response(200, json=_verbose([(0, 10, "a", -0.1, 0)])),
                    httpx.Response(200, json=_verbose([(0, 20, "Terima kasih.", -1.4, 0.95)])))  # hening
    h = _provider(server, celah_detik=8).transkripsi(wav)
    assert [s["teks"] for s in h.segmen] == ["a"] and len(server.permintaan) == 2


def test_kata_terulang_di_awal_celah_dibuang():
    assert buang_ulangan("I think Google Form is enough for this event.",
                         "event. Setuju, kita pakai Google Form saja.") == "Setuju, kita pakai Google Form saja."
    assert buang_ulangan("rapat kita tutup", "kita tutup. Terima kasih.") == "Terima kasih."
    assert buang_ulangan("Halo semua.", "Selamat pagi.") == "Selamat pagi."
    assert buang_ulangan("event", "event") == ""  # segmen kosong nanti dibuang rapikan_segmen
