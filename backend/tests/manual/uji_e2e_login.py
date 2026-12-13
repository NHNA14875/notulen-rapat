r"""Uji ujung ke ujung Fase 6b lewat browser (Edge headless, Playwright): mode produksi dengan login
(AUTH_AKTIF=true) lalu tanpa login (AUTH_AKTIF=false, hanya 127.0.0.1). TANPA kuota LLM.

Skrip ini sendiri yang menyiapkan semuanya:
- DATA_DIR sementara berisi SALINAN rapat dummy yang sudah selesai (rapat, segmen, notulen, audio) dari data/.
  Tidak ada unggahan dan tidak ada tombol yang memanggil LLM (susun ulang / chat), jadi tidak memakai token.
- Akun dummy dibuat lewat `python -m app.akun` dan server produksi dijalankan di port terpisah (bawaan 8011).
Butuh `npm run build` di frontend terlebih dulu.

    cd backend
    .\.venv\Scripts\python.exe -m tests.manual.uji_e2e_login [folder_tangkapan_layar (bawaan data/uji_e2e_login)] [id_rapat_dummy]
"""
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

BACKEND = Path(__file__).resolve().parents[2]
DATA_ASLI = BACKEND.parent / "data"
PORT = int(os.environ.get("PORT_UJI", "8011"))
BASE = f"http://localhost:{PORT}"
USER, SANDI = "e2e.dummy", "sandi-e2e-" + secrets.token_hex(4)
hasil = []


def cek(nama, ok, info=""):
    hasil.append((nama, bool(ok)))
    print(("LULUS " if ok else "GAGAL ") + nama + (f" — {info}" if info else ""), flush=True)


def siapkan_data(tmp: Path, rapat_id: int, env: dict) -> str:
    asli = sqlite3.connect(DATA_ASLI / "notulen.db")
    judul, wav, mp3 = asli.execute("select judul, path_wav, path_audio_asli from rapat where id=?",
                                   (rapat_id,)).fetchone()
    if not judul.lower().startswith("dummy"):
        raise SystemExit(f"Rapat {rapat_id} bukan rapat dummy ('{judul}'). Uji ini hanya memakai data dummy.")
    asli.close()
    subprocess.run([sys.executable, "-c", "from app.db import init_db; init_db()"], cwd=BACKEND, env=env, check=True)
    db = sqlite3.connect(tmp / "notulen.db")
    db.execute("attach database ? as asli", (str(DATA_ASLI / "notulen.db"),))
    for tabel, kolom_id in (("rapat", "id"), ("segmen", "rapat_id"), ("notulen", "rapat_id")):
        # Salin per nama kolom: urutan kolom DB lama bisa berbeda karena migrasi ALTER TABLE
        kolom = ", ".join(f'"{k[1]}"' for k in db.execute(f"pragma main.table_info({tabel})"))
        db.execute(f"insert into main.{tabel} ({kolom}) select {kolom} from asli.{tabel} where {kolom_id}=?",
                   (rapat_id,))
    db.execute("update rapat set diindeks=0 where id=?", (rapat_id,))  # chatbot tidak dipakai di uji ini
    db.commit()
    db.close()
    (tmp / "audio").mkdir(exist_ok=True)
    for nama in (wav, mp3):
        shutil.copy(DATA_ASLI / "audio" / nama, tmp / "audio" / nama)
    subprocess.run([sys.executable, "-m", "app.akun", "tambah", USER, "--sandi-stdin"], cwd=BACKEND, env=env,
                   input=SANDI + "\n", text=True, check=True, capture_output=True)
    return judul


