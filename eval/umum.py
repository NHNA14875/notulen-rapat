"""Bagian bersama alat uji Fase 7: lokasi folder, baca/tulis tabel, dan pengurai nilai isian manusia.

Semua isian dan hasil uji berisi isi rapat (pribadi), jadi disimpan di data/eval/ (tidak di-commit).
Folder eval/ hanya berisi alat, template kosong, dan contoh dummy.
"""
import csv
import io
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = Path(os.getenv("EVAL_DIR", "") or ROOT / "data" / "eval")  # kerja tim (pribadi)
UJI_DIR = ROOT / "data" / "uji"  # rekaman uji akhir. JANGAN dipakai untuk memperbaiki prompt
TEMPLATE_DIR = Path(__file__).resolve().parent / "template"
ZONA_WAKTU = "Asia/Jakarta"  # sama dengan aplikasi (backend/app/waktu.py)

JENIS_RAPAT = ("organisasi", "kampus", "publik", "lainnya")  # sama dengan aplikasi
JENIS_KUNCI = ("keputusan", "tugas", "tenggat")
JENIS_POIN = ("keputusan", "tugas", "tenggat", "poin_penting")
KEPUTUSAN_POIN = ("cocok", "salah", "tidak_ada")
KEPUTUSAN_JAWABAN = ("benar", "salah")
SUMBER = ("A", "B_draf", "B_final")  # A = notulis manual, B = sistem (draf sebelum / final sesudah koreksi)
NAMA_SUMBER = {"A": "A: manual", "B_draf": "B: sistem (draf, sebelum koreksi)", "B_final": "B: sistem"}

# Kolom wajib setiap isian (nama file tanpa ekstensi → kolom)
KOLOM = {
    "rapat": ("rapat_id", "file_audio", "judul", "tanggal", "jenis_rapat", "bahasa_rapat"),
    "kunci_jawaban": ("kunci_id", "rapat_id", "jenis_poin", "isi", "detik"),
    "pertanyaan": ("no", "rapat_id", "pertanyaan", "jawaban_benar", "detik_sumber"),
    "notulen_manual": ("rapat_id", "jenis_poin", "isi"),
    "jawaban_manual": ("no", "jawaban"),
    "waktu_manual": ("jenis", "rapat_id", "no", "durasi"),
}


def folder(nama: str, dasar: Path | None = None) -> Path:
    """Subfolder kerja di data/eval/: isian, sistem, lembar, hasil."""
    f = (dasar or EVAL_DIR) / nama
    f.mkdir(parents=True, exist_ok=True)
    return f


# ---------- Baca / tulis tabel ----------
def _baca_teks(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")  # CSV dari Excel Windows berbahasa Indonesia/Inggris


def _rapikan(baris: dict) -> dict:
    return {str(k).strip().lower(): ("" if v is None else str(v).strip())
            for k, v in baris.items() if k is not None and str(k).strip()}


def baca_csv(path: Path) -> list[dict]:
    """CSV koma atau titik koma (Excel lokal Indonesia), UTF-8 (dengan/tanpa BOM) atau cp1252.
    Baris kosong dilewati; nama kolom huruf kecil; nilai dipangkas."""
    teks = _baca_teks(path)
    pertama = next((b for b in teks.splitlines() if b.strip()), "")
    pemisah = ";" if pertama.count(";") > pertama.count(",") else ","
    hasil = [_rapikan(b) for b in csv.DictReader(io.StringIO(teks), delimiter=pemisah)]
    return [b for b in hasil if any(b.values())]


def baca_xlsx(path: Path, sheet: str | None = None) -> list[dict]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    baris = list(ws.iter_rows(values_only=True))
    wb.close()
    if not baris:
        return []
    kepala = [str(k or "").strip().lower() for k in baris[0]]
    hasil = []
    for b in baris[1:]:
        d = _rapikan(dict(zip(kepala, b)))
        for k, v in d.items():
            if v.endswith(".0") and v[:-2].isdigit():
                d[k] = v[:-2]  # angka bulat dari Excel (mis. nomor pertanyaan 3.0)
        if any(d.values()):
            hasil.append(d)
    return hasil


def baca_tabel(folder_isian: Path, nama: str, wajib: bool = True) -> list[dict]:
    """Isian `nama` sebagai .csv atau .xlsx (sheet pertama). Memeriksa kolom wajib."""
    for ext in (".csv", ".xlsx"):
        path = folder_isian / f"{nama}{ext}"
        if path.exists():
            baris = baca_csv(path) if ext == ".csv" else baca_xlsx(path)
            break
    else:
        if wajib:
            raise IsianError(f"{folder_isian / nama}.csv tidak ada. Salin dari eval/template/ lalu isi.")
        return []
    kurang = [k for k in KOLOM.get(nama, ()) if baris and k not in baris[0]]
    if kurang:
        raise IsianError(f"{path.name}: kolom {', '.join(kurang)} tidak ada (lihat eval/template/{nama}.csv).")
    return baris


def tulis_csv(path: Path, baris: list[dict], kolom: list[str] | None = None) -> Path:
    """UTF-8 dengan BOM agar terbaca benar di Excel; pemisah koma."""
    kolom = kolom or list(dict.fromkeys(k for b in baris for k in b))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=kolom, extrasaction="ignore")
        w.writeheader()
        for b in baris:
            w.writerow({k: ("" if b.get(k) is None else b.get(k)) for k in kolom})
    return path


