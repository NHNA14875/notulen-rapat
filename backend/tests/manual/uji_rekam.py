r"""Uji browser fitur REKAM LANGSUNG di desktop 1366 px dan HP 390 px, dengan mikrofon TIRUAN. TANPA kuota LLM.

- Mikrofon tiruan Chromium (--use-fake-device-for-media-stream) memutar 40 detik pertama rekaman rapat DUMMY
  (data/audio, rapat yang judulnya diawali "dummy") sebagai suara mikrofon.
- Server mode produksi di DATA_DIR sementara (port bawaan 8016) dengan LLM TIRUAN dan STT lokal
  (tests/manual/server_llm_tiruan.py): hasil rekaman diproses lewat alur asli (unggah → ffmpeg → Whisper lokal
  → indeks → notulen) tanpa memanggil Groq/Gemini. Butuh `npm run build` dan GPU/CPU untuk Whisper lokal.
- Yang diperiksa: izin peserta wajib, pilih mikrofon, durasi, meter level suara, jeda/lanjut/berhenti,
  penyimpanan bertahap di IndexedDB, Wake Lock, peringatan sebelum menutup tab dan sebelum pindah halaman,
  putar ulang, unggah + proses, pemulihan setelah tab crash/tertutup, buang rekaman, izin mikrofon ditolak,
  halaman bukan localhost/HTTPS, dan peringatan mikrofon sunyi. Tangkapan layar di data/screenshot-ui/.

    cd backend
    .\.venv\Scripts\python.exe -m tests.manual.uji_rekam [folder_keluaran] [id_rapat_dummy]
"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

from app import waktu
from app.audio import cari_ffmpeg

BACKEND = Path(__file__).resolve().parents[2]
DATA_ASLI = BACKEND.parent / "data"
PORT = int(os.environ.get("PORT_UJI", "8016"))
BASE = f"http://localhost:{PORT}"
HOST_TIDAK_AMAN = "rekam.uji"  # dipetakan ke 127.0.0.1; http:// + bukan localhost = konteks tidak aman
UKURAN = {"desktop": {"width": 1366, "height": 900}, "hp": {"width": 390, "height": 844}}
KATA_KLIP = ("seminar", "rapat", "agenda", "anggaran", "pembicara", "mahasiswa", "pagi")  # isi 40 detik pertama
hasil = []

BACA_IDB = """async () => {
  const ada = (await indexedDB.databases()).some((d) => d.name === 'notulen-berbukti-rekaman');
  if (!ada) return { sesi: [], potongan: 0 };  // jangan membuat DB kosong (versi 1 tanpa tabel)
  return await new Promise((ok, gagal) => {
    const req = indexedDB.open('notulen-berbukti-rekaman');
    req.onerror = () => gagal(req.error);
    req.onsuccess = () => {
      const db = req.result, tx = db.transaction(['sesi', 'potongan'], 'readonly');
      const s = tx.objectStore('sesi').getAll(), p = tx.objectStore('potongan').count();
      tx.oncomplete = () => { db.close(); ok({ sesi: s.result.map((x) => ({ status: x.status, jumlah: x.jumlah,
        ukuran: x.ukuran, durasi_ms: x.durasi_ms, mikrofon: x.mikrofon, ekstensi: x.ekstensi })), potongan: p.result }); };
    };
  });
}"""


def cek(nama, ok, info=""):
    hasil.append((nama, bool(ok)))
    print(("LULUS " if ok else "GAGAL ") + nama + (f" — {info}" if info else ""), flush=True)


def siapkan_audio(tmp: Path, rapat_id: int) -> tuple[Path, Path]:
    """40 detik pertama rekaman rapat DUMMY → WAV 48 kHz mono untuk mikrofon tiruan, dan WAV sunyi (dummy)."""
    db = sqlite3.connect(DATA_ASLI / "notulen.db")
    judul, wav = db.execute("select judul, path_wav from rapat where id=?", (rapat_id,)).fetchone()
    db.close()
    if not judul.lower().startswith("dummy"):
        raise SystemExit(f"Rapat {rapat_id} bukan rapat dummy ('{judul}'). Uji ini hanya memakai data dummy.")
    keluar = tmp / "mikrofon_tiruan_dummy.wav"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-i", str(DATA_ASLI / "audio" / wav), "-t", "40",
                    "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(keluar)], check=True)
    sunyi = tmp / "mikrofon_sunyi_dummy.wav"
    subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                    "-t", "30", "-c:a", "pcm_s16le", str(sunyi)], check=True)
    return keluar, sunyi


def matikan_browser(profil: Path) -> int:
    """Matikan paksa semua proses Edge yang memakai profil ini: simulasi browser crash (tanpa pagehide/unload)."""
    skrip = (f"$p = @(Get-CimInstance Win32_Process | Where-Object {{ $_.Name -eq 'msedge.exe' -and "
             f"$_.CommandLine -like '*{profil.name}*' }}); "
             "$p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; $p.Count")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", skrip], capture_output=True, text=True, timeout=60)
    return int((r.stdout.strip() or "0").splitlines()[-1])


def tunggu_proses(rid: int, batas=180) -> dict:
    mulai = time.time()
    while time.time() - mulai < batas:
        r = httpx.get(f"{BASE}/api/rapat/{rid}", timeout=5).json()
        if r["status"] in ("selesai", "gagal"):
            return r
        time.sleep(1)
    raise AssertionError(f"Rapat {rid} tidak selesai diproses dalam {batas} detik")


def jalankan(out: Path, wav: Path, wav_sunyi: Path, tmp: Path):
    galat_js = []

    # Izin mikrofon: --use-fake-ui-for-media-stream menyetujui permintaan izin seperti pengguna menekan Izinkan.
    # Opsi `permissions` Playwright TIDAK dipakai untuk itu: lewat CDP Browser.grantPermissions izin lain
    # (termasuk Wake Lock) ikut ditolak. Browser tanpa flag itu menolak permintaan izin mikrofon.
    def argumen_browser(berkas_audio, izin_otomatis=True):
        return (["--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={berkas_audio}",
                 f"--host-resolver-rules=MAP {HOST_TIDAK_AMAN} 127.0.0.1"]
                + (["--use-fake-ui-for-media-stream"] if izin_otomatis else []))

    def browser_baru(pw, berkas_audio, izin_otomatis=True):
        return pw.chromium.launch(channel="msedge", headless=True, args=argumen_browser(berkas_audio, izin_otomatis))

    def konteks(browser, u, hanya_izin=None):
        """hanya_izin: daftar izin yang diberikan; semua izin lain DITOLAK (perilaku CDP grantPermissions)."""
        opsi = dict(viewport=UKURAN[u], device_scale_factor=1, locale="id-ID", is_mobile=(u == "hp"), has_touch=(u == "hp"))
        if hanya_izin is not None:
            opsi["permissions"] = hanya_izin
        return browser.new_context(**opsi)

    def halaman(ctx, u):
        page = ctx.new_page()
        page.on("pageerror", lambda e: galat_js.append(f"{u}: {e}"))
        return page

    def foto(page, u, nama, elemen=None):
        page.evaluate("document.fonts.ready")
        page.mouse.move(1, UKURAN[u]["height"] - 2)
        page.wait_for_timeout(300)
        lebar = page.evaluate("document.documentElement.scrollWidth")
        cek(f"{u} {nama}: tanpa geser horizontal", lebar <= UKURAN[u]["width"], f"scrollWidth {lebar}")
        if elemen is not None:
            elemen.scroll_into_view_if_needed()
            elemen.screenshot(path=out / f"{u}_{nama}.png", animations="disabled")
        else:
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=out / f"{u}_{nama}.png", full_page=True, animations="disabled")

    def form(page):
        return page.locator("form", has=page.get_by_role("heading", name="Unggah rekaman rapat"))

    def panel(page):
        return page.locator("[data-tahap-rekam]")

    def buka_rekam(page, url=BASE):
        page.goto(f"{url}/")
        page.get_by_role("group", name="Sumber rekaman").get_by_role("button", name="Rekam langsung").click()

    def durasi_ms(page):
        return int(page.get_by_role("timer").get_attribute("data-durasi-ms"))

    def tunggu_durasi(page, ms, batas=30):
        mulai = time.time()
        while durasi_ms(page) < ms:
            assert time.time() - mulai < batas, f"durasi tidak mencapai {ms} ms"
            page.wait_for_timeout(250)

    def level_maks(page, detik=3.0):
        nilai = []
        for _ in range(int(detik / 0.15)):
            nilai.append(float(page.locator("[data-meter-suara]").first.get_attribute("data-level")))
            page.wait_for_timeout(150)
        return max(nilai)

    def setujui_izin(page):
        page.get_by_role("checkbox", name=re.compile("Izin peserta")).check()

    def mulai_rekam(page):
        setujui_izin(page)
        page.get_by_role("button", name="Mulai merekam").click()
        expect(panel(page)).to_have_attribute("data-tahap-rekam", "merekam", timeout=10000)

    def isi_data_dan_unggah(page, u, judul):
        f = form(page)
        f.get_by_label("Judul rapat").fill(judul)
        f.get_by_label("Jenis rapat").select_option("kampus")
        f.get_by_role("button", name="Unggah dan proses").click()
        page.wait_for_url(re.compile(r"/rapat/\d+$"), timeout=30000)
        return int(page.url.rsplit("/", 1)[1])

    def cek_diproses(page, u, label, rid, durasi_rekam_ms):
        r = tunggu_proses(rid)
        cek(f"{u} {label}: diproses sampai selesai (alur sama dengan unggah file)", r["status"] == "selesai",
            f"status {r['status']}: {r.get('pesan', '')[:120]}")
        cek(f"{u} {label}: nama berkas rekaman-YYYY-MM-DD-HHMM.webm (jam WIB)",
            re.fullmatch(rf"rekaman-{waktu.hari_ini()}-\d{{4}}\.webm", r.get("nama_file_asli", "")),
            r.get("nama_file_asli"))
        selisih = abs((r.get("durasi_detik") or 0) - durasi_rekam_ms / 1000)
        cek(f"{u} {label}: durasi audio di server ≈ durasi rekaman", selisih <= 2.5,
            f"server {r.get('durasi_detik')} s, rekaman {durasi_rekam_ms / 1000:.1f} s")
        segmen = httpx.get(f"{BASE}/api/rapat/{rid}/transkrip", timeout=5).json()
        teks = " ".join(s["teks"] for s in segmen).lower()
        cek(f"{u} {label}: transkrip Whisper berisi ucapan dari mikrofon", any(k in teks for k in KATA_KLIP),
            teks[:140])
        n = httpx.get(f"{BASE}/api/rapat/{rid}/notulen", params={"draf": "true"}, timeout=5).json()
        cek(f"{u} {label}: notulen dari LLM TIRUAN (tanpa kuota)", n.get("isi", {}).get("meta", {}).get("model") == "tiruan/uji-rekam"
            or "LLM tiruan" in n.get("isi", {}).get("ringkasan", ""), str(n.get("isi", {}).get("meta", {}))[:120])
        expect(page.get_by_role("heading", name=re.compile("dummy - uji"))).to_be_visible()

    with sync_playwright() as pw:
        browser = browser_baru(pw, wav)
        browser_tolak = browser_baru(pw, wav, izin_otomatis=False)  # pengguna menolak izin mikrofon
        for u in UKURAN:
            print(f"\n== {u} ==", flush=True)
            ctx = konteks(browser, u)
            page = halaman(ctx, u)

            # 1. Mode rekam: izin peserta wajib, pilih mikrofon, cek level
            buka_rekam(page)
            mulai_btn = page.get_by_role("button", name="Mulai merekam")
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "siap")
            cek(f"{u}: Mulai merekam nonaktif sebelum izin peserta dicentang", mulai_btn.is_disabled())
            foto(page, u, "23_rekam_awal")
            setujui_izin(page)
            cek(f"{u}: Mulai merekam aktif setelah izin peserta dicentang", mulai_btn.is_enabled())
            page.get_by_role("button", name="Cek mikrofon").click()
            expect(page.get_by_role("button", name="Mikrofon aktif")).to_be_visible(timeout=10000)
            pilihan = page.locator("#pilih-mikrofon option").all_inner_texts()
            cek(f"{u}: daftar mikrofon bernama setelah izin diberikan", "Fake Audio Input 2" in pilihan, str(pilihan))
            page.locator("#pilih-mikrofon").select_option(label="Fake Audio Input 2")
            lv = level_maks(page)
            cek(f"{u}: meter level bergerak saat cek mikrofon", lv > 0.2, f"level maks {lv:.2f}")
            foto(page, u, "23b_rekam_cek_mikrofon", form(page))

            # 2. Merekam: durasi, level, IndexedDB, Wake Lock
            page.get_by_role("button", name="Mulai merekam").click()
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "merekam", timeout=10000)
            tunggu_durasi(page, 7000)
            lv = level_maks(page, 2)
            cek(f"{u}: meter level gelombang bergerak saat merekam", lv > 0.2, f"level maks {lv:.2f}")
            idb = page.evaluate(BACA_IDB)
            s = idb["sesi"][0] if idb["sesi"] else {}
            cek(f"{u}: potongan tersimpan bertahap di IndexedDB saat masih merekam",
                s.get("status") == "merekam" and s.get("jumlah", 0) >= 1 and idb["potongan"] >= 1, str(idb))
            cek(f"{u}: mikrofon pilihan dipakai", s.get("mikrofon") == "Fake Audio Input 2", s.get("mikrofon"))
            cek(f"{u}: layar dijaga tetap menyala (Wake Lock)", panel(page).get_attribute("data-layar") == "aktif",
                panel(page).get_attribute("data-layar"))
            cek(f"{u}: pilihan Unggah file dikunci selama merekam",
                page.get_by_role("button", name="Unggah file").is_disabled())
            foto(page, u, "24_rekam_berjalan", form(page))

            # 3. Peringatan sebelum menutup tab dan sebelum pindah halaman
            dialog = []

            def tolak(d):
                dialog.append(d.type)
                d.dismiss()

            page.on("dialog", tolak)
            page.close(run_before_unload=True)
            page.wait_for_timeout(800)
            cek(f"{u}: peringatan sebelum menutup tab saat merekam", "beforeunload" in dialog and not page.is_closed(),
                str(dialog))
            page.get_by_role("link", name="Tanya semua rapat").click()
            page.wait_for_timeout(500)
            cek(f"{u}: konfirmasi sebelum pindah halaman saat merekam; batal = tetap merekam",
                "confirm" in dialog and page.url.rstrip("/") == BASE
                and panel(page).get_attribute("data-tahap-rekam") == "merekam", f"{dialog} {page.url}")
            page.remove_listener("dialog", tolak)

            # 4. Jeda dan lanjut
            page.get_by_role("button", name="Jeda").click()
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "jeda")
            d1 = durasi_ms(page)
            page.wait_for_timeout(2500)
            d2 = durasi_ms(page)
            cek(f"{u}: durasi berhenti saat dijeda", abs(d2 - d1) < 300, f"{d1} → {d2} ms")
            foto(page, u, "25_rekam_jeda", form(page))
            page.get_by_role("button", name="Lanjut").click()
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "merekam")
            page.wait_for_timeout(3000)
            cek(f"{u}: durasi berjalan lagi setelah dilanjutkan", durasi_ms(page) >= d2 + 2500, f"{durasi_ms(page)} ms")

            # 5. Berhenti → putar ulang → isi data → unggah
            page.get_by_role("button", name="Berhenti").click()
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "selesai", timeout=15000)
            audio = page.locator("audio")
            page.wait_for_function("() => Number.isFinite(document.querySelector('audio').duration)", timeout=15000)
            durasi_audio = audio.evaluate("a => a.duration")
            teks_durasi = panel(page).inner_text()
            m = re.search(r"Durasi (\d+):(\d{2})", teks_durasi)
            durasi_rekam = (int(m[1]) * 60 + int(m[2])) * 1000 if m else 0
            cek(f"{u}: putar ulang: durasi audio terbaca (bukan Infinity) dan sesuai durasi rekaman",
                abs(durasi_audio - durasi_rekam / 1000) <= 1.5, f"audio {durasi_audio:.1f} s, rekaman {durasi_rekam / 1000} s")
            audio.evaluate("a => { a.muted = true; return a.play() }")
            page.wait_for_timeout(1200)
            cek(f"{u}: putar ulang berjalan", audio.evaluate("a => a.currentTime") > 0.3)
            audio.evaluate("a => a.pause()")
            idb = page.evaluate(BACA_IDB)
            cek(f"{u}: sesi ditandai selesai di IndexedDB sampai diunggah",
                [x["status"] for x in idb["sesi"]] == ["selesai"], str(idb))
            tgl = form(page).get_by_label("Tanggal").input_value()
            cek(f"{u}: data rapat diisi setelah berhenti; tanggal bawaan = hari ini (WIB)", tgl == waktu.hari_ini(), tgl)
            form(page).get_by_label("Judul rapat").fill(f"dummy - uji rekam langsung ({u})")
            foto(page, u, "26_rekam_selesai", form(page))
            durasi_tepat = int(round(durasi_audio * 1000))
            if u == "desktop":
                # Unggah gagal (server/jaringan putus): pesan galat, rekaman tetap ada dan bisa diunggah lagi
                def unggah_gagal(route):
                    if route.request.method == "POST":
                        route.fulfill(status=503, content_type="application/json",
                                      body='{"detail": "dummy: server sedang tidak tersedia"}')
                    else:
                        route.continue_()
                page.route("**/api/rapat", unggah_gagal)
                f = form(page)
                f.get_by_label("Jenis rapat").select_option("kampus")
                f.get_by_role("button", name="Unggah dan proses").click()
                galat = f.get_by_role("alert").filter(has_text="dummy: server sedang tidak tersedia")
                expect(galat).to_be_visible(timeout=10000)
                idb = page.evaluate(BACA_IDB)
                cek(f"{u}: unggah gagal → pesan galat, rekaman tetap di halaman dan IndexedDB, tombol unggah aktif lagi",
                    [x["status"] for x in idb["sesi"]] == ["selesai"]
                    and "Rekaman masih tersimpan" in galat.inner_text()
                    and panel(page).get_attribute("data-tahap-rekam") == "selesai"
                    and f.get_by_role("button", name="Unggah dan proses").is_enabled(), galat.inner_text())
                foto(page, u, "26b_rekam_unggah_gagal", form(page))
                page.unroute("**/api/rapat")
            rid = isi_data_dan_unggah(page, u, f"dummy - uji rekam langsung ({u})")
            cek(f"{u}: salinan di IndexedDB dihapus setelah berhasil diunggah", page.evaluate(BACA_IDB)["sesi"] == [])
            cek_diproses(page, u, "rekaman", rid, durasi_tepat)
            expect(page.locator("[data-tahap]")).to_have_count(3)
            page.wait_for_timeout(500)
            foto(page, u, "27_rekam_diproses")
            page.close()

            # 6. Browser crash (desktop) / tab ditutup paksa (HP) saat merekam → pulihkan → unggah
            if u == "desktop":
                # Profil tetap agar IndexedDB masih ada setelah browser dibuka lagi; semua proses Edge dimatikan paksa
                profil = tmp / "profil_crash_dummy"
                opsi = dict(channel="msedge", headless=True, args=argumen_browser(wav), viewport=UKURAN[u],
                            device_scale_factor=1, locale="id-ID")
                ctx_crash = pw.chromium.launch_persistent_context(str(profil), **opsi)
                page = halaman(ctx_crash, u)
                buka_rekam(page)
                mulai_rekam(page)
                tunggu_durasi(page, 11000)
                idb = page.evaluate(BACA_IDB)
                tersimpan_ms = idb["sesi"][0]["durasi_ms"] if idb["sesi"] else 0
                jumlah = matikan_browser(profil)
                cek(f"{u}: proses browser dimatikan paksa saat merekam (simulasi crash)", jumlah > 0, f"{jumlah} proses")
                try:
                    ctx_crash.close()
                except Exception:
                    pass  # koneksi ke browser memang sudah putus
                ctx_crash = pw.chromium.launch_persistent_context(str(profil), **opsi)
                page = halaman(ctx_crash, u)
                cara = "browser crash"
            else:
                ctx_crash = None
                page = halaman(ctx, u)
                buka_rekam(page)
                mulai_rekam(page)
                tunggu_durasi(page, 11000)
                idb = page.evaluate(BACA_IDB)
                tersimpan_ms = idb["sesi"][0]["durasi_ms"] if idb["sesi"] else 0
                page.close()  # tanpa beforeunload, tanpa tombol Berhenti
                page = halaman(ctx, u)
                cara = "tab ditutup paksa"
            page.goto(f"{BASE}/")
            tawaran = page.locator("[data-pemulihan-rekam]")
            expect(tawaran).to_be_visible(timeout=10000)
            cek(f"{u}: setelah {cara}, halaman menawarkan pemulihan rekaman", tawaran.get_by_role("listitem").count() == 1)
            foto(page, u, "28_rekam_pulihkan", form(page))
            tawaran.get_by_role("button", name=re.compile("^Pulihkan rekaman")).click()
            expect(panel(page)).to_have_attribute("data-tahap-rekam", "selesai", timeout=10000)
            cek(f"{u}: rekaman dipulihkan dan siap diputar", "Rekaman dipulihkan" in panel(page).inner_text())
            page.wait_for_function("() => Number.isFinite(document.querySelector('audio').duration)", timeout=15000)
            durasi_pulih = page.locator("audio").evaluate("a => a.duration")
            cek(f"{u}: rekaman pulihan utuh sampai potongan terakhir yang tersimpan (≥ 5 detik)",
                durasi_pulih >= 5 and abs(durasi_pulih - tersimpan_ms / 1000) <= 6,
                f"audio {durasi_pulih:.1f} s, tersimpan {tersimpan_ms / 1000:.1f} s sebelum {cara}")
            rid = isi_data_dan_unggah(page, u, f"dummy - uji pulihkan rekaman ({u})")
            cek(f"{u}: salinan pulihan dihapus dari IndexedDB setelah diunggah", page.evaluate(BACA_IDB)["sesi"] == [])
            cek_diproses(page, u, "rekaman pulihan", rid, int(round(durasi_pulih * 1000)))
            page.close()
            if ctx_crash:
                ctx_crash.close()

            # 7. Buang rekaman (desktop saja)
            if u == "desktop":
                page = halaman(ctx, u)
                buka_rekam(page)
                mulai_rekam(page)
                tunggu_durasi(page, 3000)
                page.get_by_role("button", name="Berhenti").click()
                expect(panel(page)).to_have_attribute("data-tahap-rekam", "selesai", timeout=15000)
                page.once("dialog", lambda d: d.accept())
                page.get_by_role("button", name="Buang dan rekam ulang").click()
                expect(panel(page)).to_have_attribute("data-tahap-rekam", "siap")
                cek(f"{u}: rekaman dibuang dari IndexedDB", page.evaluate(BACA_IDB)["sesi"] == [])
                page.close()

            # 8. Halaman bukan localhost/HTTPS
            page = halaman(ctx, u)
            buka_rekam(page, f"http://{HOST_TIDAK_AMAN}:{PORT}")
            masalah = page.locator("[data-masalah-rekam]")
            expect(masalah).to_be_visible(timeout=10000)
            cek(f"{u}: pesan jelas bila halaman bukan localhost/HTTPS",
                masalah.get_attribute("data-masalah-rekam") == "tidak_aman"
                and f"http://{HOST_TIDAK_AMAN}:{PORT}" in masalah.inner_text()
                and page.get_by_role("button", name="Mulai merekam").count() == 0, masalah.inner_text()[:120])
            foto(page, u, "30_rekam_tidak_aman", form(page))
            page.close()
            ctx.close()

            # 9. Izin mikrofon ditolak
            ctx = konteks(browser_tolak, u)
            page = halaman(ctx, u)
            buka_rekam(page)
            setujui_izin(page)
            page.get_by_role("button", name="Mulai merekam").click()
            g = page.locator("[data-galat-rekam]")
            expect(g).to_be_visible(timeout=10000)
            cek(f"{u}: pesan jelas bila izin mikrofon ditolak", g.inner_text().startswith("Izin mikrofon ditolak."),
                g.inner_text()[:80])
            cek(f"{u}: setelah ditolak kembali ke tahap siap", panel(page).get_attribute("data-tahap-rekam") == "siap")
            foto(page, u, "29_rekam_izin_ditolak", form(page))
            ctx.close()

            # 10. Browser menolak Wake Lock (desktop): perekaman tetap jalan, pesan cadangan tampil
            if u == "desktop":
                ctx = konteks(browser, u, hanya_izin=["microphone"])
                page = halaman(ctx, u)
                buka_rekam(page)
                mulai_rekam(page)
                tunggu_durasi(page, 6000)
                cek(f"{u}: Wake Lock ditolak browser → tetap merekam dan ada pesan untuk mengatur layar",
                    panel(page).get_attribute("data-layar") == "ditolak"
                    and "Atur layar agar tidak mati otomatis" in panel(page).inner_text(),
                    panel(page).get_attribute("data-layar"))
                teks_panel = panel(page).inner_text()
                cek(f"{u}: nama mikrofon yang merekam tampil walau memilih Bawaan sistem",
                    "Fake" in teks_panel, teks_panel.splitlines()[-3:])
                foto(page, u, "24b_rekam_layar_ditolak", form(page))
                page.get_by_role("button", name="Berhenti").click()
                expect(panel(page)).to_have_attribute("data-tahap-rekam", "selesai", timeout=15000)
                page.once("dialog", lambda d: d.accept())
                page.get_by_role("button", name="Buang dan rekam ulang").click()
                expect(panel(page)).to_have_attribute("data-tahap-rekam", "siap")
                ctx.close()
        browser.close()
        browser_tolak.close()

        # 11. Mikrofon sunyi → peringatan (desktop)
        browser = browser_baru(pw, wav_sunyi)
        ctx = konteks(browser, "desktop")
        page = halaman(ctx, "desktop")
        buka_rekam(page)
        mulai_rekam(page)
        peringatan = page.get_by_role("status").filter(has_text="Tidak ada suara yang tertangkap")
        expect(peringatan).to_be_visible(timeout=15000)
        cek("desktop: peringatan bila mikrofon tidak menangkap suara", durasi_ms(page) >= 7500, f"{durasi_ms(page)} ms")
        foto(page, "desktop", "31_rekam_sunyi", form(page))
        page.get_by_role("button", name="Berhenti").click()
        expect(panel(page)).to_have_attribute("data-tahap-rekam", "selesai", timeout=15000)
        browser.close()
    cek("tanpa error JavaScript", not galat_js, "; ".join(galat_js[:3]))


def main():
    argumen = sys.argv[1:]
    out = Path(argumen[0]) if argumen else DATA_ASLI / "screenshot-ui"  # data/ tidak di-commit
    out.mkdir(parents=True, exist_ok=True)
    rapat_id = int(argumen[1]) if len(argumen) > 1 else 1
    tmp = Path(tempfile.mkdtemp(prefix="uji_rekam_"))
    data_dir = tmp / "data"
    data_dir.mkdir()
    pakai_asli = DATA_ASLI / "penggunaan_llm.jsonl"
    baris_asli = len(pakai_asli.read_text("utf-8").splitlines()) if pakai_asli.exists() else 0
    env = {**os.environ, "APP_MODE": "produksi", "DATA_DIR": str(data_dir), "AUTH_AKTIF": "false", "SECRET_KEY": "",
           "PEMANASAN_EMBEDDING": "false", "PYTHONIOENCODING": "utf-8"}
    server = None
    try:
        wav, wav_sunyi = siapkan_audio(tmp, rapat_id)
        subprocess.run([sys.executable, "-c", "from app.db import init_db; init_db()"], cwd=BACKEND, env=env, check=True)
        log = open(out / "server_uji_rekam.log", "w", encoding="utf-8")
        server = subprocess.Popen([sys.executable, "-m", "tests.manual.server_llm_tiruan", "--port", str(PORT)],
                                  cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            try:
                h = httpx.get(f"{BASE}/api/health", timeout=1)
                if h.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.5)
        else:
            raise SystemExit("Server uji tidak menyala; lihat server_uji_rekam.log")
        cek("server uji: STT lokal (bukan cloud)", h.json().get("stt_provider") == "local", h.json().get("stt_provider"))
        jalankan(out, wav, wav_sunyi, tmp)
        pakai_uji = data_dir / "penggunaan_llm.jsonl"
        cek("kuota LLM: tidak ada pemakaian token tercatat di server uji",
            not pakai_uji.exists() or not pakai_uji.read_text("utf-8").strip())
        baris_kini = len(pakai_asli.read_text("utf-8").splitlines()) if pakai_asli.exists() else 0
        cek("kuota LLM: catatan pemakaian data asli tidak bertambah", baris_kini == baris_asli,
            f"{baris_asli} → {baris_kini} baris")
    finally:
        if server:
            server.terminate()
            server.wait(timeout=20)
        for _ in range(20):  # Windows: berkas bisa masih terkunci sesaat setelah server berhenti
            shutil.rmtree(tmp, ignore_errors=True)
            if not tmp.exists():
                break
            time.sleep(0.5)
    lulus = sum(ok for _, ok in hasil)
    print(f"\nHASIL: {lulus}/{len(hasil)} cek lulus; tangkapan layar di {out}")
    sys.exit(0 if lulus == len(hasil) else 1)


if __name__ == "__main__":
    main()
