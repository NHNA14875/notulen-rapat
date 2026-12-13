"""Aplikasi FastAPI: Sistem Notulen Rapat Otomatis dan Chatbot.

APP_MODE=dev       : API saja; frontend dijalankan Vite (run_dev.ps1) yang meneruskan /api ke sini.
APP_MODE=produksi  : frontend hasil `npm run build` ikut dilayani di port yang sama (run_prod.ps1 / Docker).
"""
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

from . import auth, config, jobs, kuota
from .auth import wajib_login
from .db import init_db
from .routes_chat import router as router_chat
from .routes_notulen import router as router_notulen
from .routes_rapat import router as router_rapat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.kunci_rahasia()  # produksi tanpa SECRET_KEY → gagal start dengan pesan jelas
    init_db()
    if auth.jumlah_pengguna() == 0:
        log.warning("Belum ada akun login. Buat dulu: python -m app.akun tambah <username>")
    jobs.mulai_worker()
    if config.PEMANASAN_EMBEDDING:
        from . import indeks

        threading.Thread(target=indeks.pemanasan, name="pemanasan-indeks", daemon=True).start()
    yield


class HeaderKeamanan:
    """Header keamanan dasar untuk semua respons (ASGI murni, aman untuk audio/streaming)."""

    HEADER = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "same-origin"}

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def kirim(pesan):
            if pesan["type"] == "http.response.start":
                h = MutableHeaders(scope=pesan)
                for k, v in self.HEADER.items():
                    h.setdefault(k, v)
            await send(pesan)

        await self.app(scope, receive, kirim)


def pasang_frontend(app: FastAPI, dist: Path) -> None:
    """Layani hasil build React: /assets/* statis, path lain → index.html (routing di browser)."""
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"APP_MODE=produksi tetapi frontend belum di-build ({index} tidak ada). "
                           "Jalankan: cd frontend; npm run build")
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Endpoint tidak ditemukan")
        berkas = (dist / path).resolve()
        if path and berkas.is_file() and berkas.is_relative_to(dist):
            return FileResponse(berkas)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def buat_app() -> FastAPI:
    produksi = config.PRODUKSI
    app = FastAPI(title="Notulen Rapat Otomatis", lifespan=lifespan,
                  # Dokumentasi API hanya di dev; di produksi tidak perlu terbuka ke internet
                  docs_url=None if produksi else "/docs", redoc_url=None,
                  openapi_url=None if produksi else "/openapi.json")
    app.add_middleware(HeaderKeamanan)
    if config.CORS_ORIGINS:
        app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                           allow_methods=["*"], allow_headers=["*"])

    app.include_router(auth.router)
    app.include_router(router_rapat)
    app.include_router(router_notulen)
    app.include_router(router_chat)

    @app.get("/api/health")
    def health():
        from .stt import nama_provider

        return {
            "status": "ok",
            "mode": "produksi" if produksi else "dev",
            "llm_provider": config.LLM_PROVIDER,
            "llm_siap": {
                "gemini": bool(config.GEMINI_API_KEY and config.GEMINI_MODEL),
                "groq": bool(config.GROQ_API_KEY and config.GROQ_MODEL),
                "ollama": bool(config.OLLAMA_MODEL),
            }.get(config.LLM_PROVIDER, False),
            "stt_provider": nama_provider(),
            "whisper_model": config.WHISPER_MODEL,
            "whisper_device": config.WHISPER_DEVICE,
        }

    @app.get("/api/penggunaan-llm", dependencies=[Depends(wajib_login)])
    def penggunaan_llm(tanggal: str = ""):
        """Pemakaian token LLM aplikasi ini per hari (bawaan: hari ini) dan batas harian bila diatur."""
        return {"provider": config.LLM_PROVIDER, **kuota.ringkasan(tanggal or None)}

    if produksi:
        pasang_frontend(app, config.FRONTEND_DIST)
    return app


app = buat_app()
