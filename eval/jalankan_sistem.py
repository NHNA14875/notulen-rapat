r"""Uji B (sistem): proses semua rekaman uji dan jawab pertanyaan uji lewat aplikasi yang sedang berjalan.

Aplikasi harus menyala dulu (run_dev.ps1 atau run_prod.ps1). Skrip memakai API yang sama dengan halaman web,
jadi waktu proses, waktu tunggu batas Groq, dan riwayat chat tercatat seperti pemakaian biasa.

    backend\.venv\Scripts\python.exe eval\jalankan_sistem.py proses   # unggah rekaman data/uji → transkrip → notulen
    backend\.venv\Scripts\python.exe eval\jalankan_sistem.py tanya    # jawab pertanyaan.csv dengan chatbot
    backend\.venv\Scripts\python.exe eval\jalankan_sistem.py ambil    # SETELAH penguji B menyetujui semua notulen
    backend\.venv\Scripts\python.exe eval\jalankan_sistem.py status   # ringkasan kemajuan

Bisa dihentikan dan dijalankan lagi kapan saja: rekaman yang sudah selesai dan pertanyaan yang sudah dijawab
dilewati. Bila batas token harian tercapai, skrip berhenti rapi; jalankan perintah yang sama keesokan harinya.
Login (bila server AUTH_AKTIF=true): isi NOTULEN_USER dan NOTULEN_SANDI, atau sandi ditanyakan.

Rekaman data/uji/ hanya untuk uji akhir: hasilnya TIDAK boleh dipakai untuk memperbaiki prompt.
"""
import argparse
import getpass
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from isian import muat
from umum import EVAL_DIR, UJI_DIR, IsianError, folder, tulis_csv

POLA_KUOTA_HARIAN = re.compile(r"harian|per hari", re.I)


class BerhentiKuota(RuntimeError):
    """Batas harian (token LLM atau detik audio) tercapai: lanjutkan besok dengan perintah yang sama."""


class GagalApi(RuntimeError):
    pass


# ---------- Klien API ----------
class Api:
    """Pembungkus tipis httpx.Client (atau TestClient di unit test) dengan path relatif /api/..."""

    def __init__(self, klien):
        self.k = klien

    def _cek(self, r, konteks):
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise GagalApi(f"{konteks}: HTTP {r.status_code} {str(detail)[:300]}")
        return r.json()

    def masuk_bila_perlu(self, user=None, sandi=None):
        r = self.k.get("/api/auth/saya")
        if r.status_code == 200:
            return  # login tidak aktif, atau sudah masuk
        user = user or os.getenv("NOTULEN_USER") or input("Username aplikasi: ").strip()
        sandi = sandi or os.getenv("NOTULEN_SANDI") or getpass.getpass("Sandi: ")
        self._cek(self.k.post("/api/auth/masuk", json={"username": user, "sandi": sandi}), "Login")

    def rapat(self, id_app):
        r = self.k.get(f"/api/rapat/{id_app}")
        return None if r.status_code == 404 else self._cek(r, f"Rapat {id_app}")

    def unggah(self, path: Path, b: dict):
        with open(path, "rb") as f:
            return self._cek(self.k.post("/api/rapat", files={"file": (path.name, f)},
                                         data={"judul": b["judul"], "tanggal": b["tanggal"], "jenis": b["jenis_rapat"]}),
                             f"Unggah {path.name}")

    def ulang(self, id_app):
        return self._cek(self.k.post(f"/api/rapat/{id_app}/ulang"), f"Proses ulang rapat {id_app}")

    def notulen(self, id_app):
        r = self.k.get(f"/api/rapat/{id_app}/notulen", params={"draf": "true"})
        return None if r.status_code == 404 else self._cek(r, f"Notulen rapat {id_app}")

    def penggunaan(self):
        r = self.k.get("/api/penggunaan-llm")
        return r.json() if r.status_code == 200 else None


# ---------- Penyimpanan hasil ----------
def _baca_json(path: Path, bawaan):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else bawaan


