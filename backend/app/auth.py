"""Login (Fase 6b): username + sandi ber-hash, sesi di database, cookie HttpOnly.

- Sandi di-hash dengan scrypt (hashlib bawaan Python, tanpa dependensi baru) + garam acak per akun.
- Cookie hanya berisi token acak 256-bit. Database menyimpan HMAC-SHA256(SECRET_KEY, token), jadi isi
  database saja tidak cukup untuk memakai sesi. Mengganti SECRET_KEY = semua sesi berakhir.
- Cookie: HttpOnly (tidak terbaca JavaScript), SameSite=Lax (tidak ikut permintaan POST dari situs lain),
  Secure di produksi (hanya lewat HTTPS).
- `wajib_login` dipasang di semua router data dan audio; tests/test_auth.py memeriksa bahwa SEMUA
  endpoint /api selain daftar publik di bawah menolak permintaan tanpa login.
- Akun dibuat lewat CLI: `python -m app.akun tambah <username>` (tidak ada pendaftaran lewat web).
- Login opsional: AUTH_AKTIF=false (bawaan, dev/uji di laptop) membuat `wajib_login` selalu lolos. Kode login
  tetap utuh; di produksi + AUTH_AKTIF=false hanya akses langsung dari 127.0.0.1 yang dilayani (main.HanyaLokal).
"""
import base64
import hashlib
import hmac
import logging
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session, delete, select

from . import config
from .db import Pengguna, Sesi, engine, sebagai_utc

log = logging.getLogger(__name__)

NAMA_COOKIE = "notulen_sesi"
# Endpoint /api yang boleh diakses tanpa login
ENDPOINT_PUBLIK = {"/api/health", "/api/auth/masuk", "/api/auth/keluar", "/api/auth/saya"}

# scrypt: n=2^14, r=8 → ±16 MB memori dan ±50 ms per hash (rekomendasi OWASP untuk scrypt)
SCRYPT_N, SCRYPT_R, SCRYPT_P, SCRYPT_PANJANG = 2 ** 14, 8, 1, 32
POLA_USERNAME = re.compile(r"^[a-z0-9._-]{3,32}$")
MIN_PANJANG_SANDI = 8

# Pembatas tebakan sandi: MAKS_GAGAL kali gagal per username dalam JENDELA_GAGAL detik → ditolak sementara.
# Per username, bukan per IP: di balik Cloudflare Tunnel/proxy semua permintaan datang dari 127.0.0.1.
MAKS_GAGAL, JENDELA_GAGAL = 5, 300


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_sandi(sandi: str) -> str:
    garam = secrets.token_bytes(16)
    h = hashlib.scrypt(sandi.encode("utf-8"), salt=garam, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                       dklen=SCRYPT_PANJANG)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(garam)}${_b64(h)}"


def cek_sandi(sandi: str, tersimpan: str) -> bool:
    try:
        alg, n, r, p, garam, h = tersimpan.split("$")
        if alg != "scrypt":
            return False
        target = _unb64(h)
        hitung = hashlib.scrypt(sandi.encode("utf-8"), salt=_unb64(garam), n=int(n), r=int(r), p=int(p),
                                dklen=len(target))
        return hmac.compare_digest(hitung, target)
    except (ValueError, TypeError):
        return False


@lru_cache(maxsize=1)
def _hash_tiruan() -> str:
    """Dipakai untuk username yang tidak ada, agar lama prosesnya sama (tidak membocorkan username)."""
    return hash_sandi(secrets.token_urlsafe(16))


def cek_username(username: str) -> str:
    u = (username or "").strip().lower()
    if not POLA_USERNAME.match(u):
        raise ValueError("Username harus 3-32 karakter: huruf, angka, titik, garis bawah, atau tanda minus.")
    return u


def cek_sandi_baru(sandi: str) -> None:
    if len(sandi or "") < MIN_PANJANG_SANDI:
        raise ValueError(f"Sandi minimal {MIN_PANJANG_SANDI} karakter.")


