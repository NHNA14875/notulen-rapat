r"""Uji ujung ke ujung Fase 6 lewat browser (Edge headless, Playwright). MEMAKAI KUOTA LLM.

Alur "dummy": daftar → unggah rekaman DUMMY → progres → notulen → klik menit → edit/tambah/hapus →
setujui → ekspor DOCX/PDF → chat rapat ini → chat semua rapat → klik sumber → hapus rapat uji (±6 ribu token).
Alur "latihan": susun ulang notulen rapat latihan (±10 ribu token untuk rekaman 15 menit).
Alur "seluler": tampilan 390 px tanpa geser horizontal + klik menit (tanpa token).

Playwright TIDAK termasuk dependensi aplikasi; pasang di venv terpisah:
    py -3.11 -m venv %TEMP%\pwvenv
    %TEMP%\pwvenv\Scripts\python.exe -m pip install playwright httpx
Jalankan aplikasi (run_dev.ps1), lalu (Fase 6b: wajib login, pakai akun dari `python -m app.akun tambah`):
    $env:E2E_USER="..."; $env:E2E_SANDI="..."   # hanya bila server AUTH_AKTIF=true
    %TEMP%\pwvenv\Scripts\python.exe backend\tests\manual\uji_e2e_browser.py <folder_keluaran> <id_rapat_latihan> dummy,latihan,seluler
Jangan memakai rapat dari data/uji/ sebagai rapat latihan."""
import json
import os
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000/api"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
DUMMY = str(Path(__file__).resolve().parents[3] / "data" / "dummy" / "dummy_rapat_pendek.mp3")
LATIHAN_ID = int(sys.argv[2]) if len(sys.argv) > 2 else 2
LANGKAH = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else {"dummy", "latihan", "seluler"}
hasil = []

# Fase 6b: semua endpoint data wajib login. Masuk sekali lewat API, lalu cookie sesi dipasang ke browser.
USER, SANDI = os.environ.get("E2E_USER", ""), os.environ.get("E2E_SANDI", "")
KLIEN = httpx.Client(timeout=30)
if KLIEN.get(f"{API}/auth/saya").json().get("auth_aktif", True) is not False:  # AUTH_AKTIF=true di server
    if not USER or not SANDI:
        raise SystemExit("Isi E2E_USER dan E2E_SANDI (akun dari: python -m app.akun tambah <username>).")
    KLIEN.post(f"{API}/auth/masuk", json={"username": USER, "sandi": SANDI}).raise_for_status()


def masuk_konteks(ctx):
    if not KLIEN.cookies.get("notulen_sesi"):
        return  # login tidak aktif
    ctx.add_cookies([{"name": "notulen_sesi", "value": KLIEN.cookies.get("notulen_sesi"), "url": BASE,
                      "httpOnly": True, "sameSite": "Lax"}])


def cek(nama, ok, info=""):
    hasil.append({"cek": nama, "ok": bool(ok), "info": info})
    print(("LULUS " if ok else "GAGAL ") + nama + (f" — {info}" if info else ""), flush=True)


def tunggu_selesai(rid, batas=600):
    t0 = time.time()
    while time.time() - t0 < batas:
        r = KLIEN.get(f"{API}/rapat/{rid}").json()
        if r["status"] in ("selesai", "gagal"):
            return r, time.time() - t0
        time.sleep(2)
    return r, time.time() - t0


def klik_menit_cek(page, tombol, label, tab_hp=False):
    tombol.scroll_into_view_if_needed()  # gulir oleh Playwright sendiri tidak dihitung
    page.wait_for_timeout(300)
    y0 = page.evaluate("window.scrollY")
    teks = tombol.inner_text().replace("▶", "").strip()
    tombol.click()
    page.wait_for_timeout(1200)
    t_audio = page.evaluate("document.querySelector('audio').currentTime")
    m, s = teks.split(":")[-2:]
    target = int(m) * 60 + int(s)
    y1 = page.evaluate("window.scrollY")
    if tab_hp:  # HP (< 768 px): transkrip ada di tab sendiri, segmen yang diputar harus langsung terlihat
        page.get_by_role("button", name="Transkrip", exact=True).click()
        page.wait_for_timeout(600)
    aktif = page.locator('li[data-aktif="true"]')
    terlihat = page.evaluate("""() => {
        const li = document.querySelector('li[data-aktif="true"]'); if (!li) return null;
        const ul = li.parentElement; const a = li.getBoundingClientRect(), b = ul.getBoundingClientRect();
        return a.height > 0 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1; }""")
    cek(f"{label}: klik ▶ {teks} → audio lompat", abs(t_audio - target) < 2.5, f"audio {t_audio:.1f} s, target {target}")
    if terlihat is not None:
        cek(f"{label}: segmen transkrip disorot & terlihat di panel", aktif.count() == 1 and terlihat)
    cek(f"{label}: halaman tidak ikut melompat", abs(y1 - y0) < 5, f"scrollY {y0}→{y1}")


