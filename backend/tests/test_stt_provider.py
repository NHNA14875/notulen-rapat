"""Kontrak format segmen yang wajib dipenuhi semua STTProvider. Data dummy."""
import pytest

from app import stt


def test_rapikan_segmen_format_seragam():
    mentah = [  # dummy, sengaja berantakan
        {"mulai_detik": 5.123, "selesai_detik": 7.0, "teks": "  kedua ", "bahasa": "EN"},
        {"mulai_detik": -0.2, "selesai_detik": 2, "teks": "pertama"},
        {"mulai_detik": 3, "selesai_detik": 4, "teks": "   "},
        {"mulai_detik": 9, "selesai_detik": 8, "teks": "selesai sebelum mulai"},
    ]
    hasil = stt.rapikan_segmen(mentah, bahasa_bawaan="id")
    assert hasil == [
        {"mulai_detik": 0.0, "selesai_detik": 2.0, "teks": "pertama", "bahasa": "id", "id": 0},
        {"mulai_detik": 5.12, "selesai_detik": 7.0, "teks": "kedua", "bahasa": "en", "id": 1},
        {"mulai_detik": 9.0, "selesai_detik": 9.0, "teks": "selesai sebelum mulai", "bahasa": "id", "id": 2},
    ]
    assert all(set(s) == {"id", "mulai_detik", "selesai_detik", "teks", "bahasa"} for s in hasil)


def test_pilih_provider_lewat_env(monkeypatch):
    monkeypatch.setattr(stt, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("STT_PROVIDER", "local")
    assert stt.get_stt_provider().nama == "local"
    monkeypatch.setenv("STT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "kunci-dummy")
    monkeypatch.setenv("GROQ_STT_MODEL", "")
    p = stt.get_stt_provider()
    assert p.nama == "groq" and p.model == "whisper-large-v3-turbo"
    monkeypatch.setenv("GROQ_API_KEY", "")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        stt.get_stt_provider()
    monkeypatch.setenv("STT_PROVIDER", "gemini")
    with pytest.raises(RuntimeError, match="tidak diimplementasikan"):
        stt.get_stt_provider()
    monkeypatch.setenv("STT_PROVIDER", "entah")
    with pytest.raises(RuntimeError, match="tidak dikenal"):
        stt.get_stt_provider()
