"""Setiap sesi test memakai folder data sementara, bukan data/ asli,
dan LLM palsu (dummy) — unit test tidak pernah memanggil Gemini sungguhan."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="notulen_test_")
os.environ["DATA_DIR"] = _tmp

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
    monkeypatch.setattr("app.notulen.get_provider", lambda: palsu)
    return palsu