class IsianError(ValueError):
    """Isian manusia tidak sesuai format; pesannya ditampilkan apa adanya."""


# ---------- Pengurai nilai ----------
def detik_dari_teks(nilai) -> float | None:
    """'1:02:03', '12:34', '754', '754,5', '12m34s' → detik. Kosong → None."""
    if nilai is None:
        return None
    s = str(nilai).strip().lower().replace(",", ".")
    if not s:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}(\.\d+)?", s):
        total = 0.0
        for bagian in s.split(":"):
            total = total * 60 + float(bagian)
        return total
    cocok = re.fullmatch(r"(?:(\d+)\s*j(?:am)?)?\s*(?:(\d+)\s*m(?:enit)?)?\s*(?:(\d+(?:\.\d+)?)\s*(?:s|d|detik))?", s)
    if cocok and any(cocok.groups()):
        j, m, d = (float(x) if x else 0.0 for x in cocok.groups())
        return j * 3600 + m * 60 + d
    raise IsianError(f"Waktu '{nilai}' tidak dikenali. Pakai detik (754), mm:ss (12:34), atau hh:mm:ss.")


def format_menit(detik) -> str:
    if detik is None or detik == "":
        return ""
    d = int(round(float(detik)))
    j, sisa = divmod(d, 3600)
    return f"{j}:{sisa // 60:02d}:{sisa % 60:02d}" if j else f"{d // 60}:{d % 60:02d}"


def format_durasi(detik) -> str:
    """Untuk tabel hasil: '12 menit 5 detik' / '48,3 detik'."""
    if detik is None:
        return "–"
    if detik < 60:
        return f"{detik:.1f} detik".replace(".", ",")
    m, d = divmod(int(round(detik)), 60)
    return f"{m} menit {d} detik" if m < 60 else f"{m // 60} jam {m % 60} menit"


def normal_jenis_poin(nilai: str) -> str:
    s = re.sub(r"[\s-]+", "_", (nilai or "").strip().lower())
    return {"penting": "poin_penting", "poin": "poin_penting", "pembahasan": "poin_penting",
            "deadline": "tenggat", "tugas_tindak_lanjut": "tugas", "tindak_lanjut": "tugas"}.get(s, s)


def normal_teks(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (t or "").lower())).strip()


def daftar_id(nilai: str) -> list[str]:
    """'R01-K01; R01-K02' → ['R01-K01', 'R01-K02'] (pemisah ; , atau spasi)."""
    return [x.strip().upper() for x in re.split(r"[;,\s]+", nilai or "") if x.strip()]


def persen(a: int, b: int) -> float | None:
    return round(100.0 * a / b, 1) if b else None


def sekarang_wib() -> datetime:
    """Jam sekarang menurut Asia/Jakarta, sama dengan aplikasi; tidak mengikuti zona waktu komputer."""
    try:
        zona = ZoneInfo(ZONA_WAKTU)
    except ZoneInfoNotFoundError:  # Windows tanpa paket tzdata; Asia/Jakarta tetap UTC+7
        zona = timezone(timedelta(hours=7), "WIB")
    return datetime.now(zona)