def _tulis_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)  # tidak setengah tertulis bila dihentikan


def _sekarang() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _tidak_cocok(r, b: dict) -> str:
    """'' bila rapat aplikasi r memang rapat uji b (judul sama). Melindungi dari --url atau DATA_DIR yang salah."""
    if r is None:
        return "tidak ada"
    if r.get("judul") != b["judul"]:
        return f"berjudul '{r.get('judul')}'"
    return ""


def _info_kuota(api: Api) -> str:
    p = api.penggunaan()
    if not p:
        return ""
    batas = f" dari batas {p['batas_token_harian']:,}".replace(",", ".") if p.get("batas_token_harian") else ""
    return f"Pemakaian LLM aplikasi hari ini: {p['total']['token_total']:,} token{batas}.".replace(",", ".")


# ---------- proses ----------
def proses(api: Api, isi, folder_sistem: Path, uji_dir: Path = UJI_DIR, jeda_poll: float = 5.0,
           cetak=print, tidur=time.sleep) -> dict:
    peta_path = folder_sistem / "rapat_sistem.json"
    peta = _baca_json(peta_path, {})
    ringkas = {"selesai": [], "gagal": []}
    for rid, b in isi.rapat.items():
        info = peta.get(rid)
        r = api.rapat(info["id_aplikasi"]) if info else None
        if info and (beda := _tidak_cocok(r, b)):
            tersimpan = _baca_json(folder_sistem / "notulen" / f"{rid}.json", {})
            if r is not None or (tersimpan.get("notulen") or {}).get("status") == "disetujui":
                raise GagalApi(
                    f"[{rid}] rapat #{info['id_aplikasi']} di {api.k.base_url} {beda}, bukan '{b['judul']}'"
                    + (" padahal notulennya sudah disetujui dan tersimpan" if r is None else "")
                    + ". Periksa --url dan DATA_DIR aplikasi. Bila memang ingin memproses ulang rapat ini dari awal, "
                    f"hapus entri {rid} di {peta_path} (hasil lama di sistem/notulen/{rid}.json akan tertimpa).")
            cetak(f"[{rid}] rapat aplikasi #{info['id_aplikasi']} sudah tidak ada; diunggah ulang.")
            r = None
        if r is None:
            r = api.unggah(uji_dir / b["file_audio"], b)
            info = peta[rid] = {"id_aplikasi": r["id"], "file_audio": b["file_audio"], "diunggah_pada": _sekarang()}
            _tulis_json(peta_path, peta)
            cetak(f"[{rid}] diunggah sebagai rapat #{r['id']}: {b['judul']}")
        elif r["status"] == "selesai" and (folder_sistem / "notulen" / f"{rid}.json").exists():
            cetak(f"[{rid}] sudah selesai (rapat #{r['id']}), dilewati.")
            ringkas["selesai"].append(rid)
            continue
        sudah_diulang, pesan_lama = False, None
        while True:
            if r["status"] == "selesai":
                break
            if r["status"] == "gagal":
                if POLA_KUOTA_HARIAN.search(r.get("pesan", "")):
                    raise BerhentiKuota(f"[{rid}] {r['pesan']}")
                if sudah_diulang:
                    break
                cetak(f"[{rid}] gagal: {r['pesan']} → diproses ulang sekali.")
                r = api.ulang(r["id"])
                sudah_diulang = True
            if r.get("pesan") != pesan_lama:
                cetak(f"[{rid}] {r['status']}: {r.get('pesan', '')}")
                pesan_lama = r.get("pesan")
            tidur(jeda_poll)
            r = api.rapat(r["id"])
        if r["status"] != "selesai":
            cetak(f"[{rid}] GAGAL: {r['pesan']}")
            ringkas["gagal"].append(rid)
            continue
        simpan_rapat(api, rid, info["id_aplikasi"], folder_sistem)
        cetak(f"[{rid}] selesai: transkripsi {r['waktu_transkripsi_detik']:.0f} s, indeks "
              f"{r.get('waktu_indeks_detik', 0):.0f} s, notulen {r['waktu_notulen_detik']:.0f} s "
              f"(tunggu batas Groq {r.get('tunggu_batas_stt_detik', 0) + r.get('tunggu_batas_notulen_detik', 0):.0f} s).")
        ringkas["selesai"].append(rid)
    return ringkas


