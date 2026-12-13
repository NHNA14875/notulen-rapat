"""Mode produksi Fase 6b: frontend hasil build dilayani FastAPI di satu port, dan pengaman
produksi + AUTH_AKTIF=false (hanya 127.0.0.1). Frontend dummy."""
import logging

import pytest
from fastapi.testclient import TestClient

from app import auth, config
from app.main import PESAN_HANYA_LOKAL, buat_app, dari_loopback
from tests.bantuan import SANDI_DUMMY, USERNAME_DUMMY, pastikan_akun


@pytest.fixture
def dist(tmp_path):
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><title>dummy index</title><div id=root></div>", "utf-8")
    (d / "assets" / "app-abc123.js").write_text("console.log('dummy')", "utf-8")
    (d / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", "utf-8")
    (tmp_path / "rahasia.txt").write_text("JANGAN TERBACA", "utf-8")  # di luar dist
    return d


@pytest.fixture
def produksi(monkeypatch, dist):
    monkeypatch.setattr(config, "PRODUKSI", True)
    monkeypatch.setattr(config, "FRONTEND_DIST", dist)
    monkeypatch.setattr(config, "SECRET_KEY", "kunci-dummy-produksi-" + "x" * 32)
    monkeypatch.setattr(config, "COOKIE_SECURE", True)
    monkeypatch.setattr(config, "CORS_ORIGINS", [])
    monkeypatch.setattr(config, "AUTH_AKTIF", True)
    auth.kunci_rahasia.cache_clear()
    auth.reset_pembatas()
    yield
    auth.kunci_rahasia.cache_clear()


def _klien(**kw):
    return TestClient(buat_app(), base_url="https://notulen.dummy", **kw)


def test_frontend_dan_api_di_satu_port(produksi):
    with _klien() as c:
        r = c.get("/")
        assert r.status_code == 200 and "dummy index" in r.text
        # Routing React: path apa pun selain /api → index.html, tidak di-cache
        r = c.get("/rapat/5")
        assert "dummy index" in r.text and r.headers["cache-control"] == "no-cache"
        assert c.get("/assets/app-abc123.js").text == "console.log('dummy')"
        assert c.get("/favicon.svg").headers["content-type"].startswith("image/svg")
        # API yang tidak ada tetap 404 JSON, bukan index.html
        r = c.get("/api/tidak-ada")
        assert r.status_code == 404 and r.json()["detail"] == "Endpoint tidak ditemukan"
        assert c.get("/api/rapat").status_code == 401
        assert c.get("/api/health").json()["mode"] == "produksi"


def test_tidak_bisa_membaca_file_di_luar_dist(produksi):
    with _klien() as c:
        for path in ("/../rahasia.txt", "/%2e%2e/rahasia.txt", "/assets/../../rahasia.txt", "/..%2frahasia.txt"):
            r = c.get(path)
            assert "JANGAN TERBACA" not in r.text, path


def test_dokumentasi_api_tidak_dibuka_di_produksi(produksi):
    with _klien() as c:
        assert "dummy index" in c.get("/docs").text
        assert c.get("/openapi.json").headers["content-type"].startswith("text/html")


def test_cookie_secure_dan_header_keamanan(produksi):
    pastikan_akun()
    with _klien() as c:
        r = c.post("/api/auth/masuk", json={"username": USERNAME_DUMMY, "sandi": SANDI_DUMMY})
        assert r.status_code == 200
        assert "Secure" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
        assert c.get("/api/rapat").status_code == 200
        h = c.get("/").headers
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "same-origin"


def test_produksi_tanpa_build_frontend_gagal_jelas(produksi, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "FRONTEND_DIST", tmp_path / "tidak-ada")
    with pytest.raises(RuntimeError, match="npm run build"):
        buat_app()


def test_produksi_tanpa_secret_key_gagal_start(produksi, monkeypatch):
    monkeypatch.setattr(config, "SECRET_KEY", "")
    auth.kunci_rahasia.cache_clear()
    with pytest.raises(RuntimeError, match="SECRET_KEY wajib"):
        with _klien():
            pass


def test_cors_hanya_untuk_origin_yang_diizinkan(produksi, monkeypatch):
    monkeypatch.setattr(config, "CORS_ORIGINS", ["https://app.dummy"])
    with _klien() as c:
        ok = c.options("/api/rapat", headers={"Origin": "https://app.dummy", "Access-Control-Request-Method": "GET"})
        assert ok.headers["access-control-allow-origin"] == "https://app.dummy"
        assert ok.headers["access-control-allow-credentials"] == "true"
        asing = c.options("/api/rapat", headers={"Origin": "https://jahat.dummy",
                                                  "Access-Control-Request-Method": "GET"})
        assert "access-control-allow-origin" not in asing.headers


# ---------- Produksi + AUTH_AKTIF=false: hanya 127.0.0.1 ----------
@pytest.fixture
def produksi_tanpa_login(produksi, monkeypatch):
    monkeypatch.setattr(config, "AUTH_AKTIF", False)
    monkeypatch.setattr(config, "SECRET_KEY", "")  # tidak dibutuhkan bila login mati
    auth.kunci_rahasia.cache_clear()


def test_produksi_tanpa_login_terbuka_dari_127_0_0_1_dan_ada_peringatan(produksi_tanpa_login, caplog):
    with caplog.at_level(logging.WARNING, logger="app.main"):
        with _klien(client=("127.0.0.1", 50123)) as c:
            assert "dummy index" in c.get("/rapat/3").text
            assert c.get("/api/rapat").status_code == 200
            assert c.get("/api/auth/saya").json() == {"username": None, "auth_aktif": False}
    peringatan = " ".join(r.getMessage() for r in caplog.records)
    assert "AUTH_AKTIF=false (LOGIN MATI)" in peringatan and "127.0.0.1" in peringatan


def test_produksi_tanpa_login_menolak_akses_dari_luar(produksi_tanpa_login):
    with _klien(client=("203.0.113.7", 40000)) as c:  # IP dokumentasi (dummy)
        for path in ("/", "/rapat/3", "/api/rapat", "/api/rapat/1/audio", "/api/health", "/assets/app-abc123.js"):
            r = c.get(path)
            assert r.status_code == 403, path
            assert r.json()["detail"] == PESAN_HANYA_LOKAL
        assert c.post("/api/rapat", json={}).status_code == 403


def test_produksi_tanpa_login_menolak_lewat_proxy_atau_tunnel(produksi_tanpa_login):
    """Cloudflare Tunnel / Caddy terhubung dari 127.0.0.1, tetapi menambahkan header proxy."""
    with _klien(client=("127.0.0.1", 50124)) as c:
        for header in ({"X-Forwarded-For": "198.51.100.9"}, {"CF-Connecting-IP": "198.51.100.9"},
                       {"Cf-Ray": "abc-SIN"}, {"Forwarded": "for=198.51.100.9"}, {"X-Real-IP": "198.51.100.9"},
                       {"X-Forwarded-For": "127.0.0.1"}):
            assert c.get("/api/rapat", headers=header).status_code == 403, header


def test_alamat_loopback():
    for host in ("127.0.0.1", "127.0.0.2", "::1", "::ffff:127.0.0.1"):
        assert dari_loopback(host), host
    for host in ("", "testclient", "192.168.1.5", "10.0.0.1", "172.17.0.1", "::ffff:192.168.1.5", "fe80::1"):
        assert not dari_loopback(host), host


def test_produksi_dengan_login_tidak_dibatasi_ip(produksi):
    with _klien(client=("203.0.113.7", 40000)) as c:
        assert c.get("/api/rapat").status_code == 401  # wajib login, bukan 403
        assert "dummy index" in c.get("/").text


def test_dev_tanpa_login_tidak_dibatasi_ip(monkeypatch):
    monkeypatch.setattr(config, "PRODUKSI", False)
    monkeypatch.setattr(config, "AUTH_AKTIF", False)
    with TestClient(buat_app(), client=("192.168.1.20", 40000)) as c:
        assert c.get("/api/rapat").status_code == 200
