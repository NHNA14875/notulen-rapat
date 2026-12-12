"""Uji UI ujung ke ujung chatbot (Fase 5) dengan Playwright + Microsoft Edge.

BUKAN bagian pytest biasa: butuh backend + frontend berjalan dan rapat DUMMY #1
(rapat persiapan seminar dari tests/buat_audio_dummy.py) yang sudah diindeks.
Jalankan di salinan folder data (DATA_DIR) agar data asli tidak berubah.

Mode:
- bawaan  : LLM sungguhan (memakai kuota Gemini, 3 panggilan).
- --tiruan: jawaban POST /api/chat diganti REKAMAN respons asli Gemini dari uji teknis rapat dummy
            (lihat LAPORAN.md Fase 5). Menguji frontend (tampilan, sumber, lompat audio, navigasi,
            laporan waktu tampil) tanpa memakai kuota. Backend chat diuji di tests/test_chatbot.py.

    python -m tests.e2e.uji_ui_chat --url http://localhost:5173 --rapat 1 --keluar <folder> [--tiruan]
"""
import argparse
import itertools
import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BATAS_MS = 300_000  # LLM bisa lambat

# Rekaman respons asli (gemini-3.8-flash, thinking LOW) untuk rapat dummy #1
_JUDUL = "dummy - rapat persiapan seminar"
REKAMAN = {
    "Berapa anggaran maksimal yang disepakati?": {
        "ditemukan": True, "tanpa_sumber": False, "waktu_server_detik": 30.35,
        "jawaban": "Anggaran maksimal yang disepakati adalah sebesar Rp6.500.000 dengan pengurangan biaya konsumsi.",
        "sumber": [{"rapat_id": 1, "judul": _JUDUL, "tanggal": "2026-12-12", "detik": 76.58, "status": "terbukti",
                    "skor": 100.0, "alasan": "",
                    "kutipan": "Kita sepakati anggaran maksimal Rp6.500.000 dan biaya konsumsi dikurangi"}]},
    "Siapa yang memegang publikasi Instagram?": {
        "ditemukan": True, "tanpa_sumber": False, "waktu_server_detik": 23.71,
        "jawaban": "Budi adalah orang yang memegang tanggung jawab untuk publikasi.",
        "sumber": [{"rapat_id": 1, "judul": _JUDUL, "tanggal": "2026-12-12", "detik": 101.04, "status": "terbukti",
                    "skor": 100.0, "alasan": "",
                    "kutipan": "Budi yang memegang publikasi, tetapi dia tidak hadir hari ini, nanti saya sampaikan."}]},
    "Berapa harga tiket masuk seminar?": {
        "ditemukan": False, "tanpa_sumber": False, "waktu_server_detik": 22.55,
        "jawaban": "Tidak ditemukan di rekaman.", "sumber": []},
}


