"""Login untuk skrip uji UI (Fase 6b: semua endpoint data wajib login).

Akun dibaca dari variabel lingkungan E2E_USER dan E2E_SANDI (akun dibuat dengan `python -m app.akun tambah`).
"""
import http.cookiejar
import json
import os
import urllib.request
from functools import lru_cache

NAMA_COOKIE = "notulen_sesi"


@lru_cache(maxsize=None)
def token(url: str) -> str:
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
    req = urllib.request.Request(f"{url}/api{path}", headers={"Cookie": f"{NAMA_COOKIE}={token(url)}"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def masuk_halaman(page, url: str) -> None:
    page.context.add_cookies([{"name": NAMA_COOKIE, "value": token(url), "url": url, "httpOnly": True,
                               "sameSite": "Lax"}])
