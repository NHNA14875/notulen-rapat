"""Login Fase 6b: hash sandi, sesi cookie, semua endpoint data/audio wajib login (AUTH_AKTIF=true),
dan login opsional (AUTH_AKTIF=false). Akun dummy."""
import io
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import akun, auth, config
from app.db import Pengguna, Sesi, engine
from app.main import app
from tests.bantuan import SANDI_DUMMY, USERNAME_DUMMY, masuk, pastikan_akun


@pytest.fixture(autouse=True)
def login_aktif(monkeypatch):
    """Test di file ini memeriksa login, jadi AUTH_AKTIF=true (bawaan aplikasi false)."""
    monkeypatch.setattr(config, "AUTH_AKTIF", True)


@pytest.fixture(autouse=True)
def pembatas_bersih():
    auth.reset_pembatas()
    yield
    auth.reset_pembatas()


@pytest.fixture
def klien():
    with TestClient(app) as c:
        yield c


# ---------- Hash sandi ----------
def test_hash_sandi_scrypt_bergaram_dan_bisa_diverifikasi():
    h1, h2 = auth.hash_sandi("rahasia-dummy-1"), auth.hash_sandi("rahasia-dummy-1")
    assert h1.startswith("scrypt$16384$8$1$") and h1 != h2  # garam berbeda
    assert "rahasia-dummy-1" not in h1
    assert auth.cek_sandi("rahasia-dummy-1", h1) and auth.cek_sandi("rahasia-dummy-1", h2)
    assert not auth.cek_sandi("rahasia-dummy-2", h1)
    assert not auth.cek_sandi("rahasia-dummy-1", "rusak") and not auth.cek_sandi("x", "md5$a$b$c$d$e")


# ---------- Semua endpoint wajib login ----------
def _semua_endpoint_api():
    """Dari skema OpenAPI (memuat semua router yang di-include), kecuali endpoint publik."""
    for path, metode_metode in app.openapi()["paths"].items():
        if path.startswith("/api") and path not in auth.ENDPOINT_PUBLIK:
            for metode in metode_metode:
                yield metode.upper(), re.sub(r"\{[^}]+\}", "1", path)


def test_semua_endpoint_data_dan_audio_menolak_tanpa_login(klien):
    daftar = list(_semua_endpoint_api())
    assert len(daftar) >= 20  # rapat, audio, transkrip, notulen, ekspor, chat, penggunaan
    assert ("GET", "/api/rapat/1/audio") in daftar and ("GET", "/api/rapat/1/notulen/ekspor") in daftar
    for metode, path in daftar:
        r = klien.request(metode, path, json={})
        assert r.status_code == 401, (metode, path, r.status_code)
        assert r.json()["detail"] == "Silakan masuk terlebih dahulu."


def test_endpoint_publik_tetap_terbuka(klien):
    assert klien.get("/api/health").json()["status"] == "ok"
    assert klien.get("/api/auth/saya").status_code == 401
    assert klien.post("/api/auth/keluar").status_code == 200


# ---------- Alur masuk / keluar ----------
def test_masuk_set_cookie_httponly_lalu_keluar(klien):
    pastikan_akun()
    assert klien.post("/api/auth/masuk", json={"username": USERNAME_DUMMY, "sandi": "salah-sandi"}).status_code == 401
    r = klien.post("/api/auth/masuk", json={"username": " Penguji.Dummy ", "sandi": SANDI_DUMMY})
    assert r.status_code == 200 and r.json() == {"username": USERNAME_DUMMY, "auth_aktif": True}
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{auth.NAMA_COOKIE}=")
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower() and "Path=/" in cookie
    assert "Secure" not in cookie  # mode dev (http://localhost)
    token = klien.cookies.get(auth.NAMA_COOKIE)

    # Database hanya menyimpan HMAC token, bukan token aslinya
    with Session(engine) as s:
        semua = [x.token_hash for x in s.exec(select(Sesi)).all()]
    assert token not in semua and auth._hash_token(token) in semua

    assert klien.get("/api/auth/saya").json() == {"username": USERNAME_DUMMY, "auth_aktif": True}
    assert klien.get("/api/rapat").status_code == 200
    assert klien.post("/api/auth/keluar").status_code == 200
    assert klien.get("/api/rapat").status_code == 401
    # Token lama tidak bisa dipakai lagi setelah keluar
    klien.cookies.set(auth.NAMA_COOKIE, token)
    assert klien.get("/api/rapat").status_code == 401