def alur_dummy(page):
    page.goto(BASE + "/")
    expect(page.get_by_role("heading", name="Daftar rapat")).to_be_visible()
    cek("judul tab daftar", page.title() == "Daftar rapat · Notulen Berbukti", page.title())
    page.screenshot(path=OUT / "01_daftar.png", full_page=True)

    page.get_by_placeholder("Contoh: Rapat persiapan seminar").fill("Uji e2e Fase 6 (dummy)")
    page.locator("select").first.select_option("kampus")
    page.locator("input[type=file]").set_input_files(DUMMY)
    page.get_by_role("button", name="Unggah dan proses").click()
    page.wait_for_url("**/rapat/*", timeout=60000)
    rid = int(page.url.rstrip("/").split("/")[-1].split("?")[0])
    cek("setelah unggah langsung ke halaman rapat", True, page.url)
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "02_progres.png", full_page=True)

    r, dt = tunggu_selesai(rid)
    cek("rekaman dummy diproses sampai selesai", r["status"] == "selesai", f"{dt:.0f} s; {r['pesan']}")
    page.wait_for_timeout(2500)  # halaman memuat ulang sendiri (polling)
    expect(page.get_by_role("heading", name="Notulen", exact=True)).to_be_visible(timeout=20000)
    cek("judul tab rapat", page.title().startswith("Uji e2e Fase 6"), page.title())
    page.screenshot(path=OUT / "03_notulen_draf.png", full_page=True)

    notulen = page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True))
    tombol = notulen.get_by_title("Putar rekaman dari menit ini")
    cek("notulen punya tombol menit", tombol.count() > 0, f"{tombol.count()} tombol")
    if tombol.count():
        klik_menit_cek(page, tombol.nth(min(2, tombol.count() - 1)), "notulen")

    page.on("dialog", lambda d: d.accept())
    # Edit poin pertama
    edit = notulen.locator("li").get_by_role("button", name="Edit")
    edit.first.click()
    isi = notulen.locator("form textarea").first
    isi_baru = isi.input_value() + " (diedit uji e2e)"
    isi.fill(isi_baru)
    notulen.locator("form").get_by_role("button", name="Simpan").click()
    expect(notulen.get_by_text("Tersimpan")).to_be_visible(timeout=15000)
    cek("edit poin tersimpan", notulen.get_by_text(isi_baru).count() == 1)
    # Tambah tugas
    notulen.get_by_role("button", name="Tambah tugas").click()
    f = notulen.locator("form")
    f.locator("textarea").first.fill("Tugas tambahan uji e2e (dummy)")
    f.locator("input").nth(0).fill("Notulis dummy")
    f.locator("input").nth(1).fill("Jumat")
    f.get_by_role("button", name="Simpan").click()
    expect(notulen.get_by_text("Tugas tambahan uji e2e (dummy)")).to_be_visible(timeout=15000)
    expect(notulen.get_by_text("ditambah notulis")).to_be_visible(timeout=15000)
    cek("tambah poin oleh notulis (label 'ditambah notulis')", True)
    # Hapus poin terakhir dari daftar
    jumlah_awal = notulen.locator("li").get_by_role("button", name="Hapus").count()
    notulen.locator("li").get_by_role("button", name="Hapus").last.click()
    page.wait_for_timeout(1500)
    cek("hapus poin", notulen.locator("li").get_by_role("button", name="Hapus").count() == jumlah_awal - 1)

    # Setujui lalu ekspor
    notulen.get_by_role("button", name="Setujui").click()
    expect(notulen.get_by_text("Disetujui", exact=True)).to_be_visible(timeout=15000)
    statistik = notulen.get_by_text("poin sistem").inner_text()
    cek("setujui + statistik koreksi", "1 diedit" in statistik and "1 ditambah notulis" in statistik, statistik)
    page.screenshot(path=OUT / "04_disetujui.png", full_page=True)
    for fmt in ("DOCX", "PDF"):
        with page.expect_download() as dl:
            notulen.get_by_role("link", name=f"Unduh {fmt}").click()
        p = OUT / dl.value.suggested_filename
        dl.value.save_as(p)
        kepala = p.read_bytes()[:4]
        cek(f"ekspor {fmt}", p.stat().st_size > 1000 and kepala in (b"PK\x03\x04", b"%PDF"),
            f"{p.name}, {p.stat().st_size} byte")

    # Chat rapat ini
    page.get_by_role("button", name="Tanya rapat ini").click()
    page.get_by_placeholder("Tulis pertanyaan...").fill("Berapa anggaran maksimal untuk acara ini?")
    page.get_by_role("button", name="Kirim").click()
    expect(page.get_by_text("Dijawab dalam")).to_be_visible(timeout=120000)
    jawaban = page.locator("[data-jawaban] p.whitespace-pre-line").last.inner_text()
    cek("chat rapat ini menjawab", len(jawaban) > 0, jawaban[:120])
    sumber = page.get_by_role("button", name="Sumber:")
    cek("jawaban chat bersumber", sumber.count() > 0, f"{sumber.count()} sumber")
    if sumber.count():
        teks = sumber.first.inner_text()
        sumber.first.click()
        page.wait_for_timeout(1200)
        t_audio = page.evaluate("document.querySelector('audio').currentTime")
        m, s = teks.split("menit")[-1].strip().split(":")[-2:]
        cek("klik sumber chat → audio lompat", abs(t_audio - (int(m) * 60 + int(s))) < 2.5,
            f"{teks.strip()} → audio {t_audio:.1f} s")
    page.screenshot(path=OUT / "05_chat_rapat.png", full_page=True)

    # Chat semua rapat → klik sumber membuka rapat di menit itu
    page.get_by_role("link", name="Tanya semua rapat").click()
    expect(page.get_by_role("heading", name="Tanya semua rapat")).to_be_visible()
    expect(page).to_have_title("Tanya semua rapat · Notulen Berbukti")
    cek("judul tab chat", True, page.title())
    page.get_by_placeholder("Tulis pertanyaan...").fill("Siapa yang bertugas merevisi rincian anggaran seminar?")
    page.get_by_role("button", name="Kirim").click()
    expect(page.get_by_text("Dijawab dalam").last).to_be_visible(timeout=120000)
    page.screenshot(path=OUT / "06_chat_semua.png", full_page=True)
    sumber = page.get_by_role("button", name="Sumber:")
    cek("chat semua rapat bersumber (judul + menit)", sumber.count() > 0,
        sumber.first.inner_text() if sumber.count() else "")
    if sumber.count():
        sumber.last.click()
        page.wait_for_url("**/rapat/*?t=*", timeout=15000)
        page.wait_for_timeout(2500)
        t = int(page.url.split("t=")[-1])
        t_audio = page.evaluate("document.querySelector('audio') && document.querySelector('audio').currentTime")
        cek("klik sumber → buka rapat di menit itu", t_audio is not None and abs(t_audio - t) < 2.5,
            f"{page.url}, audio {t_audio}")

    page.goto(BASE + "/halaman-tidak-ada")
    expect(page.get_by_role("heading", name="Halaman tidak ditemukan")).to_be_visible()
    cek("halaman 404", True)

    # Bersihkan: hapus rapat uji lewat tombol Hapus
    page.goto(f"{BASE}/rapat/{rid}")
    page.get_by_role("button", name="Hapus", exact=True).first.click()
    page.wait_for_url(BASE + "/", timeout=15000)
    cek("hapus rapat uji", KLIEN.get(f"{API}/rapat/{rid}").status_code == 404)
    return rid


