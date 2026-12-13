"""Zona waktu aplikasi: tanggal "hari ini" dan jam yang dibaca manusia selalu menurut Asia/Jakarta (WIB).

Jam server tidak dipakai. Server Docker/VPS biasanya berjalan dalam UTC, dan antara pukul 00.00 dan
07.00 WIB tanggal UTC masih tanggal kemarin.

Waktu kejadian (dibuat_pada, disetujui_pada, sesi login) tetap disimpan dalam UTC. Zona ini hanya
dipakai untuk menentukan tanggal kalender (tanggal bawaan unggah, hari pada batas token harian) dan
untuk menampilkan jam (ekspor notulen).

Frontend memakai zona yang sama (frontend/src/waktu.js). tests/test_waktu.py memastikan keduanya sama.
"""
import re
from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

NAMA_ZONA = "Asia/Jakarta"


def _muat_zona() -> tzinfo:
    try:
        return ZoneInfo(NAMA_ZONA)
    except ZoneInfoNotFoundError:  # Windows tanpa paket tzdata
        # Asia/Jakarta tetap UTC+7 tanpa jam musim panas sejak 1964
        return timezone(timedelta(hours=7), "WIB")


ZONA = _muat_zona()


def _sekarang_utc() -> datetime:
    """Jam sekarang dalam UTC. Fungsi terpisah supaya test bisa membekukan waktu."""
    return datetime.now(timezone.utc)


def ke_lokal(dt: datetime) -> datetime:
    """Ubah waktu ke Asia/Jakarta. Waktu tanpa zona dianggap UTC, karena begitulah SQLite menyimpannya."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZONA)


def sekarang() -> datetime:
    return ke_lokal(_sekarang_utc())


def hari_ini() -> str:
    """Tanggal hari ini di Asia/Jakarta, format YYYY-MM-DD."""
    return sekarang().date().isoformat()


def tanggal_valid(teks: str) -> bool:
    """True bila teks berformat YYYY-MM-DD dan tanggal itu ada di kalender (2026-02-30 tidak)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", teks or ""):
        return False
    try:
        date.fromisoformat(teks)
    except ValueError:
        return False
    return True
