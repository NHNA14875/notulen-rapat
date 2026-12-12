"""Aplikasi FastAPI: Sistem Notulen Rapat Otomatis dan Chatbot."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import config
from .db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Notulen Rapat Otomatis", lifespan=lifespan)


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
