"""Server aplikasi untuk uji browser yang memproses rekaman sungguhan TANPA kuota LLM.

Rekaman diproses lewat alur asli (unggah → ffmpeg → Whisper lokal → indeks → notulen), tetapi:
- LLM diganti LLM TIRUAN di dalam proses ini, jadi tidak ada satu pun panggilan ke Groq/Gemini/Ollama;
- STT dipaksa lokal (Whisper di mesin ini), walaupun .env berisi STT_PROVIDER=groq.
Penggantian ini dilakukan di dalam proses, karena get_provider() dan nama_provider() membaca ulang .env
dengan override=True, sehingga variabel lingkungan saja tidak cukup.

Pengaturan lain (DATA_DIR, APP_MODE, AUTH_AKTIF) dari variabel lingkungan. Dipakai oleh tests/manual/uji_rekam.py.

    .\\.venv\\Scripts\\python.exe -m tests.manual.server_llm_tiruan --port 8016
"""
import argparse

import uvicorn

from app import chatbot, llm, notulen, stt
from app.llm import LLMProvider

RINGKASAN_TIRUAN = "dummy: ringkasan dari LLM tiruan (uji rekam langsung, tanpa kuota LLM)."


class LLMTiruan(LLMProvider):
    nama = "tiruan/uji-rekam"

    def generate_json(self, system, prompt, skema):
        return skema.model_validate({"ringkasan": RINGKASAN_TIRUAN, "keputusan": [], "tugas": [], "poin_penting": []})

    def generate_text(self, system, prompt):
        return "dummy: jawaban LLM tiruan."


def pasang_tiruan() -> None:
    tiruan = lambda **k: LLMTiruan()  # noqa: E731
    notulen.get_provider = chatbot.get_provider = llm.get_provider = tiruan
    stt.nama_provider = lambda: "local"


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--port", type=int, default=8016)
    port = a.parse_args().port
    pasang_tiruan()
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