def alur_latihan(page):
    page.on("dialog", lambda d: d.accept())
    page.goto(f"{BASE}/rapat/{LATIHAN_ID}")
    notulen = page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True))
    expect(notulen).to_be_visible(timeout=20000)
    notulen.get_by_role("button", name="Susun ulang").click()
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "07_latihan_menyusun.png", full_page=False)
    r, dt = tunggu_selesai(LATIHAN_ID)
    cek("latihan: susun ulang notulen", r["status"] == "selesai", f"{dt:.0f} s; {r['pesan']}")
    page.wait_for_timeout(3000)
    expect(notulen.get_by_role("button", name="Setujui")).to_be_visible(timeout=20000)
    info = notulen.locator("[data-info-proses]").first.inner_text() if notulen.locator("[data-info-proses]").count() else ""
    cek("latihan: info pemecahan/penggabungan/token tampil", "token" in info, info)
    gabung = notulen.locator("details summary")
    cek("latihan: poin digabung ditampilkan", True, f"{gabung.count()} poin punya 'Juga disebut di'")
    if gabung.count():
        gabung.first.click()
        page.wait_for_timeout(300)
        notulen.locator("details").first.screenshot(path=OUT / "08_digabung_dari.png")
    page.screenshot(path=OUT / "09_latihan_notulen.png", full_page=True)
    n = KLIEN.get(f"{API}/rapat/{LATIHAN_ID}/notulen").json()
    with open(OUT / "latihan_notulen.json", "w", encoding="utf-8") as f:
        json.dump(n, f, ensure_ascii=False, indent=1)


