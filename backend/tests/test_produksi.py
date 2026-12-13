"""Mode produksi Fase 6b: frontend hasil build dilayani FastAPI di satu port. Frontend dummy."""
import pytest
from fastapi.testclient import TestClient

from app import auth, config
from app.main import buat_app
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
