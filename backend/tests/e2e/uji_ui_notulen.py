"""Uji UI ujung ke ujung halaman notulen (Fase 4) dengan Playwright + Microsoft Edge.

BUKAN bagian pytest biasa: butuh backend + frontend yang sedang berjalan, dan rapat DUMMY
yang notulennya masih draf. Jalankan di salinan folder data (DATA_DIR) agar data asli tidak berubah.

    python -m tests.e2e.uji_ui_notulen --url http://localhost:5173 --rapat 1 --keluar <folder>
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def api(url: str, path: str) -> dict:
    with urllib.request.urlopen(f"{url}/api{path}") as r:
        return json.load(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:5173")
    ap.add_argument("--rapat", type=int, default=1)
    ap.add_argument("--keluar", default=".")
    ap.add_argument("--detik-aktif", type=int, default=25)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    keluar = Path(a.keluar)
    keluar.mkdir(parents=True, exist_ok=True)
    hasil = []

    def cek(nama: str, kondisi: bool, info: str = "") -> None:
        hasil.append((nama, kondisi, info))
        print(f"[{'OK' if kondisi else 'GAGAL'}] {nama} {info}")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 1000}, accept_downloads=True)
        page.on("dialog", lambda d: d.accept())
        page.goto(f"{a.url}/rapat/{a.rapat}")
        panel = page.locator("section", has=page.get_by_role("heading", name="Notulen", exact=True))
        expect(panel.get_by_role("button", name="Setujui")).to_be_visible(timeout=15000)
        page.screenshot(path=keluar / "1_draf.png", full_page=True)
        time.sleep(1)
        n = api(a.url, f"/rapat/{a.rapat}/notulen")
        cek("dibuka_pertama_pada tercatat saat halaman dibuka", n["dibuka_pertama_pada"] is not None)

        # Klik menit → audio lompat dan transkrip disorot
        panel.get_by_role("button", name="▶ 1:16").first.click()
        time.sleep(0.8)
        posisi = page.evaluate("document.querySelector('audio').currentTime")
        cek("klik ▶ 1:16 memindahkan audio", 75.5 < posisi < 78, f"(currentTime={posisi:.2f})")
        sorot = page.locator("li.bg-yellow-100")
        cek("transkrip menyorot segmen yang sama", "Kita sepakati anggaran" in sorot.inner_text())

        # Edit penanggung jawab tugas
        li = panel.locator("li", has_text="Merevisi rincian anggaran")
        li.get_by_role("button", name="Edit").click()
        page.screenshot(path=keluar / "2_form_edit.png", full_page=False)
        li.get_by_label("Penanggung jawab").fill("Ardi")
        li.get_by_role("button", name="Simpan").click()
        expect(panel.get_by_text("Tersimpan")).to_be_visible()
        cek("edit penanggung jawab tersimpan", "Ardi" in panel.locator("li", has_text="Merevisi rincian anggaran").inner_text())

        # Hapus poin penting tentang Budi
        jumlah_awal = panel.locator("li", has_text="Budi").count()
        panel.locator("li", has_text="Budi").first.get_by_role("button", name="Hapus").click()
        expect(panel.locator("li", has_text="Budi")).to_have_count(jumlah_awal - 1)
        cek("hapus poin", True)

        # Tambah keputusan; menit diambil dari posisi audio
        panel.get_by_role("button", name="▶ 1:56").first.click()
        panel.get_by_role("button", name="+ Tambah keputusan").click()
        form = panel.locator("form")
        form.get_by_label("Isi poin (bahasa Indonesia)").fill("Keputusan tambahan dari uji UI (dummy)")
        form.get_by_label("Kutipan dari transkrip (bahasa asli, opsional)").fill("Setuju, kita pakai Google Form saja.")
        form.get_by_role("button", name="Pakai posisi audio saat ini").click()
        form.get_by_role("button", name="Simpan").click()
        baru = panel.locator("li", has_text="Keputusan tambahan dari uji UI")
        expect(baru).to_be_visible()
        cek("poin tambahan notulis terverifikasi otomatis",
            "terbukti" in baru.inner_text() and "ditambah notulis" in baru.inner_text())

        # Edit ringkasan
        panel.locator("section", has=page.get_by_role("heading", name="Ringkasan")).get_by_role("button", name="Edit").click()
        ta = panel.locator("textarea")
        ta.fill(ta.input_value() + " (ringkasan diedit uji UI)")
        panel.get_by_role("button", name="Simpan").click()
        expect(panel.get_by_text("(ringkasan diedit uji UI)")).to_be_visible()
        cek("edit ringkasan", True)

        # Aktivitas notulis selama beberapa detik (gerak mouse) → waktu aktif bertambah
        sebelum = api(a.url, f"/rapat/{a.rapat}/notulen")["durasi_aktif_detik"]
        for i in range(a.detik_aktif // 2):
            page.mouse.move(200 + i * 10, 300 + (i % 5) * 20)
            time.sleep(2)
        page.screenshot(path=keluar / "3_setelah_edit.png", full_page=True)

        panel.get_by_role("button", name="Setujui").click()
        expect(panel.get_by_text("Disetujui", exact=True)).to_be_visible()
        page.screenshot(path=keluar / "4_disetujui.png", full_page=True)
        n = api(a.url, f"/rapat/{a.rapat}/notulen")
        cek("status disetujui", n["status"] == "disetujui")
        tambahan = n["durasi_aktif_detik"] - sebelum
        cek("waktu aktif tercatat", a.detik_aktif - 6 <= tambahan <= a.detik_aktif + 15,
            f"(bertambah {tambahan:.1f} detik selama ±{a.detik_aktif} detik aktivitas; total "
            f"{n['durasi_aktif_detik']:.1f} detik, sejak dibuka {n['durasi_total_detik']:.1f} detik)")
        s = n["statistik_koreksi"]
        cek("statistik koreksi", s["diedit"] >= 1 and s["dihapus"] >= 1 and s["ditambah_notulis"] >= 1, str(s))

        for fmt in ("docx", "pdf"):
            with page.expect_download() as unduh:
                panel.get_by_role("link", name=f"Unduh {fmt.upper()}").click()
            d = unduh.value
            tujuan = keluar / d.suggested_filename
            d.save_as(tujuan)
            cek(f"unduh {fmt}", tujuan.stat().st_size > 2000, f"({tujuan.name}, {tujuan.stat().st_size} byte)")
        browser.close()

    gagal = [h for h in hasil if not h[1]]
    print(f"\n{len(hasil) - len(gagal)}/{len(hasil)} pemeriksaan lulus")
    raise SystemExit(1 if gagal else 0)


if __name__ == "__main__":
    main()