def simpan_rapat(api: Api, rid: str, id_app: int, folder_sistem: Path, rapat: dict | None = None) -> dict:
    """Simpan keadaan rapat + notulen (draf asli sistem dan versi terkini) ke sistem/notulen/<rapat_id>.json."""
    data = {"rapat_id": rid, "id_aplikasi": id_app, "diambil_pada": _sekarang(),
            "rapat": rapat or api.rapat(id_app), "notulen": api.notulen(id_app)}
    _tulis_json(folder_sistem / "notulen" / f"{rid}.json", data)
    return data


# ---------- tanya ----------
def tanya(api: Api, isi, folder_sistem: Path, jeda: float = 15.0, ulang: bool = False,
          cetak=print, tidur=time.sleep, jam=time.perf_counter) -> dict:
    """Jeda antarpertanyaan supaya waktu jawaban tidak ikut menunggu batas token per menit;
    bila tetap menunggu, lamanya dicatat terpisah (tunggu_batas_detik)."""
    peta = _baca_json(folder_sistem / "rapat_sistem.json", {})
    path = folder_sistem / "jawaban_sistem.json"
    hasil = {int(k): v for k, v in _baca_json(path, {}).items()}
    terkirim, cek = 0, {}

    def gagal(no, lama, pesan, **lain):
        if lama and not lama.get("galat"):  # --ulang yang gagal tidak menghapus jawaban yang sudah ada
            cetak(f"[P{no}] gagal: {pesan[:150]} → jawaban lama dipertahankan.")
            return
        hasil[no] = {"no": no, "galat": pesan, **lain}
        cetak(f"[P{no}] gagal: {pesan[:150]}")

    for no, q in sorted(isi.pertanyaan.items()):
        lama = hasil.get(no)
        if lama and not lama.get("galat") and not ulang:
            continue
        id_app = None
        if q["rapat_id"]:
            if q["rapat_id"] not in peta:
                gagal(no, lama, f"Rapat {q['rapat_id']} belum diproses (jalankan 'proses' dulu).")
                continue
            id_app = peta[q["rapat_id"]]["id_aplikasi"]
            if q["rapat_id"] not in cek:
                cek[q["rapat_id"]] = _tidak_cocok(api.rapat(id_app), isi.rapat[q["rapat_id"]])
            if cek[q["rapat_id"]]:
                gagal(no, lama, f"Rapat {q['rapat_id']}: rapat #{id_app} di aplikasi ini {cek[q['rapat_id']]}. "
                                "Periksa --url dan DATA_DIR aplikasi.")
                continue
        if terkirim:
            tidur(jeda)
        mulai = jam()
        r = api.k.post("/api/chat", json={"pertanyaan": q["pertanyaan"], "rapat_id": id_app})
        waktu = round(jam() - mulai, 2)
        terkirim += 1
        if r.status_code != 200:
            try:
                detail = str(r.json().get("detail", r.text))
            except ValueError:
                detail = r.text
            if POLA_KUOTA_HARIAN.search(detail):
                raise BerhentiKuota(f"[P{no}] {detail}")
            gagal(no, lama, f"HTTP {r.status_code}: {detail[:300]}", waktu_jawab_detik=waktu)
            _tulis_json(path, hasil)
            continue
        j = r.json()
        api.k.post(f"/api/chat/{j['id']}/waktu", json={"detik": waktu})  # sama seperti halaman web
        hasil[no] = {"no": no, "rapat_id": q["rapat_id"], "id_aplikasi": id_app, "pertanyaan": q["pertanyaan"],
                     "jawaban": j["jawaban"], "jawaban_dengan_sumber": j["jawaban_dengan_sumber"],
                     "ditemukan": j["ditemukan"], "tanpa_sumber": j["tanpa_sumber"], "sumber": j["sumber"],
                     "model": j["model"], "chat_id": j["id"], "waktu_jawab_detik": waktu,
                     "waktu_server_detik": j["waktu_server_detik"],
                     "tunggu_batas_detik": j.get("tunggu_batas_detik", 0.0), "dijawab_pada": _sekarang()}
        _tulis_json(path, hasil)
        cetak(f"[P{no}] {waktu:.1f} s{' (tunggu batas %.0f s)' % j['tunggu_batas_detik'] if j.get('tunggu_batas_detik') else ''}: "
              f"{j['jawaban'][:90]}")
    return hasil


