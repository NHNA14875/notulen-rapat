"""Setiap sesi test memakai folder data sementara, bukan data/ asli,
dan LLM palsu (dummy) — unit test tidak pernah memanggil Gemini sungguhan."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="notulen_test_")
os.environ["DATA_DIR"] = _tmp
os.environ["PEMANASAN_EMBEDDING"] = "false"
os.environ["AUTH_AKTIF"] = "false"  # bawaan; test login menyalakannya sendiri

import pytest  # noqa: E402

from app.llm import LLMProvider  # noqa: E402


class LLMPalsu(LLMProvider):
    """Mengembalikan jawaban yang sudah disiapkan (dummy). Mencatat setiap prompt."""

    nama = "palsu/dummy"

    def __init__(self, jawaban=None, error=None):
        self.jawaban = list(jawaban or [])
        self.error = error
        self.prompt = []

    def generate_json(self, system, prompt, skema):
        self.prompt.append(prompt)
        if self.error:
            raise self.error
        if self.jawaban:
            j = self.jawaban.pop(0)
            return skema.model_validate(j(prompt) if callable(j) else j)
        return skema.model_validate({"ringkasan": "dummy", "keputusan": [], "tugas": [],
                                     "poin_penting": []})

    def generate_text(self, system, prompt):
        self.prompt.append(prompt)
        return "dummy"


@pytest.fixture(autouse=True)
def llm_palsu(monkeypatch):
    palsu = LLMPalsu()
    monkeypatch.setattr("app.notulen.get_provider", lambda **k: palsu)
    monkeypatch.setattr("app.chatbot.get_provider", lambda **k: palsu)
    return palsu


class EmbedderPalsu:
    """Embedding dummy (hash kata → vektor 64 dimensi). Unit test tidak mengunduh model e5."""

    nama = "palsu/dummy"

    def _vektor(self, teks):
        import hashlib
        import math
        import re

        v = [0.0] * 64
        for kata in re.findall(r"\w+", teks.lower()):
            v[int(hashlib.md5(kata.encode()).hexdigest(), 16) % 64] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def passage(self, teks):
        return [self._vektor(t) for t in teks]

    def query(self, teks):
        return self._vektor(teks)

    def simetris(self, teks):
        return [self._vektor(t) for t in teks]


@pytest.fixture(autouse=True)
def embedder_palsu(monkeypatch):
    e = EmbedderPalsu()
    monkeypatch.setattr("app.indeks.get_embedder", lambda: e)
    return e


@pytest.fixture
def jeda(monkeypatch):
    """Retry LLM tidak benar-benar tidur; lama jeda dicatat (dipakai test Groq dan test tunggu batas)."""
    from app import llm

    dicatat = []
    monkeypatch.setattr(llm.time, "sleep", dicatat.append)
    return dicatat