# ---------- Kunci rahasia ----------
@lru_cache(maxsize=1)
def kunci_rahasia() -> bytes:
    """SECRET_KEY dari .env. Di mode dev boleh kosong: dibuat sekali lalu disimpan di DATA_DIR/.secret_key."""
    if config.SECRET_KEY:
        if config.PRODUKSI and len(config.SECRET_KEY) < 32:
            raise RuntimeError("SECRET_KEY terlalu pendek untuk produksi (minimal 32 karakter). Buat dengan: "
                               "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
        return config.SECRET_KEY.encode("utf-8")
    if config.PRODUKSI:
        raise RuntimeError("SECRET_KEY wajib diisi di .env untuk APP_MODE=produksi. Buat dengan: "
                           "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
    path = config.DATA_DIR / ".secret_key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        log.warning("SECRET_KEY kosong: kunci sesi dev dibuat di %s. Untuk produksi, isi SECRET_KEY di .env.", path)
    return path.read_text(encoding="utf-8").strip().encode("utf-8")


def _hash_token(token: str) -> str:
    return hmac.new(kunci_rahasia(), token.encode("utf-8"), hashlib.sha256).hexdigest()


# ---------- Sesi ----------
def _sekarang() -> datetime:
    return datetime.now(timezone.utc)


def buat_sesi(session: Session, pengguna: Pengguna) -> str:
    token = secrets.token_urlsafe(32)
    sekarang = _sekarang()
    session.add(Sesi(token_hash=_hash_token(token), pengguna_id=pengguna.id, dibuat_pada=sekarang,
                     kedaluwarsa_pada=sekarang + timedelta(days=config.SESI_HARI)))
    # Bersihkan sesi lama yang sudah kedaluwarsa (kolom datetime SQLModel menyimpan UTC)
    session.exec(delete(Sesi).where(Sesi.kedaluwarsa_pada < sekarang))
    session.commit()
    return token


def hapus_sesi_pengguna(session: Session, pengguna_id: int) -> None:
    session.exec(delete(Sesi).where(Sesi.pengguna_id == pengguna_id))
    session.commit()


def pengguna_dari_token(token: Optional[str]) -> Optional[Pengguna]:
    if not token or len(token) > 200:
        return None
    with Session(engine) as s:
        sesi = s.exec(select(Sesi).where(Sesi.token_hash == _hash_token(token))).first()
        if sesi is None or sebagai_utc(sesi.kedaluwarsa_pada) <= _sekarang():
            return None
        p = s.get(Pengguna, sesi.pengguna_id)
        return p if p is not None and p.aktif else None


def wajib_login(request: Request) -> Optional[Pengguna]:
    """Dependency untuk semua endpoint data dan audio. AUTH_AKTIF=false → selalu lolos (pengguna None)."""
    if not config.AUTH_AKTIF:
        request.state.pengguna = None
        return None
    p = pengguna_dari_token(request.cookies.get(NAMA_COOKIE))
    if p is None:
        raise HTTPException(401, "Silakan masuk terlebih dahulu.")
    request.state.pengguna = p
    return p


# ---------- Pembatas percobaan gagal ----------
_gagal: dict = {}
_kunci_gagal = threading.Lock()


def _sisa_blokir(username: str) -> float:
    """Detik sampai username boleh dicoba lagi (0 = boleh)."""
    with _kunci_gagal:
        batas = time.monotonic() - JENDELA_GAGAL
        daftar = [t for t in _gagal.get(username, []) if t > batas]
        _gagal[username] = daftar
        return daftar[0] + JENDELA_GAGAL - time.monotonic() if len(daftar) >= MAKS_GAGAL else 0.0


def _catat_gagal(username: str) -> None:
    with _kunci_gagal:
        sekarang = time.monotonic()
        if len(_gagal) > 10_000:  # banyak username acak: buang catatan yang sudah lewat jendela
            for u in [u for u, d in _gagal.items() if not d or d[-1] < sekarang - JENDELA_GAGAL]:
                del _gagal[u]
        _gagal.setdefault(username, []).append(sekarang)


def reset_pembatas() -> None:
    with _kunci_gagal:
        _gagal.clear()


# ---------- Endpoint ----------
router = APIRouter(prefix="/api/auth", tags=["auth"])


class Masuk(BaseModel):
    username: str
    sandi: str


def _pasang_cookie(response: Response, token: str) -> None:
    response.set_cookie(NAMA_COOKIE, token, max_age=int(config.SESI_HARI * 86400), path="/",
                        httponly=True, secure=config.COOKIE_SECURE, samesite="lax")


@router.post("/masuk")
def masuk(data: Masuk, response: Response):
    username = (data.username or "").strip().lower()[:64]
    tunggu = _sisa_blokir(username)
    if tunggu > 0:
        raise HTTPException(429, f"Terlalu banyak percobaan gagal. Coba lagi dalam ±{max(1, round(tunggu / 60))} menit.")
    with Session(engine) as s:
        p = s.exec(select(Pengguna).where(Pengguna.username == username)).first()
        cocok = cek_sandi(data.sandi or "", p.hash_sandi if p else _hash_tiruan())
        if p is None or not cocok or not p.aktif:
            _catat_gagal(username)
            log.warning("Login gagal untuk username '%s'", username)
            raise HTTPException(401, "Username atau sandi salah.")
        token = buat_sesi(s, p)
        _pasang_cookie(response, token)
        return {"username": p.username, "auth_aktif": True}


@router.post("/keluar")
def keluar(request: Request, response: Response):
    token = request.cookies.get(NAMA_COOKIE)
    if token:
        with Session(engine) as s:
            s.exec(delete(Sesi).where(Sesi.token_hash == _hash_token(token)))
            s.commit()
    response.delete_cookie(NAMA_COOKIE, path="/", httponly=True, secure=config.COOKIE_SECURE, samesite="lax")
    return {"ok": True}


@router.get("/saya")
def saya(request: Request):
    if not config.AUTH_AKTIF:
        return {"username": None, "auth_aktif": False}  # frontend: tanpa halaman Masuk dan tombol Keluar
    p = pengguna_dari_token(request.cookies.get(NAMA_COOKIE))
    if p is None:
        raise HTTPException(401, "Belum masuk.")
    return {"username": p.username, "auth_aktif": True}


def jumlah_pengguna() -> int:
    with Session(engine) as s:
        return len(s.exec(select(Pengguna.id)).all())