# ---------- ambil ----------
KOLOM_WAKTU = ["rapat_id", "id_aplikasi", "judul", "jenis_rapat", "bahasa_rapat", "durasi_rekaman_detik",
               "waktu_transkripsi_detik", "waktu_indeks_detik", "waktu_notulen_detik", "waktu_proses_sistem_detik",
               "tunggu_batas_stt_detik", "tunggu_batas_notulen_detik", "status_notulen",
               "koreksi_aktif_detik", "koreksi_total_detik", "model_stt", "model_llm", "token_llm_notulen"]


def baris_waktu(rid: str, b: dict, data: dict) -> dict:
    r, n = data["rapat"] or {}, data["notulen"] or {}
    meta = (n.get("isi") or {}).get("meta", {})
    proses_ = sum(float(r.get(k) or 0) for k in ("waktu_transkripsi_detik", "waktu_indeks_detik", "waktu_notulen_detik"))
    return {"rapat_id": rid, "id_aplikasi": data["id_aplikasi"], "judul": b["judul"], "jenis_rapat": b["jenis_rapat"],
            "bahasa_rapat": b["bahasa_rapat"], "durasi_rekaman_detik": r.get("durasi_detik"),
            "waktu_transkripsi_detik": r.get("waktu_transkripsi_detik"),
            "waktu_indeks_detik": r.get("waktu_indeks_detik"), "waktu_notulen_detik": r.get("waktu_notulen_detik"),
            "waktu_proses_sistem_detik": round(proses_, 2),
            "tunggu_batas_stt_detik": r.get("tunggu_batas_stt_detik", 0.0),
            "tunggu_batas_notulen_detik": r.get("tunggu_batas_notulen_detik", 0.0),
            "status_notulen": n.get("status", "belum ada"),
            "koreksi_aktif_detik": n.get("durasi_aktif_detik") if n.get("status") == "disetujui" else "",
            "koreksi_total_detik": n.get("durasi_total_detik") if n.get("status") == "disetujui" else "",
            "model_stt": r.get("model_stt"), "model_llm": n.get("model_llm"),
            "token_llm_notulen": meta.get("penggunaan_llm", {}).get("token_total")}


def ambil(api: Api, isi, folder_sistem: Path, cetak=print) -> list:
    peta = _baca_json(folder_sistem / "rapat_sistem.json", {})
    baris, belum = [], []
    for rid, b in isi.rapat.items():
        if rid not in peta:
            cetak(f"[{rid}] belum diproses sistem.")
            belum.append(rid)
            continue
        id_app = peta[rid]["id_aplikasi"]
        r = api.rapat(id_app)
        if beda := _tidak_cocok(r, b):
            data = _baca_json(folder_sistem / "notulen" / f"{rid}.json", None)
            cetak(f"[{rid}] PERINGATAN: rapat #{id_app} di aplikasi ini {beda}, bukan '{b['judul']}'. "
                  "Data tersimpan tidak diubah. Periksa --url dan DATA_DIR aplikasi.")
            if data is None:
                belum.append(rid)
                continue
        else:
            data = simpan_rapat(api, rid, id_app, folder_sistem, rapat=r)
        w = baris_waktu(rid, b, data)
        if w["status_notulen"] != "disetujui":
            belum.append(rid)
            cetak(f"[{rid}] notulen belum disetujui penguji B (status: {w['status_notulen']}).")
        baris.append(w)
    tulis_csv(folder_sistem / "waktu_sistem.csv", baris, KOLOM_WAKTU)
    cetak(f"Tersimpan: {folder_sistem / 'waktu_sistem.csv'} dan {folder_sistem / 'notulen'}")
    if belum:
        cetak(f"BELUM LENGKAP: {', '.join(belum)}. Setujui notulennya di aplikasi, lalu jalankan 'ambil' lagi.")
    return belum