def jalankan_mode(out: Path, rapat_id: int, auth_aktif: bool):
    """Satu server produksi dengan salinan data dummy baru; AUTH_AKTIF sesuai argumen."""
    tmp = Path(tempfile.mkdtemp(prefix="e2e_login_"))
    env = {**os.environ, "APP_MODE": "produksi", "DATA_DIR": str(tmp), "AUTH_AKTIF": str(auth_aktif).lower(),
           "SECRET_KEY": secrets.token_urlsafe(48) if auth_aktif else "",  # tanpa login, SECRET_KEY tidak wajib
           "PEMANASAN_EMBEDDING": "false", "PYTHONIOENCODING": "utf-8"}
    nama_log = out / ("server_login.log" if auth_aktif else "server_tanpa_login.log")
    server = None
    try:
        judul = siapkan_data(tmp, rapat_id, env)
        log = open(nama_log, "w", encoding="utf-8")
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                                   "--port", str(PORT)], cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            try:
                if httpx.get(f"{BASE}/api/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.5)
        else:
            raise SystemExit(f"Server produksi tidak menyala; lihat {nama_log}")
        if auth_aktif:
            jalankan_browser(out, rapat_id, judul)
        else:
            jalankan_browser_tanpa_login(out, rapat_id, judul)
    finally:
        if server:
            server.terminate()
            server.wait(timeout=20)
        shutil.rmtree(tmp, ignore_errors=True)
    if not auth_aktif:
        isi_log = nama_log.read_text(encoding="utf-8")
        cek("log start: peringatan jelas produksi tanpa login", "AUTH_AKTIF=false (LOGIN MATI)" in isi_log)
        cek("log: permintaan lewat proxy dicatat sebagai ditolak", "Ditolak (AUTH_AKTIF=false" in isi_log)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_ASLI / "uji_e2e_login"  # data/ tidak di-commit
    out.mkdir(parents=True, exist_ok=True)
    rapat_id = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    print("== Mode produksi, AUTH_AKTIF=true ==")
    jalankan_mode(out, rapat_id, auth_aktif=True)
    print("\n== Mode produksi, AUTH_AKTIF=false (hanya 127.0.0.1) ==")
    jalankan_mode(out, rapat_id, auth_aktif=False)
    lulus = sum(ok for _, ok in hasil)
    print(f"\nHASIL: {lulus}/{len(hasil)} cek lulus")
    sys.exit(0 if lulus == len(hasil) else 1)


def jalankan_browser(out: Path, rapat_id: int, judul: str):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, accept_downloads=True)
        page = ctx.new_page()
        galat = []
        page.on("pageerror", lambda e: galat.append(str(e)))

        # 1. Tanpa login: halaman Masuk, API & audio ditolak
        r = page.goto(f"{BASE}/rapat/{rapat_id}")
        cek("deep link /rapat/N dilayani index.html (satu port)", r.status == 200)
        cek("header keamanan di halaman", r.headers.get("x-frame-options") == "DENY"
            and r.headers.get("x-content-type-options") == "nosniff")
        expect(page.get_by_role("button", name="Masuk")).to_be_visible()
        cek("belum masuk → halaman Masuk", page.title().startswith("Masuk"))
        cek("API data tanpa login → 401", page.request.get(f"{BASE}/api/rapat").status == 401)
        cek("audio tanpa login → 401", page.request.get(f"{BASE}/api/rapat/{rapat_id}/audio").status == 401)
        cek("/docs tidak dibuka di produksi", "swagger" not in page.request.get(f"{BASE}/docs").text().lower())
        page.screenshot(path=out / "01_masuk.png")

        # 2. Sandi salah lalu benar
        page.get_by_label("Username").fill(USER)
        page.get_by_label("Sandi").fill("sandi-salah-123")
        page.get_by_role("button", name="Masuk").click()
        expect(page.get_by_role("alert")).to_have_text("Username atau sandi salah.")
        cek("sandi salah → pesan jelas, sandi dikosongkan", page.get_by_label("Sandi").input_value() == "")
        page.get_by_label("Sandi").fill(SANDI)
        page.get_by_role("button", name="Masuk").click()
        expect(page.get_by_role("button", name="Keluar")).to_be_visible(timeout=15000)
        cek("setelah masuk, halaman yang tadi dibuka langsung tampil", page.url.endswith(f"/rapat/{rapat_id}"))
        expect(page.get_by_role("heading", name="Notulen", exact=True)).to_be_visible(timeout=15000)
        cek("nama akun tampil di header", page.get_by_text(USER, exact=True).is_visible())

        kue = {c["name"]: c for c in ctx.cookies()}.get("notulen_sesi")
        cek("cookie sesi HttpOnly + SameSite=Lax + Secure", kue and kue["httpOnly"] and kue["sameSite"] == "Lax"
            and kue["secure"], str({k: kue[k] for k in ("httpOnly", "sameSite", "secure")} if kue else None))
        cek("cookie tidak terbaca JavaScript", "notulen_sesi" not in page.evaluate("document.cookie"))

        # 3. Audio dan ekspor memakai cookie yang sama
        tombol = page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True)) \
            .get_by_title("Putar rekaman dari menit ini")
        cek("notulen dummy tampil dengan tombol menit", tombol.count() > 0, f"{tombol.count()} tombol")
        if tombol.count():
            t = tombol.nth(min(2, tombol.count() - 1))
            teks = t.inner_text().replace("▶", "").strip()
            t.click()
            page.wait_for_timeout(1500)
            m, s = teks.split(":")[-2:]
            info = page.evaluate("(() => { const a = document.querySelector('audio');"
                                 " return {t: a.currentTime, siap: a.readyState, err: a.error && a.error.code}; })()")
            cek("audio termuat dengan cookie dan lompat ke menit", info["siap"] >= 1 and info["err"] is None
                and abs(info["t"] - (int(m) * 60 + int(s))) < 2.5, str(info))
        # Ekspor hanya untuk notulen yang disetujui (aturan Fase 4); setujui salinan dummy lewat tombol UI
        page.on("dialog", lambda d: d.accept())  # konfirmasi "Setujui notulen ini?"
        page.get_by_role("button", name="Setujui").click()
        expect(page.get_by_text("Disetujui", exact=True)).to_be_visible(timeout=15000)
        with page.expect_download() as unduh:
            page.get_by_role("link", name="Unduh DOCX").click()
        ukuran = Path(unduh.value.path()).stat().st_size
        cek("setujui + unduh DOCX lewat tautan (cookie ikut)", unduh.value.suggested_filename.endswith(".docx")
            and ukuran > 1000, f"{unduh.value.suggested_filename}, {ukuran} byte")
        page.screenshot(path=out / "02_rapat.png", full_page=True)

        page.reload()
        expect(page.get_by_role("heading", name="Notulen", exact=True)).to_be_visible(timeout=15000)
        cek("muat ulang halaman → tetap masuk (cookie persisten)", page.get_by_role("button", name="Keluar").is_visible())

        # 4. Sesi hilang di tengah jalan → kembali ke Masuk, lalu lanjut di halaman yang sama
        ctx.clear_cookies()
        try:  # permintaan rutin halaman rapat bisa lebih dulu mendapat 401 dan membuka halaman Masuk
            page.get_by_role("link", name="Daftar rapat", exact=True).click(timeout=3000)
        except Exception:
            pass
        expect(page.get_by_role("button", name="Masuk")).to_be_visible(timeout=15000)
        cek("sesi hilang → otomatis ke halaman Masuk", True)
        page.goto(f"{BASE}/")
        page.get_by_label("Username").fill(USER)
        page.get_by_label("Sandi").fill(SANDI)
        page.get_by_role("button", name="Masuk").click()
        expect(page.get_by_role("heading", name="Daftar rapat")).to_be_visible(timeout=15000)
        cek("rapat dummy ada di daftar", page.get_by_text(judul).first.is_visible())

        # 5. Keluar
        page.get_by_role("button", name="Keluar").click()
        expect(page.get_by_role("button", name="Masuk")).to_be_visible(timeout=15000)
        cek("keluar → API kembali 401", page.request.get(f"{BASE}/api/rapat").status == 401)
        cek("keluar → cookie dihapus", "notulen_sesi" not in {c["name"] for c in ctx.cookies()})

        # 6. Tampilan HP
        hp = browser.new_page(viewport={"width": 390, "height": 844})
        hp.goto(BASE)
        expect(hp.get_by_role("button", name="Masuk")).to_be_visible()
        lebar = hp.evaluate("document.documentElement.scrollWidth")
        cek("halaman Masuk di HP 390 px tanpa geser horizontal", lebar <= 390, f"scrollWidth {lebar}")
        hp.screenshot(path=out / "03_masuk_hp.png")

        cek("tanpa error JavaScript", not galat, "; ".join(galat)[:300])
        browser.close()


