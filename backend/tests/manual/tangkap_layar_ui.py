r"""Tangkapan layar UI (redesain) untuk setiap halaman di desktop 1366 px dan HP 390 px. TANPA kuota LLM.

- DATA_DIR sementara berisi SALINAN rapat DUMMY yang sudah selesai (rapat, segmen, notulen, audio) dari data/.
- Server mode produksi (satu port, AUTH_AKTIF=false) di port terpisah (bawaan 8014). Butuh `npm run build`.
- Keadaan lain dibuat dengan respons TIRUAN lewat page.route, tanpa memanggil LLM:
  rapat sedang diproses / gagal (data rapat dummy yang statusnya diubah), daftar dengan rapat "dummy - ..."
  tambahan, riwayat chat (rekaman respons asli dari tests/e2e/uji_ui_chat.py + satu jawaban tiruan tanpa
  sumber), pemakaian token (angka tiruan, penyedia ditulis "angka tiruan"), halaman Masuk, dan daftar kosong.
- Setiap tangkapan juga diperiksa: tidak ada geser horizontal (scrollWidth <= lebar layar) dan tidak ada
  error JavaScript.
- Tanggal dan jam diperiksa terhadap WIB (Asia/Jakarta), juga dari browser yang zona waktunya diatur ke
  America/Los_Angeles: tanggal bawaan formulir unggah, tanggal rapat, dan jam "Disetujui pada".

    cd backend
    .\.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui [folder_keluaran (bawaan data/screenshot-ui)] [id_rapat_dummy]
    .\.venv\Scripts\python.exe -m tests.manual.tangkap_layar_ui --server-saja [id_rapat_dummy]
      → hanya menyalakan server salinan dummy (untuk uji UI lain, mis. tests.e2e.uji_ui_notulen); Ctrl+C untuk berhenti
"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from playwright.sync_api import expect, sync_playwright

from app import ekspor, waktu
from tests.e2e.uji_ui_chat import REKAMAN

BACKEND = Path(__file__).resolve().parents[2]
DATA_ASLI = BACKEND.parent / "data"
PORT = int(os.environ.get("PORT_UJI", "8014"))
BASE = f"http://localhost:{PORT}"
UKURAN = {"desktop": {"width": 1366, "height": 900}, "hp": {"width": 390, "height": 844}}
hasil = []


def cek(nama, ok, info=""):
    hasil.append((nama, bool(ok)))
    print(("LULUS " if ok else "GAGAL ") + nama + (f" — {info}" if info else ""), flush=True)


# ---------- Data & server ----------
def salin_rapat_dummy(tmp: Path, rapat_id: int, env: dict) -> dict:
    asli = sqlite3.connect(DATA_ASLI / "notulen.db")
    judul, tanggal, wav, mp3 = asli.execute("select judul, tanggal, path_wav, path_audio_asli from rapat where id=?",
                                   (rapat_id,)).fetchone()
    status_notulen = asli.execute("select status from notulen where rapat_id=?", (rapat_id,)).fetchone()
    asli.close()
    if not judul.lower().startswith("dummy"):
        raise SystemExit(f"Rapat {rapat_id} bukan rapat dummy ('{judul}'). Tangkapan layar hanya memakai data dummy.")
    subprocess.run([sys.executable, "-c", "from app.db import init_db; init_db()"], cwd=BACKEND, env=env, check=True)
    db = sqlite3.connect(tmp / "notulen.db")
    db.execute("attach database ? as asli", (str(DATA_ASLI / "notulen.db"),))
    for tabel, kolom_id in (("rapat", "id"), ("segmen", "rapat_id"), ("notulen", "rapat_id")):
        kolom = ", ".join(f'"{k[1]}"' for k in db.execute(f"pragma main.table_info({tabel})"))
        db.execute(f"insert into main.{tabel} ({kolom}) select {kolom} from asli.{tabel} where {kolom_id}=?",
                   (rapat_id,))
    # Notulen kembali ke draf agar tampilan editor dan tombol Setujui bisa ditangkap (hanya di salinan)
    db.execute("update notulen set status='draf' where rapat_id=?", (rapat_id,))
    db.commit()
    db.close()
    (tmp / "audio").mkdir(exist_ok=True)
    for nama in (wav, mp3):
        shutil.copy(DATA_ASLI / "audio" / nama, tmp / "audio" / nama)
    return {"judul": judul, "tanggal": tanggal, "wav": tmp / "audio" / wav, "status_notulen_asli": status_notulen}


@contextmanager
def server_salinan(rapat_id: int, log_path: Path):
    tmp = Path(tempfile.mkdtemp(prefix="tangkap_ui_"))
    env = {**os.environ, "APP_MODE": "produksi", "DATA_DIR": str(tmp), "AUTH_AKTIF": "false", "SECRET_KEY": "",
           "PEMANASAN_EMBEDDING": "false", "PYTHONIOENCODING": "utf-8"}
    server = None
    try:
        info = salin_rapat_dummy(tmp, rapat_id, env)
        log = open(log_path, "w", encoding="utf-8")
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                                   "--port", str(PORT)], cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            try:
                if httpx.get(f"{BASE}/api/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.5)
        else:
            raise SystemExit(f"Server tidak menyala; lihat {log_path}")
        yield info
    finally:
        if server:
            server.terminate()
            server.wait(timeout=20)
        shutil.rmtree(tmp, ignore_errors=True)


# ---------- Respons tiruan ----------
# Batas aplikasi 150.000 (seperti LLM_BATAS_TOKEN_HARIAN di .env uji); batas Groq = bawaan GROQ_TPD gpt-oss-120b
PAKAI_TIRUAN = {"aman": (45210, 14), "dekat": (128400, 31), "lewat": (151200, 37)}


def penggunaan_tiruan(tingkat: str = "aman") -> dict:
    token, permintaan = PAKAI_TIRUAN[tingkat]
    return {"provider": "groq (angka tiruan)", "batas_token_harian": 150000, "sisa_token": max(0, 150000 - token),
            "total": {"token_total": token, "token_masuk": 0, "token_keluaran": 0, "permintaan": permintaan},
            "batas_penyedia": {"nama": "Groq", "model": "openai/gpt-oss-120b", "token_harian": 200000,
                               "dari_env": False}}

TANPA_SUMBER_TIRUAN = {
    "pertanyaan": "Kapan seminar dilaksanakan?", "ditemukan": True, "tanpa_sumber": True, "sumber": [],
    "jawaban": "Seminar direncanakan pada akhir bulan. (jawaban tiruan untuk tangkapan layar)",
    "waktu_server_detik": 4.1}


def log_chat(no, pertanyaan, data, rapat_id):
    d = {**data, "id": 80000 + no, "rapat_id": rapat_id, "pertanyaan": data.get("pertanyaan", pertanyaan),
         "model": "rekaman/tiruan", "dibuat_pada": None, "tunggu_batas_detik": 0}
    d["jawaban_dengan_sumber"] = d["jawaban"]
    d["waktu_tampil_detik"] = round(d["waktu_server_detik"] + 0.4, 1)
    return d


def riwayat_rapat(rid):
    return [log_chat(i, q, REKAMAN[q], rid) for i, q in enumerate(REKAMAN)] + \
        [log_chat(9, None, TANPA_SUMBER_TIRUAN, rid)]


def riwayat_semua():
    q = "Siapa yang memegang publikasi Instagram?"
    return [log_chat(20, q, REKAMAN[q], None), log_chat(21, "Berapa harga tiket masuk seminar?",
                                                        REKAMAN["Berapa harga tiket masuk seminar?"], None)]


def daftar_tiruan(dasar: dict) -> list:
    """Rapat 'dummy - ...' tambahan dalam berbagai status, hanya untuk tampilan daftar."""
    umum = {**dasar, "waktu_transkripsi_detik": 0, "waktu_notulen_detik": 0, "diindeks": False, "bahasa": ""}
    return [
        {**umum, "id": 901, "judul": "dummy - rapat koordinasi kepanitiaan", "tanggal": "2026-12-14",
         "jenis": "organisasi", "status": "transkripsi", "progres": 42, "durasi_detik": 1534},
        {**umum, "id": 902, "judul": "dummy - kuliah tamu kecerdasan buatan dan etika data", "tanggal": "2026-12-13",
         "jenis": "publik", "status": "menyusun_notulen", "progres": 60, "durasi_detik": 1720, "bahasa": "id"},
        {**umum, "id": 903, "judul": "dummy - rapat evaluasi program kerja", "tanggal": "2026-12-13",
         "jenis": "kampus", "status": "menunggu", "progres": 0, "durasi_detik": 0},
        {**umum, "id": 904, "judul": "dummy - rapat anggaran himpunan", "tanggal": "2026-12-11",
         "jenis": "lainnya", "status": "gagal", "progres": 0, "durasi_detik": 905, "bahasa": "id"},
    ]


def keadaan_rapat(nama: str) -> dict:
    """Perubahan pada data rapat dummy untuk menampilkan tiap tahap proses (data asli tidak berubah)."""
    belum = {"waktu_transkripsi_detik": 0, "waktu_notulen_detik": 0, "diindeks": False, "bahasa": "",
             "model_stt": "", "device_stt": ""}
    return {
        "menunggu": {**belum, "status": "menunggu", "progres": 0, "pesan": "Menunggu antrean...", "durasi_detik": 0},
        "transkripsi": {**belum, "status": "transkripsi", "progres": 42,
                        "pesan": "Memuat model Whisper dan mentranskripsi..."},
        "indeks": {"status": "transkripsi", "progres": 100, "waktu_notulen_detik": 0, "diindeks": False,
                   "pesan": "Membuat indeks pencarian chatbot..."},
        "menyusun": {"status": "menyusun_notulen", "progres": 50, "waktu_notulen_detik": 0,
                     "pesan": "Menyusun notulen dengan LLM dan memverifikasi kutipan..."},
        "gagal": {"status": "gagal", "progres": 0, "waktu_notulen_detik": 0,
                  "pesan": "Transkrip sudah tersimpan, tetapi notulen gagal dibuat. (Contoh tiruan) "
                           "Batas token harian penyedia LLM sudah tercapai; coba lagi besok."},
        "belum_diindeks": {"diindeks": False},
    }[nama]


class Tiruan:
    """Satu penangan untuk semua /api/*: tiruan sesuai `self.k`, sisanya diteruskan ke server salinan."""

    def __init__(self, rid: int):
        self.rid = rid
        self.k: dict = {}
        self.tertahan = []
        self.dasar_daftar = None

    def atur(self, **k):
        self.k = k

    def lepas_tertahan(self):
        while self.tertahan:
            route, data = self.tertahan.pop()
            if data is None:
                route.continue_()
            else:
                route.fulfill(json=data)

    def __call__(self, route):
        req = route.request
        u = urlparse(req.url)
        p, m, q, k = u.path, req.method, parse_qs(u.query), self.k
        rid = self.rid
        if p == "/api/rapat" and m == "GET":
            if k.get("daftar_tahan"):
                return self.tertahan.append((route, None))
            if k.get("daftar_kosong"):
                return route.fulfill(json=[])
            resp = route.fetch()
            asli = resp.json()
            return route.fulfill(json=daftar_tiruan(asli[0]) + asli)
        if p == f"/api/rapat/{rid}" and m == "GET":
            if k.get("rapat_tahan"):
                return self.tertahan.append((route, None))
            if k.get("rapat"):
                resp = route.fetch()
                return route.fulfill(json={**resp.json(), **keadaan_rapat(k["rapat"])})
        if p == f"/api/rapat/{rid}/notulen" and m == "GET" and k.get("rapat") == "gagal":
            return route.fulfill(status=404, json={"detail": "Notulen belum dibuat"})
        if p == f"/api/rapat/{rid}/indeks-ulang":
            return route.fulfill(json={"rapat_id": rid, "status": "diantrekan"})
        if p == "/api/penggunaan-llm":
            return route.fulfill(json=penggunaan_tiruan(k.get("pakai", "aman")))
        if p == "/api/chat" and m == "GET":
            if k.get("chat_kosong"):
                return route.fulfill(json=[])
            return route.fulfill(json=riwayat_rapat(rid) if "rapat_id" in q else riwayat_semua())
        if p == "/api/chat" and m == "POST":
            badan = req.post_data_json
            data = log_chat(50, badan["pertanyaan"], REKAMAN.get(badan["pertanyaan"], TANPA_SUMBER_TIRUAN),
                            badan.get("rapat_id"))
            data["waktu_tampil_detik"] = None
            if k.get("chat_tahan"):
                return self.tertahan.append((route, data))
            return route.fulfill(json=data)
        if p.startswith("/api/chat/") and p.endswith("/waktu"):
            return route.fulfill(json={"waktu_tampil_detik": req.post_data_json["detik"]})
        if p == "/api/auth/saya" and k.get("belum_masuk"):
            return route.fulfill(status=401, json={"detail": "Belum masuk."})
        if p == "/api/auth/masuk":
            return route.fulfill(status=401, json={"detail": "Username atau sandi salah."})
        return route.continue_()


# ---------- Tangkapan ----------
def jalankan(out: Path, rid: int, info: dict):
    galat_js = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        halaman = {}
        for nama, vp in UKURAN.items():
            ctx = browser.new_context(viewport=vp, device_scale_factor=1, locale="id-ID",
                                      is_mobile=(nama == "hp"), has_touch=(nama == "hp"))
            page = ctx.new_page()
            page.on("pageerror", lambda e, n=nama: galat_js.append(f"{n}: {e}"))
            page.on("dialog", lambda d: d.accept())
            t = Tiruan(rid)
            page.route(lambda url: "/api/" in url and not url.endswith("/audio"), t)
            halaman[nama] = (page, t)

        def foto(nama_file, page, ukuran, penuh=True):
            page.evaluate("document.fonts.ready")
            page.mouse.move(1, UKURAN[ukuran]["height"] - 2)  # kursor tidak menyorot (hover) tombol mana pun
            if penuh:  # elemen sticky (pemutar audio) ikut posisi gulir; mulai dari atas agar tidak menutupi isi
                page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            lebar = page.evaluate("document.documentElement.scrollWidth")
            batas = UKURAN[ukuran]["width"]
            cek(f"{ukuran} {nama_file}: tanpa geser horizontal", lebar <= batas, f"scrollWidth {lebar}")
            page.screenshot(path=out / f"{ukuran}_{nama_file}.png", full_page=penuh, animations="disabled")

        def foto_elemen(nama_file, page, ukuran, loc):
            page.evaluate("document.fonts.ready")
            page.mouse.move(1, UKURAN[ukuran]["height"] - 2)
            loc.scroll_into_view_if_needed()
            page.wait_for_timeout(250)
            lebar = page.evaluate("document.documentElement.scrollWidth")
            cek(f"{ukuran} {nama_file}: tanpa geser horizontal", lebar <= UKURAN[ukuran]["width"], f"scrollWidth {lebar}")
            loc.screenshot(path=out / f"{ukuran}_{nama_file}.png", animations="disabled")

        def buka_tanya(page, u):
            if u == "hp":  # HP: tab di bawah pemutar audio
                page.get_by_role("group", name="Bagian halaman rapat").get_by_role("button", name="Tanya", exact=True).click()
            else:
                page.get_by_role("button", name="Tanya rapat ini").click()

        # Posisi bilah audio yang menempel dan panel samping (transkrip/chat) di layar saat ini
        UKUR_PANEL = """() => {
            const bar = document.querySelector('[data-bilah-audio]').getBoundingClientRect();
            const el = document.querySelector('[data-panel-samping]'); const p = el.getBoundingClientRect();
            const isi = el.querySelector('ul') || el.querySelector('form');
            const form = el.querySelector('form');
            return {barBawah: bar.bottom, atas: p.top, bawah: p.bottom, layar: innerHeight, terlihat: p.height > 0,
                    gulirSendiri: !!isi && el.querySelector('ul') ? isi.scrollHeight > isi.clientHeight : null,
                    formBawah: form ? form.getBoundingClientRect().bottom : null}; }"""

        def cek_panel(label, g, setinggi_layar=True):
            cek(f"{label}: panel tepat di bawah pemutar audio (tidak tertutup)",
                g["terlihat"] and 0 <= g["atas"] - g["barBawah"] <= 24, f"jarak {g['atas'] - g['barBawah']:.0f} px")
            if setinggi_layar:
                cek(f"{label}: panel setinggi sisa layar", 0 <= g["layar"] - g["bawah"] <= 24,
                    f"sisa bawah {g['layar'] - g['bawah']:.0f} px")

        def notulen(page):
            return page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True))

        def buka_rapat(page, t, **k):
            t.atur(**k)
            page.goto(f"{BASE}/rapat/{rid}")
            expect(page.get_by_role("heading", name=info["judul"])).to_be_visible(timeout=15000)

        TANGGAL_PERANGKAT = """() => { const d = new Date(), dua = (x) => String(x).padStart(2, '0');
            return `perangkat ${d.getFullYear()}-${dua(d.getMonth() + 1)}-${dua(d.getDate())}`
              + ` (${Intl.DateTimeFormat().resolvedOptions().timeZone}), UTC ${d.toISOString().slice(0, 10)}`; }"""

        def cek_tanggal_bawaan(page, t, label):
            t.atur()
            page.goto(f"{BASE}/")
            masukan = page.locator('input[type="date"]')
            expect(masukan).to_be_visible(timeout=15000)
            nilai, harap = masukan.input_value(), waktu.hari_ini()
            cek(f"{label}: tanggal bawaan formulir unggah = tanggal WIB hari ini", nilai == harap,
                f"terisi {nilai}, WIB {harap}; {page.evaluate(TANGGAL_PERANGKAT)}")

        def cek_tanggal_rapat(page, label):
            harap = ekspor.format_tanggal(info["tanggal"])
            meta = page.locator("main").get_by_text(harap, exact=True)
            cek(f"{label}: tanggal rapat tampil apa adanya ({harap})", meta.count() >= 1)

        def cek_jam_disetujui(page, label):
            teks = notulen(page).get_by_text(re.compile(r"Disetujui pada")).first.inner_text()
            m = re.search(r"pada (\d{1,2} \w+ \d{4}) pukul (\d{2})\.(\d{2}) WIB", teks)
            kini = waktu.sekarang()
            selisih = None if not m else abs((int(m[2]) * 60 + int(m[3])) - (kini.hour * 60 + kini.minute)) % 1440
            cek(f"{label}: jam disetujui tampil dalam WIB",
                bool(m) and m[1] == ekspor.format_tanggal(kini.date().isoformat()) and min(selisih, 1440 - selisih) <= 3,
                f"'{teks[:60]}', WIB sekarang {kini:%d-%m %H.%M}")

        langkah = []

        def adegan(f):
            langkah.append(f)
            return f

        @adegan
        def daftar(page, t, u):
            t.atur()
            page.goto(f"{BASE}/")
            expect(page.get_by_text(info["judul"]).first).to_be_visible(timeout=15000)
            expect(page.get_by_text("Pemakaian LLM hari ini")).to_be_visible()
            foto("01_daftar", page, u)

        @adegan
        def tanggal_bawaan(page, t, u):
            cek_tanggal_bawaan(page, t, f"{u} (zona perangkat WIB)")

        @adegan
        def pemakaian(page, t, u):
            for tingkat, nama in (("dekat", "01b_pemakaian_mendekati_batas"), ("lewat", "01c_pemakaian_melewati_batas")):
                t.atur(pakai=tingkat, daftar_kosong=True)
                page.goto(f"{BASE}/")
                kartu = page.locator("section", has=page.get_by_role("heading", name="Pemakaian LLM hari ini"))
                expect(kartu).to_have_attribute("data-tingkat", tingkat, timeout=10000)
                foto_elemen(nama, page, u, kartu)

        @adegan
        def daftar_memuat(page, t, u):
            t.atur(daftar_tahan=True)
            page.goto(f"{BASE}/")
            expect(page.get_by_role("heading", name="Daftar rapat")).to_be_visible()
            foto("02_daftar_memuat", page, u)
            t.lepas_tertahan()

        @adegan
        def daftar_kosong(page, t, u):
            t.atur(daftar_kosong=True)
            page.goto(f"{BASE}/")
            expect(page.get_by_text("Belum ada rapat")).to_be_visible(timeout=15000)
            foto("03_daftar_kosong", page, u)

        @adegan
        def unggah_dipilih(page, t, u):
            t.atur(daftar_kosong=True)
            page.goto(f"{BASE}/")
            page.get_by_placeholder("Contoh: Rapat persiapan seminar").fill("dummy - rapat contoh unggah")
            page.get_by_role("button", name="Unggah dan proses").click()  # tanpa file → pesan galat
            expect(page.get_by_text("Pilih file rekaman dulu.")).to_be_visible()
            foto("04a_unggah_tanpa_file", page, u, penuh=False)
            page.locator("input[type=file]").set_input_files(info["wav"])
            expect(page.get_by_text(info["wav"].name)).to_be_visible()
            page.locator("form").scroll_into_view_if_needed()
            foto("04b_unggah_file_dipilih", page, u)

        @adegan
        def rapat_memuat(page, t, u):
            t.atur(rapat_tahan=True)
            page.goto(f"{BASE}/rapat/{rid}")
            page.wait_for_timeout(400)
            foto("05_rapat_memuat", page, u)
            t.lepas_tertahan()

        @adegan
        def rapat_draf(page, t, u):
            buka_rapat(page, t)
            expect(notulen(page).get_by_role("button", name="Setujui")).to_be_visible(timeout=15000)
            foto("06_rapat_draf", page, u)

        @adegan
        def panel_menempel(page, t, u):
            if u != "desktop":
                return
            buka_rapat(page, t)
            expect(notulen(page).get_by_role("button", name="Setujui")).to_be_visible(timeout=15000)
            page.evaluate("window.scrollTo(0, 1400)")  # notulis sedang membaca poin di bawah
            page.wait_for_timeout(400)
            g = page.evaluate(UKUR_PANEL)
            cek_panel("desktop 1366x900", g)
            cek("desktop: transkrip bergulir sendiri", g["gulirSendiri"] is True)
            y0 = page.evaluate("window.scrollY")
            page.evaluate("(() => { const ul = document.querySelector('[data-panel-samping] ul'); ul.scrollTop = ul.scrollHeight; })()")
            page.wait_for_timeout(200)
            cek("desktop: menggulir transkrip tidak menggulir halaman", page.evaluate("window.scrollY") == y0)
            foto("06b_rapat_panel_menempel", page, u, penuh=False)
            page.get_by_role("button", name="Tanya rapat ini").click()
            expect(page.get_by_placeholder("Tulis pertanyaan...")).to_be_visible()
            page.wait_for_timeout(300)
            g = page.evaluate(UKUR_PANEL)
            cek_panel("desktop tab Tanya", g)
            cek("desktop: kolom pertanyaan terlihat utuh di bawah panel", g["formBawah"] <= g["layar"])
            foto("06c_rapat_panel_menempel_tanya", page, u, penuh=False)
            page.set_viewport_size({"width": 1366, "height": 768})  # layar laptop yang umum
            page.wait_for_timeout(300)
            cek_panel("desktop 1366x768", page.evaluate(UKUR_PANEL))
            page.set_viewport_size(UKURAN["desktop"])

        @adegan
        def tab_hp(page, t, u):
            if u != "hp":
                return
            buka_rapat(page, t)
            tab = page.get_by_role("group", name="Bagian halaman rapat")
            expect(tab).to_be_visible(timeout=15000)
            expect(notulen(page).get_by_role("button", name="Setujui")).to_be_visible()
            cek("hp: tab Notulen bawaan, panel transkrip disembunyikan",
                not page.locator("[data-panel-samping]").is_visible())
            page.evaluate("window.scrollTo(0, 1500)")  # notulis sedang membaca notulen
            tab.get_by_role("button", name="Transkrip", exact=True).click()
            page.wait_for_timeout(500)
            g = page.evaluate(UKUR_PANEL)
            cek("hp tab Transkrip: notulen disembunyikan", not notulen(page).is_visible())
            cek_panel("hp tab Transkrip", g)
            cek("hp: transkrip bergulir sendiri", g["gulirSendiri"] is True)
            foto("06d_hp_tab_transkrip", page, u, penuh=False)
            tab.get_by_role("button", name="Tanya", exact=True).click()
            expect(page.get_by_placeholder("Tulis pertanyaan...")).to_be_visible()
            page.wait_for_timeout(300)
            g = page.evaluate(UKUR_PANEL)
            cek_panel("hp tab Tanya", g)
            cek("hp: kolom pertanyaan terlihat utuh", g["formBawah"] <= g["layar"])
            foto("06e_hp_tab_tanya", page, u, penuh=False)
            tab.get_by_role("button", name="Notulen", exact=True).click()
            expect(notulen(page)).to_be_visible()

        @adegan
        def rapat_menit(page, t, u):
            buka_rapat(page, t)
            tombol = notulen(page).get_by_title("Putar rekaman dari menit ini")
            tombol.nth(min(2, tombol.count() - 1)).click()
            expect(page.locator('li[data-aktif="true"]')).to_have_count(1)
            page.evaluate("document.querySelector('audio').pause()")
            page.wait_for_timeout(1200)  # gulir halus daftar transkrip selesai
            if u == "hp":  # HP: buka tab Transkrip; segmen yang diputar harus langsung terlihat
                page.get_by_role("group", name="Bagian halaman rapat").get_by_role(
                    "button", name="Transkrip", exact=True).click()
                page.wait_for_timeout(500)
            terlihat = page.evaluate("""() => { const li = document.querySelector('li[data-aktif="true"]');
                const a = li.getBoundingClientRect(), b = li.parentElement.getBoundingClientRect();
                return a.height > 0 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1; }""")
            cek(f"{u}: segmen yang diputar disorot dan terlihat di transkrip", terlihat)
            foto("07_rapat_menit_disorot", page, u, penuh=False)

        @adegan
        def rapat_edit(page, t, u):
            buka_rapat(page, t)
            li = notulen(page).locator("li", has=page.get_by_text("Penanggung jawab:")).first
            li.get_by_role("button", name="Edit").click()
            expect(notulen(page).locator("form")).to_be_visible()
            notulen(page).locator("form").scroll_into_view_if_needed()
            foto("08_rapat_edit_poin", page, u, penuh=False)
            notulen(page).locator("form").get_by_role("button", name="Batal").click()

        @adegan
        def rapat_chat(page, t, u):
            buka_rapat(page, t)
            buka_tanya(page, u)
            expect(page.get_by_text("Peringatan: tanpa sumber.")).to_be_visible(timeout=10000)
            foto("09_rapat_chat", page, u)

        @adegan
        def rapat_chat_mencari(page, t, u):
            buka_rapat(page, t, chat_tahan=True)
            buka_tanya(page, u)
            page.get_by_placeholder("Tulis pertanyaan...").fill("Berapa anggaran maksimal yang disepakati?")
            page.get_by_role("button", name="Kirim").click()
            expect(page.get_by_text("Mencari di rekaman...")).to_be_visible()
            page.wait_for_timeout(1300)
            foto("10_rapat_chat_mencari", page, u, penuh=False)
            t.lepas_tertahan()
            expect(page.get_by_text("Dijawab dalam").last).to_be_visible()

        @adegan
        def rapat_disetujui(page, t, u):
            buka_rapat(page, t)
            panel = notulen(page)
            # Tunggu notulen termuat dulu: di adegan kedua notulen sudah disetujui (tombolnya "Edit lagi")
            expect(panel.get_by_role("button", name=re.compile(r"^(Setujui|Edit lagi)$"))).to_be_visible(timeout=15000)
            if panel.get_by_role("button", name="Edit lagi").count():
                panel.get_by_role("button", name="Edit lagi").click()
            panel.get_by_role("button", name="Setujui").click()
            expect(panel.get_by_text("Disetujui", exact=True)).to_be_visible(timeout=15000)
            expect(page.get_by_role("status").filter(has_text="Notulen disetujui")).to_be_visible()
            cek_jam_disetujui(page, u)
            cek_tanggal_rapat(page, u)
            foto("11_rapat_disetujui", page, u)

        for i, nama in enumerate(("menunggu", "transkripsi", "indeks", "menyusun", "gagal"), start=12):
            def tahap(page, t, u, nama=nama, i=i):
                buka_rapat(page, t, rapat=nama)
                expect(page.locator("[data-tahap]")).to_have_count(3)
                page.wait_for_timeout(500)
                foto(f"{i}_rapat_{nama}", page, u)
            adegan(tahap)

        @adegan
        def indeks_ulang(page, t, u):
            buka_rapat(page, t, rapat="belum_diindeks")
            buka_tanya(page, u)
            page.get_by_role("button", name="Indeks ulang").click()
            expect(page.get_by_text("Indeks sedang dibuat ulang.")).to_be_visible()
            page.get_by_role("button", name="Indeks ulang").evaluate("e => e.scrollIntoView({block: 'center'})")
            foto("17_rapat_indeks_ulang_toast", page, u, penuh=False)

        @adegan
        def chat_semua(page, t, u):
            t.atur()
            page.goto(f"{BASE}/chat")
            expect(page.get_by_text("Dijawab dalam").first).to_be_visible(timeout=10000)
            foto("18_chat_semua", page, u)

        @adegan
        def chat_semua_kosong(page, t, u):
            t.atur(chat_kosong=True)
            page.goto(f"{BASE}/chat")
            expect(page.get_by_role("heading", name="Belum ada pertanyaan")).to_be_visible(timeout=10000)
            foto("19_chat_semua_kosong", page, u)

        @adegan
        def masuk(page, t, u):
            t.atur(belum_masuk=True)
            page.goto(f"{BASE}/")
            expect(page.get_by_role("button", name="Masuk")).to_be_visible(timeout=10000)
            g = page.evaluate("""() => {
                const f = document.querySelector('form').getBoundingClientRect();
                return [...document.querySelectorAll('main svg')].filter(s => s.getBoundingClientRect().width > 100)
                  .map(s => { const r = s.getBoundingClientRect();
                    let op = 1; for (let e = s; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity);
                    for (const x of s.querySelectorAll('rect')) op = Math.min(op, parseFloat(getComputedStyle(x).opacity));
                    return {tumpang: !(r.right <= f.left || r.left >= f.right || r.bottom <= f.top || r.top >= f.bottom),
                            opacity: op, kuning: [...s.querySelectorAll('rect.fill-kuning')].map(x => getComputedStyle(x).fill)}; });
            }""")
            cek(f"{u} Masuk: satu gelombang tampil, tidak tertutup kartu", len(g) == 1 and not g[0]["tumpang"], str(g))
            cek(f"{u} Masuk: gelombang tanpa transparansi, kuning padat #FFC24D",
                len(g) == 1 and g[0]["opacity"] == 1 and len(g[0]["kuning"]) >= 3
                and set(g[0]["kuning"]) == {"rgb(255, 194, 77)"})
            foto("20_masuk", page, u)
            page.get_by_label("Username").fill("notulis")
            page.get_by_label("Sandi").fill("sandi-salah")
            page.get_by_role("button", name="Masuk").click()
            expect(page.get_by_role("alert")).to_have_text("Username atau sandi salah.")
            foto("21_masuk_galat", page, u)

        @adegan
        def tidak_ada(page, t, u):
            t.atur()
            page.goto(f"{BASE}/halaman-yang-tidak-ada")
            expect(page.get_by_role("heading", name="Halaman tidak ditemukan")).to_be_visible()
            foto("22_404", page, u)

        for f in langkah:
            for u, (page, t) in halaman.items():
                try:
                    f(page, t, u)
                except Exception as e:  # lanjutkan adegan lain; dicatat sebagai gagal
                    cek(f"{u} {f.__name__}: adegan berjalan", False, f"{type(e).__name__}: {str(e)[:1500]}")
                    t.lepas_tertahan()

        # Perangkat yang zona waktunya bukan WIB: tanggal dan jam tetap menurut WIB
        zona_lain = "America/Los_Angeles"
        ctx = browser.new_context(viewport=UKURAN["desktop"], locale="id-ID", timezone_id=zona_lain)
        page = ctx.new_page()
        page.on("pageerror", lambda e: galat_js.append(f"{zona_lain}: {e}"))
        t = Tiruan(rid)
        page.route(lambda url: "/api/" in url and not url.endswith("/audio"), t)
        try:
            cek_tanggal_bawaan(page, t, f"zona perangkat {zona_lain}")
            buka_rapat(page, t)
            expect(notulen(page).get_by_text(re.compile(r"Disetujui pada"))).to_be_visible(timeout=15000)
            cek_tanggal_rapat(page, f"zona perangkat {zona_lain}")
            cek_jam_disetujui(page, f"zona perangkat {zona_lain}")
        except Exception as e:
            cek(f"zona perangkat {zona_lain}: adegan berjalan", False, f"{type(e).__name__}: {str(e)[:1500]}")
        ctx.close()
        browser.close()
    cek("tanpa error JavaScript", not galat_js, "; ".join(galat_js[:3]))


def main():
    argumen = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--server-saja" in sys.argv:
        rid = int(argumen[0]) if argumen else 1
        log_path = Path(tempfile.gettempdir()) / "server_tangkap_ui.log"
        with server_salinan(rid, log_path) as info:
            print(f"Server salinan dummy '{info['judul']}' di {BASE} (log: {log_path}). Ctrl+C untuk berhenti.",
                  flush=True)
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
        return
    out = Path(argumen[0]) if argumen else DATA_ASLI / "screenshot-ui"  # data/ tidak di-commit
    out.mkdir(parents=True, exist_ok=True)
    rid = int(argumen[1]) if len(argumen) > 1 else 1
    with server_salinan(rid, out / "server.log") as info:
        jalankan(out, rid, info)
    lulus = sum(ok for _, ok in hasil)
    print(f"\nHASIL: {lulus}/{len(hasil)} cek lulus; tangkapan layar di {out}")
    sys.exit(0 if lulus == len(hasil) else 1)


if __name__ == "__main__":
    main()