def api(url: str, path: str):
    with urllib.request.urlopen(f"{url}/api{path}") as r:
        return json.load(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:5173")
    ap.add_argument("--rapat", type=int, default=1)
    ap.add_argument("--keluar", default=".")
    ap.add_argument("--tiruan", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    keluar = Path(a.keluar)
    keluar.mkdir(parents=True, exist_ok=True)
    hasil = []

    def cek(nama: str, kondisi: bool, info: str = "") -> None:
        hasil.append((nama, bool(kondisi)))
        print(f"[{'OK' if kondisi else 'GAGAL'}] {nama} {info}", flush=True)

    # Tunggu indeks latar selesai (server mengindeks rapat lama saat start)
    mulai = time.time()
    while not api(a.url, f"/rapat/{a.rapat}")["diindeks"]:
        if time.time() - mulai > 180:
            raise SystemExit("Rapat belum diindeks setelah 3 menit")
        time.sleep(2)
    cek("rapat lama diindeks otomatis saat server start", True, f"({time.time() - mulai:.0f} detik menunggu)")

    nomor = itertools.count(90001)
    terakhir: dict = {}  # respons tiruan terakhir + laporan waktu yang tertangkap

    def tangani_chat(route):
        if route.request.method != "POST":
            return route.continue_()
        badan = json.loads(route.request.post_data)
        data = {**REKAMAN[badan["pertanyaan"]], "id": next(nomor), "rapat_id": badan.get("rapat_id"),
                "pertanyaan": badan["pertanyaan"], "model": "rekaman/gemini-3.8-flash",
                "waktu_tampil_detik": None, "dibuat_pada": None}
        data["jawaban_dengan_sumber"] = data["jawaban"]
        terakhir.clear()
        terakhir.update(data)
        # Tanpa jeda buatan: time.sleep di handler sinkron memblokir thread pemeriksaan Playwright
        route.fulfill(json=data)

    def tangani_waktu(route):
        detik = json.loads(route.request.post_data)["detik"]
        terakhir["waktu_tampil_detik"] = detik
        route.fulfill(json={"waktu_tampil_detik": detik})

    def log_terakhir(rapat_id):
        if a.tiruan:
            return dict(terakhir)
        return api(a.url, f"/chat?rapat_id={rapat_id}" if rapat_id else "/chat")[-1]

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        if a.tiruan:
            page.route("**/api/chat", tangani_chat)
            page.route("**/api/chat/*/waktu", tangani_waktu)
            print("Mode tiruan: jawaban LLM = rekaman respons asli", flush=True)

        # --- Chat satu rapat ---
        page.goto(f"{a.url}/rapat/{a.rapat}")
        page.get_by_role("button", name="Tanya rapat ini").click()
        page.get_by_placeholder("Tulis pertanyaan...").fill("Berapa anggaran maksimal yang disepakati?")
        page.get_by_role("button", name="Kirim").click()
        if not a.tiruan:  # di mode tiruan jawaban datang seketika sehingga indikator tidak sempat terlihat
            expect(page.get_by_text("Mencari di rekaman...")).to_be_visible()
        expect(page.get_by_text("Dijawab dalam").last).to_be_visible(timeout=BATAS_MS)
        time.sleep(1)
        page.screenshot(path=keluar / "chat_1_rapat.png", full_page=True)
        log = log_terakhir(a.rapat)
        cek("jawaban tampil dan menyebut angka anggaran",
            "6.500.000" in page.locator("main").inner_text(), f"({log['jawaban']!r})")
        cek("sumber terverifikasi tampil", page.get_by_role("button", name="▶ menit 1:16").count() == 1
            if a.tiruan else any(s["status"] == "terbukti" for s in log["sumber"]))
        cek("waktu tampil dilaporkan ke server", log.get("waktu_tampil_detik") is not None
            and log["waktu_tampil_detik"] >= (0 if a.tiruan else log["waktu_server_detik"]),
            f"(tampil {log.get('waktu_tampil_detik')} s)")
        detik_sumber = next(s["detik"] for s in log["sumber"] if s["status"] == "terbukti")
        page.locator("button", has_text="menit").last.click()
        time.sleep(1)
        posisi = page.evaluate("document.querySelector('audio').currentTime")
        cek("klik sumber memutar audio di menit itu", abs(posisi - detik_sumber) < 2.5,
            f"(currentTime={posisi:.1f}, sumber={detik_sumber})")

        # --- Chat semua rapat ---
        page.goto(f"{a.url}/chat")
        page.get_by_placeholder("Tulis pertanyaan...").fill("Siapa yang memegang publikasi Instagram?")
        page.get_by_role("button", name="Kirim").click()
        expect(page.get_by_text("Dijawab dalam").last).to_be_visible(timeout=BATAS_MS)
        log = log_terakhir(None)
        cek("chat semua rapat menjawab dengan sumber + judul rapat", "Budi" in log["jawaban"] and log["sumber"]
            and page.get_by_role("button", name=f"▶ {log['sumber'][-1]['judul']} · menit").count() >= 1,
            f"({log['jawaban']!r})")
        page.screenshot(path=keluar / "chat_2_semua.png", full_page=True)
        page.locator("button", has_text="menit").last.click()
        page.wait_for_url(f"**/rapat/{log['sumber'][-1]['rapat_id']}?t=*")
        time.sleep(2)
        posisi = page.evaluate("document.querySelector('audio').currentTime")
        cek("sumber membuka rapat di menit itu", abs(posisi - log["sumber"][-1]["detik"]) < 2.5,
            f"(url={page.url}, currentTime={posisi:.1f})")

        page.goto(f"{a.url}/chat")
        page.get_by_placeholder("Tulis pertanyaan...").fill("Berapa harga tiket masuk seminar?")
        page.get_by_role("button", name="Kirim").click()
        expect(page.get_by_text("Dijawab dalam").last).to_be_visible(timeout=BATAS_MS)
        log = log_terakhir(None)
        cek("pertanyaan di luar rekaman → tidak ditemukan", log["jawaban"] == "Tidak ditemukan di rekaman."
            and not log["sumber"] and page.get_by_text("Tidak ditemukan di rekaman.").count() >= 1)
        page.screenshot(path=keluar / "chat_3_tidak_ditemukan.png", full_page=True)
        browser.close()

    gagal = [h for h in hasil if not h[1]]
    print(f"\n{len(hasil) - len(gagal)}/{len(hasil)} pemeriksaan lulus")
    raise SystemExit(1 if gagal else 0)


if __name__ == "__main__":
    main()