def jalankan_browser_tanpa_login(out: Path, rapat_id: int, judul: str):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1366, "height": 900})
        page = ctx.new_page()
        galat = []
        page.on("pageerror", lambda e: galat.append(str(e)))

        page.goto(f"{BASE}/rapat/{rapat_id}")
        expect(page.get_by_role("heading", name="Notulen", exact=True)).to_be_visible(timeout=15000)
        cek("tanpa login: halaman rapat langsung terbuka tanpa halaman Masuk",
            page.get_by_role("button", name="Masuk").count() == 0)
        cek("tanpa login: tombol Keluar disembunyikan", page.get_by_role("button", name="Keluar").count() == 0)
        cek("tanpa login: tidak ada cookie sesi", "notulen_sesi" not in {c["name"] for c in ctx.cookies()})
        tombol = page.get_by_title("Putar rekaman dari menit ini")
        if tombol.count():
            tombol.first.click()
            page.wait_for_timeout(1500)
        info = page.evaluate("(() => { const a = document.querySelector('audio');"
                             " return {siap: a.readyState, err: a.error && a.error.code}; })()")
        cek("tanpa login: audio termuat dari 127.0.0.1", info["siap"] >= 1 and info["err"] is None, str(info))
        page.screenshot(path=out / "04_tanpa_login_rapat.png", full_page=True)
        page.get_by_role("link", name="Daftar rapat", exact=True).click()
        expect(page.get_by_role("heading", name="Daftar rapat")).to_be_visible(timeout=15000)
        try:  # daftar dimuat setelah judul halaman tampil
            expect(page.get_by_text(judul).first).to_be_visible(timeout=10000)
            ada = True
        except AssertionError:
            ada = False
        cek("tanpa login: rapat dummy ada di daftar", ada)
        cek("tanpa login: API dari 127.0.0.1 → 200", page.request.get(f"{BASE}/api/rapat").status == 200)
        r = page.request.get(f"{BASE}/api/rapat", headers={"X-Forwarded-For": "198.51.100.9"})
        cek("tanpa login: permintaan lewat proxy/tunnel → 403", r.status == 403, r.text()[:90])
        r = page.request.get(f"{BASE}/rapat/{rapat_id}", headers={"CF-Connecting-IP": "198.51.100.9"})
        cek("tanpa login: halaman lewat Cloudflare Tunnel → 403", r.status == 403)
        cek("tanpa login: tanpa error JavaScript", not galat, "; ".join(galat)[:300])
        browser.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