def test_username_tidak_ada_dan_sandi_salah_pesannya_sama(klien):
    pastikan_akun()
    a = klien.post("/api/auth/masuk", json={"username": "tidak.ada", "sandi": "apa-saja-123"})
    b = klien.post("/api/auth/masuk", json={"username": USERNAME_DUMMY, "sandi": "apa-saja-123"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_sesi_kedaluwarsa_ditolak(klien):
    masuk(klien)
    token = klien.cookies.get(auth.NAMA_COOKIE)
    with Session(engine) as s:
        sesi = s.exec(select(Sesi).where(Sesi.token_hash == auth._hash_token(token))).one()
        sesi.kedaluwarsa_pada = datetime.now(timezone.utc) - timedelta(minutes=1)
        s.add(sesi)
        s.commit()
    assert klien.get("/api/rapat").status_code == 401


def test_cookie_palsu_ditolak(klien):
    klien.cookies.set(auth.NAMA_COOKIE, "token-karangan-dummy")
    assert klien.get("/api/rapat").status_code == 401


def test_tebakan_sandi_dibatasi_per_username(klien):
    pastikan_akun()
    for _ in range(auth.MAKS_GAGAL):
        assert klien.post("/api/auth/masuk", json={"username": USERNAME_DUMMY, "sandi": "tebakan"}).status_code == 401
    r = klien.post("/api/auth/masuk", json={"username": USERNAME_DUMMY, "sandi": SANDI_DUMMY})
    assert r.status_code == 429 and "Terlalu banyak percobaan" in r.json()["detail"]
    # Username lain tidak ikut terblokir
    pastikan_akun("penguji.lain", SANDI_DUMMY)
    assert klien.post("/api/auth/masuk", json={"username": "penguji.lain", "sandi": SANDI_DUMMY}).status_code == 200


def test_akun_nonaktif_tidak_bisa_masuk(klien):
    pastikan_akun("penguji.nonaktif", SANDI_DUMMY)
    with Session(engine) as s:
        p = s.exec(select(Pengguna).where(Pengguna.username == "penguji.nonaktif")).one()
        p.aktif = False
        s.add(p)
        s.commit()
    assert klien.post("/api/auth/masuk", json={"username": "penguji.nonaktif", "sandi": SANDI_DUMMY}).status_code == 401


# ---------- CLI akun ----------
def test_cli_akun_tambah_ganti_sandi_hapus(klien, monkeypatch, capsys):
    def jalankan(*argv, stdin=""):
        monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
        return akun.main(list(argv))

    assert jalankan("tambah", "Dummy.CLI", "--sandi-stdin", stdin="sandi-cli-123\n") == 0
    assert jalankan("tambah", "dummy.cli", "--sandi-stdin", stdin="sandi-cli-123\n") == 1  # sudah ada
    assert jalankan("tambah", "x", "--sandi-stdin", stdin="sandi-cli-123\n") == 1  # username terlalu pendek
    assert jalankan("tambah", "dummy.pendek", "--sandi-stdin", stdin="pendek\n") == 1  # sandi < 8
    assert "dummy.cli" in (jalankan("daftar") == 0 and capsys.readouterr().out)

    masuk(klien, "dummy.cli", "sandi-cli-123")
    assert klien.get("/api/rapat").status_code == 200
    assert jalankan("ganti-sandi", "dummy.cli", "--sandi-stdin", stdin="sandi-baru-456\n") == 0
    assert klien.get("/api/rapat").status_code == 401  # semua sesi lama berakhir
    assert klien.post("/api/auth/masuk", json={"username": "dummy.cli", "sandi": "sandi-cli-123"}).status_code == 401
    masuk(klien, "dummy.cli", "sandi-baru-456")
    assert jalankan("hapus", "dummy.cli") == 0
    assert klien.get("/api/rapat").status_code == 401
    assert jalankan("hapus", "dummy.cli") == 1


# ---------- Kunci rahasia ----------
@pytest.fixture
def kunci_bersih():
    auth.kunci_rahasia.cache_clear()
    yield
    auth.kunci_rahasia.cache_clear()


def test_kunci_rahasia_wajib_di_produksi(monkeypatch, kunci_bersih):
    monkeypatch.setattr(config, "PRODUKSI", True)
    monkeypatch.setattr(config, "SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY wajib"):
        auth.kunci_rahasia()
    monkeypatch.setattr(config, "SECRET_KEY", "terlalu-pendek")
    with pytest.raises(RuntimeError, match="terlalu pendek"):
        auth.kunci_rahasia()
    monkeypatch.setattr(config, "SECRET_KEY", "k" * 48)
    assert auth.kunci_rahasia() == b"k" * 48


def test_kunci_dev_dibuat_sekali_di_data_dir(monkeypatch, kunci_bersih):
    monkeypatch.setattr(config, "PRODUKSI", False)
    monkeypatch.setattr(config, "SECRET_KEY", "")
    k1 = auth.kunci_rahasia()
    auth.kunci_rahasia.cache_clear()
    assert auth.kunci_rahasia() == k1 and len(k1) >= 48
    assert (config.DATA_DIR / ".secret_key").exists()


# ---------- Login opsional: AUTH_AKTIF=false ----------
def test_login_mati_semua_endpoint_terbuka_tanpa_cookie(klien, monkeypatch):
    monkeypatch.setattr(config, "AUTH_AKTIF", False)
    for metode, path in _semua_endpoint_api():
        r = klien.request(metode, path, json={})
        assert r.status_code != 401, (metode, path, r.text)
    assert klien.get("/api/rapat").status_code == 200


def test_login_mati_frontend_tahu_tanpa_halaman_masuk(klien, monkeypatch):
    monkeypatch.setattr(config, "AUTH_AKTIF", False)
    assert klien.get("/api/auth/saya").json() == {"username": None, "auth_aktif": False}
    assert klien.get("/api/health").json()["auth_aktif"] is False
    monkeypatch.setattr(config, "AUTH_AKTIF", True)
    assert klien.get("/api/auth/saya").status_code == 401
    masuk(klien)
    assert klien.get("/api/auth/saya").json() == {"username": USERNAME_DUMMY, "auth_aktif": True}


def test_bawaan_auth_aktif_false(monkeypatch):
    monkeypatch.delenv("AUTH_AKTIF", raising=False)
    assert config._bool("AUTH_AKTIF", False) is False
    monkeypatch.setenv("AUTH_AKTIF", "true")
    assert config._bool("AUTH_AKTIF", False) is True
