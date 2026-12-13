"""Aplikasi FastAPI: Sistem Notulen Rapat Otomatis dan Chatbot.

APP_MODE=dev       : API saja; frontend dijalankan Vite (run_dev.ps1) yang meneruskan /api ke sini.
APP_MODE=produksi  : frontend hasil `npm run build` ikut dilayani di port yang sama (run_prod.ps1 / Docker).
"""
import ipaddress
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

from . import auth, config, jobs, kuota, waktu
from .auth import wajib_login
from .db import init_db
from .routes_chat import router as router_chat
from .routes_notulen import router as router_notulen
from .routes_rapat import router as router_rapat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.AUTH_AKTIF:
        auth.kunci_rahasia()  # produksi tanpa SECRET_KEY → gagal start dengan pesan jelas
    init_db()
    if not config.AUTH_AKTIF:
        if config.PRODUKSI:
            log.warning(PERINGATAN_TANPA_LOGIN)
        else:
            log.info("Login tidak aktif (AUTH_AKTIF=false): semua halaman terbuka tanpa halaman Masuk.")
    elif auth.jumlah_pengguna() == 0:
        log.warning("Belum ada akun login. Buat dulu: python -m app.akun tambah <username>")
    jobs.mulai_worker()
    if config.PEMANASAN_EMBEDDING:
        from . import indeks

        threading.Thread(target=indeks.pemanasan, name="pemanasan-indeks", daemon=True).start()
    yield


PERINGATAN_TANPA_LOGIN = """
================================================================================
PERINGATAN: APP_MODE=produksi tetapi AUTH_AKTIF=false (LOGIN MATI).
Tanpa login, siapa pun yang bisa membuka aplikasi ini bisa melihat dan mengubah
semua rekaman, transkrip, dan notulen.
Pengaman: hanya permintaan LANGSUNG dari komputer ini (127.0.0.1) yang dilayani.
Akses dari jaringan lain, Cloudflare Tunnel, atau reverse proxy ditolak (403).
Untuk dibuka dari luar: isi AUTH_AKTIF=true dan SECRET_KEY di .env (lihat DEPLOY.md).
================================================================================"""

PESAN_HANYA_LOKAL = ("Login tidak aktif (AUTH_AKTIF=false), jadi aplikasi ini hanya bisa dibuka langsung dari "
                     "komputer server (127.0.0.1). Aktifkan login (AUTH_AKTIF=true) untuk akses dari luar.")
# Header yang ditambahkan proxy/tunnel (Caddy, Nginx, cloudflared). Permintaan yang membawanya datang dari luar
# walaupun koneksinya dari 127.0.0.1, jadi ditolak. Header palsu dari klien hanya membuat permintaan DITOLAK.
HEADER_PROXY = {b"x-forwarded-for", b"x-forwarded-host", b"x-real-ip", b"forwarded", b"true-client-ip",
                b"cf-connecting-ip", b"cf-ray"}


def dari_loopback(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False  # mis. "testclient" atau kosong
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback


class HanyaLokal:
    """Produksi + AUTH_AKTIF=false: tolak (403) semua permintaan yang tidak langsung dari 127.0.0.1 / ::1."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        host = (scope.get("client") or ("", 0))[0]
        lewat_proxy = any(k in HEADER_PROXY for k, _ in scope.get("headers", []))
        if dari_loopback(host) and not lewat_proxy:
            return await self.app(scope, receive, send)
        log.warning("Ditolak (AUTH_AKTIF=false, bukan akses langsung dari 127.0.0.1): %s %s dari %s%s",
                    scope.get("method", "WS"), scope.get("path", ""), host or "?", " lewat proxy" if lewat_proxy else "")
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        await JSONResponse({"detail": PESAN_HANYA_LOKAL}, status_code=403)(scope, receive, send)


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
    if produksi and not config.AUTH_AKTIF:
        app.add_middleware(HanyaLokal)  # ditambahkan terakhir = lapisan terluar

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
            "auth_aktif": config.AUTH_AKTIF,
            "whisper_model": config.WHISPER_MODEL,
            "whisper_device": config.WHISPER_DEVICE,
            "zona_waktu": waktu.NAMA_ZONA,
        }

    @app.get("/api/penggunaan-llm", dependencies=[Depends(wajib_login)])
    def penggunaan_llm(tanggal: str = ""):
        """Pemakaian token LLM aplikasi ini per hari (bawaan: hari ini), batas harian aplikasi bila diatur,
        dan batas harian penyedia (Groq TPD) sebagai keterangan. Hari dihitung menurut Asia/Jakarta."""
        if tanggal and not waktu.tanggal_valid(tanggal):
            raise HTTPException(400, "Parameter tanggal harus berformat YYYY-MM-DD")
        return {"provider": config.LLM_PROVIDER, **kuota.ringkasan(tanggal or None),
                "batas_penyedia": kuota.batas_penyedia()}

    if produksi:
        pasang_frontend(app, config.FRONTEND_DIST)
    return app


app = buat_app()
