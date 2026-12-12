"""Aplikasi FastAPI: Sistem Notulen Rapat Otomatis dan Chatbot."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import config, jobs
from .db import init_db
from .routes_notulen import router as router_notulen
from .routes_rapat import router as router_rapat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    jobs.mulai_worker()
    yield


app = FastAPI(title="Notulen Rapat Otomatis", lifespan=lifespan)
app.include_router(router_rapat)
app.include_router(router_notulen)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_provider": config.LLM_PROVIDER,
        "llm_siap": bool(config.GEMINI_API_KEY and config.GEMINI_MODEL)
        if config.LLM_PROVIDER == "gemini"
        else bool(config.OLLAMA_MODEL),
        "whisper_model": config.WHISPER_MODEL,
        "whisper_device": config.WHISPER_DEVICE,
    }