def alur_seluler(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                              has_touch=True)
    masuk_konteks(ctx)
    page = ctx.new_page()
    for nama, url in [("daftar", "/"), ("rapat", f"/rapat/{LATIHAN_ID}"), ("chat", "/chat")]:
        page.goto(BASE + url)
        page.wait_for_timeout(2500)
        lebar = page.evaluate("document.documentElement.scrollWidth")
        cek(f"seluler 390px: {nama} tanpa geser horizontal", lebar <= 390, f"scrollWidth {lebar}")
        page.screenshot(path=OUT / f"10_seluler_{nama}.png", full_page=(nama != "rapat"))
    # Klik menit di notulen pada layar sempit: transkrip ikut tergulir tanpa memindahkan halaman
    page.goto(f"{BASE}/rapat/{LATIHAN_ID}")
    page.wait_for_timeout(2500)
    notulen = page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True))
    tombol = notulen.get_by_title("Putar rekaman dari menit ini")
    if tombol.count() > 3:
        tombol.nth(3).scroll_into_view_if_needed()
        klik_menit_cek(page, tombol.nth(3), "seluler", tab_hp=True)
    ctx.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    if "dummy" in LANGKAH:
        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, accept_downloads=True)
        masuk_konteks(ctx)
        page = ctx.new_page()
        galat = []
        page.on("pageerror", lambda e: galat.append(str(e)))
        try:
            alur_dummy(page)
        except Exception as e:
            page.screenshot(path=OUT / "galat_dummy.png", full_page=True)
            cek("alur dummy tanpa pengecualian", False, f"{type(e).__name__}: {str(e)[:300]}")
        cek("tidak ada error JavaScript (dummy)", not galat, "; ".join(galat)[:300])
        ctx.close()
    if "latihan" in LANGKAH:
        ctx = browser.new_context(viewport={"width": 1366, "height": 900})
        masuk_konteks(ctx)
        page = ctx.new_page()
        try:
            alur_latihan(page)
        except Exception as e:
            page.screenshot(path=OUT / "galat_latihan.png", full_page=True)
            cek("alur latihan tanpa pengecualian", False, f"{type(e).__name__}: {str(e)[:300]}")
        ctx.close()
    if "seluler" in LANGKAH:
        try:
            alur_seluler(browser)
        except Exception as e:
            cek("alur seluler tanpa pengecualian", False, f"{type(e).__name__}: {str(e)[:300]}")
    browser.close()

(OUT / "hasil.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n{sum(h['ok'] for h in hasil)}/{len(hasil)} cek lulus")
print("Pemakaian LLM hari ini (catatan aplikasi):", json.dumps(KLIEN.get(f"{API}/penggunaan-llm").json()["total"]))
