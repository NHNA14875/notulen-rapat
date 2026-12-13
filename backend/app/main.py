"""Aplikasi FastAPI: Sistem Notulen Rapat Otomatis dan Chatbot."""
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from . import config, jobs, kuota
from .auth import wajib_login
from .db import init_db
from .routes_chat import router as router_chat
from .routes_notulen import router as router_notulen
from .routes_rapat import router as router_rapat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    jobs.mulai_worker()
    if config.PEMANASAN_EMBEDDING:
        from . import indeks

        threading.Thread(target=indeks.pemanasan, name="pemanasan-indeks", daemon=True).start()
    yield


app = FastAPI(title="Notulen Rapat Otomatis", lifespan=lifespan)
app.include_router(router_rapat)
app.include_router(router_notulen)
app.include_router(router_chat)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_provider": config.LLM_PROVIDER,
        "llm_siap": {
            "gemini": bool(config.GEMINI_API_KEY and config.GEMINI_MODEL),
            "groq": bool(config.GROQ_API_KEY and config.GROQ_MODEL),
            "ollama": bool(config.OLLAMA_MODEL),
        }.get(config.LLM_PROVIDER, False),
        "whisper_model": config.WHISPER_MODEL,
        "whisper_device": config.WHISPER_DEVICE,
    }


@app.get("/api/penggunaan-llm", dependencies=[Depends(wajib_login)])
def penggunaan_llm(tanggal: str = ""):
    """Pemakaian token LLM aplikasi ini per hari (bawaan: hari ini) dan batas harian bila diatur."""
    return {"provider": config.LLM_PROVIDER, **kuota.ringkasan(tanggal or None)}