def status(isi, folder_sistem: Path, cetak=print) -> None:
    peta = _baca_json(folder_sistem / "rapat_sistem.json", {})
    jawaban = _baca_json(folder_sistem / "jawaban_sistem.json", {})
    for rid, b in isi.rapat.items():
        f = folder_sistem / "notulen" / f"{rid}.json"
        if f.exists():
            n = (_baca_json(f, {}).get("notulen") or {})
            st = f"notulen {n.get('status', '?')}"
        else:
            st = "diunggah, belum selesai" if rid in peta else "belum diproses"
        cetak(f"  {rid:6} {st:28} {b['judul']}")
    ok = sum(1 for v in jawaban.values() if not v.get("galat"))
    cetak(f"  Pertanyaan terjawab: {ok}/{len(isi.pertanyaan)}")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("perintah", choices=["proses", "tanya", "ambil", "status"])
    ap.add_argument("--url", default="http://127.0.0.1:8000", help="alamat aplikasi (bawaan run_dev/run_prod)")
    ap.add_argument("--folder", type=Path, default=EVAL_DIR, help="folder kerja (bawaan data/eval)")
    ap.add_argument("--uji", type=Path, default=UJI_DIR, help="folder rekaman uji (bawaan data/uji)")
    ap.add_argument("--jeda", type=float, default=15.0, help="jeda antarpertanyaan (detik), bawaan 15")
    ap.add_argument("--ulang", action="store_true", help="tanya: jawab ulang pertanyaan yang sudah dijawab")
    a = ap.parse_args(argv)
    try:
        isi = muat(a.folder / "isian", "sistem", uji_dir=a.uji, cek_audio=a.perintah == "proses")
    except IsianError as e:
        print(f"Isian belum benar:\n{e}\nPeriksa dengan: eval\\cek_isian.py --tahap sistem")
        return 1
    folder_sistem = folder("sistem", a.folder)
    if a.perintah == "status":
        status(isi, folder_sistem)
        return 0
    import httpx

    with httpx.Client(base_url=a.url, timeout=httpx.Timeout(600.0, connect=10.0)) as k:
        api = Api(k)
        try:
            api.masuk_bila_perlu()
        except httpx.ConnectError:
            print(f"Aplikasi tidak bisa dihubungi di {a.url}. Jalankan dulu run_dev.ps1 atau run_prod.ps1.")
            return 1
        try:
            if a.perintah == "proses":
                hasil = proses(api, isi, folder_sistem, a.uji)
                print(f"Selesai: {len(hasil['selesai'])} rapat; gagal: {', '.join(hasil['gagal']) or '-'}")
            elif a.perintah == "tanya":
                hasil = tanya(api, isi, folder_sistem, jeda=a.jeda, ulang=a.ulang)
                galat = sorted(no for no, v in hasil.items() if v.get("galat"))
                print(f"Terjawab: {len(hasil) - len(galat)}/{len(isi.pertanyaan)}"
                      + (f"; gagal: {galat} (jalankan 'tanya' lagi)" if galat else ""))
            else:
                ambil(api, isi, folder_sistem)
        except BerhentiKuota as e:
            print(f"\nBERHENTI: batas harian tercapai.\n{e}\nJalankan perintah yang sama besok; "
                  "pekerjaan yang sudah selesai tidak diulang.")
            return 2
        except GagalApi as e:
            print(f"Gagal: {e}")
            return 1
        finally:
            info = _info_kuota(api)
            if info:
                print(info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
