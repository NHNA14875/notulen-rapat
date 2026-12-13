"""Login untuk skrip uji UI bila server memakai AUTH_AKTIF=true (Fase 6b).

Akun dibaca dari variabel lingkungan E2E_USER dan E2E_SANDI (akun dibuat dengan `python -m app.akun tambah`).
Bila server AUTH_AKTIF=false (bawaan dev), login dilewati.
"""
import http.cookiejar
import json
import os
import urllib.error
import urllib.request
from functools import lru_cache

NAMA_COOKIE = "notulen_sesi"


@lru_cache(maxsize=None)
def login_aktif(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/auth/saya") as r:
            return json.load(r).get("auth_aktif", True) is not False
    except urllib.error.HTTPError:  # 401 = login aktif dan belum masuk
        return True


@lru_cache(maxsize=None)
def token(url: str):
    if not login_aktif(url):
        return None
    user, sandi = os.environ.get("E2E_USER", ""), os.environ.get("E2E_SANDI", "")
    if not user or not sandi:
        raise SystemExit("Isi E2E_USER dan E2E_SANDI (akun dari: python -m app.akun tambah <username>).")
    jar = http.cookiejar.CookieJar()
    pembuka = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    req = urllib.request.Request(f"{url}/api/auth/masuk", data=json.dumps({"username": user, "sandi": sandi}).encode(),
                                 headers={"Content-Type": "application/json"})
    pembuka.open(req)
    return next(c.value for c in jar if c.name == NAMA_COOKIE)


def api(url: str, path: str):
    t = token(url)
    req = urllib.request.Request(f"{url}/api{path}", headers={"Cookie": f"{NAMA_COOKIE}={t}"} if t else {})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def masuk_halaman(page, url: str) -> None:
    if token(url) is None:
        return
    page.context.add_cookies([{"name": NAMA_COOKIE, "value": token(url), "url": url, "httpOnly": True,
                               "sameSite": "Lax"}])
