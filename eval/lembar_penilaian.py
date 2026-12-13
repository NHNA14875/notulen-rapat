r"""Membuat lembar penilaian untuk penilai manusia (RQ1), dan lembar bantu penengah kunci jawaban.

    backend\.venv\Scripts\python.exe eval\lembar_penilaian.py buat [--saran e5|teks|llm|tidak]
    backend\.venv\Scripts\python.exe eval\lembar_penilaian.py banding-kunci kunci_hanif.csv kunci_dhimas.csv

`buat` menghasilkan data/eval/lembar/lembar_penilaian.xlsx:
- sheet Poin    : setiap poin notulen A (manual), B draf (sistem sebelum koreksi), dan B final (sesudah disetujui),
                  diacak dan disamarkan (penilai tidak tahu sumbernya). Penilai mengisi keputusan
                  (cocok / salah / tidak_ada) dan kunci_id.
- sheet Jawaban : jawaban A dan B untuk setiap pertanyaan, diacak. Penilai mengisi keputusan (benar / salah).
- sheet Kunci dan Petunjuk sebagai rujukan.
Poin yang teksnya sama persis di beberapa sumber (mis. tidak diubah notulis) cukup dinilai sekali.
Sumber setiap kode disimpan terpisah di lembar/sumber_RAHASIA.csv: JANGAN dibuka penilai.

Kolom saran_* hanya SARAN (kemiripan teks e5/rapidfuzz lokal tanpa kuota, atau LLM bila --saran llm).
Keputusan akhir selalu diisi manusia.
"""
import argparse
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

from isian import muat, normal_id
from umum import (EVAL_DIR, KEPUTUSAN_JAWABAN, KEPUTUSAN_POIN, ROOT, IsianError, baca_csv, folder,
                  format_menit, normal_jenis_poin, normal_teks, tulis_csv)

KOLOM_POIN = ["poin_kode", "rapat_id", "jenis_poin", "isi", "penanggung_jawab", "tenggat",
              "saran_kunci_id", "saran_skor", "saran_llm", "keputusan", "kunci_id", "catatan_penilai"]
KOLOM_JAWABAN = ["jawaban_kode", "no", "rapat_id", "pertanyaan", "jawaban_benar", "detik_sumber", "jawaban",
                 "sumber_disebut", "saran_skor", "saran_llm", "keputusan", "catatan_penilai"]
KOLOM_SUMBER = ["kode", "jenis_lembar", "rapat_id", "no", "sumber"]
KOLOM_ISIAN_MANUSIA = ("keputusan", "kunci_id", "catatan_penilai")

PETUNJUK = [
    ("Lembar penilaian uji notulen dan chatbot", ""),
    ("", ""),
    ("SHEET Poin", "Setiap baris adalah satu poin notulen. Sumbernya (manual atau sistem) sengaja disamarkan."),
    ("keputusan = cocok", "Poin memuat informasi yang SAMA dengan satu atau lebih poin kunci. Isi kunci_id "
                          "(pisahkan dengan ; bila lebih dari satu, mis. R01-K02;R01-K03). Kategori (jenis_poin) "
                          "BOLEH berbeda dari kunci: kategori dinilai otomatis oleh hitung_metrik.py."),
    ("", "Untuk kunci berjenis tenggat: cocok hanya bila tenggat/batas waktunya tertulis dan benar."),
    ("", "Untuk kunci berjenis tugas: cocok bila tugas dan penanggung jawabnya benar (penanggung jawab boleh "
         "kosong bila memang tidak disebut di rapat)."),
    ("keputusan = salah", "Poin keliru: bertentangan dengan rekaman/kunci (nama, tanggal, angka, keputusan salah), "
                          "atau tidak pernah dibahas di rapat (karangan). Boleh isi kunci_id terkait (tidak dihitung "
                          "sebagai tercatat)."),
    ("keputusan = tidak_ada", "Poin benar tetapi tidak ada padanannya di kunci (informasi tambahan). Tidak dihitung "
                              "salah."),
    ("Bila ragu", "Dengarkan rekaman di menit yang disebut kunci. Tulis alasan di catatan_penilai."),
    ("saran_*", "Saran otomatis, BUKAN jawaban. Periksa sendiri; boleh diabaikan."),
    ("", ""),
    ("SHEET Jawaban", "Setiap baris adalah satu jawaban atas pertanyaan uji. Sumbernya disamarkan."),
    ("keputusan = benar", "Isi jawaban sesuai jawaban_benar (boleh beda kata). Untuk pertanyaan yang jawabannya "
                          "tidak ada di rekaman, jawaban benar adalah menyatakan tidak ditemukan."),
    ("keputusan = salah", "Isi jawaban keliru, tidak lengkap pada bagian yang ditanyakan, atau mengarang."),
    ("", "Ketepatan menit sumber TIDAK perlu dinilai: dihitung otomatis dari detik_sumber."),
    ("", ""),
    ("Jangan", "Mengubah kolom selain keputusan, kunci_id, catatan_penilai; menghapus/menambah baris; "
               "membuka lembar/sumber_RAHASIA.csv sebelum penilaian selesai."),
]


# ---------- Kumpulkan poin dan jawaban ----------
def _poin_sistem(notulen_isi: dict) -> list[dict]:
    hasil = []
    for bagian in ("keputusan", "tugas", "poin_penting"):
        for p in (notulen_isi or {}).get(bagian, []):
            hasil.append({"jenis_poin": bagian, "isi": p.get("isi", ""),
                          "penanggung_jawab": p.get("penanggung_jawab", "") if bagian == "tugas" else "",
                          "tenggat": p.get("tenggat", "") if bagian == "tugas" else ""})
    return hasil


def kumpulkan_poin(isi, folder_sistem: Path, cetak=print) -> list[dict]:
    """Satu baris per poin unik (rapat, jenis, isi, penanggung jawab, tenggat) dengan daftar sumbernya."""
    unik: dict = {}

    def tambah(rid, p, sumber):
        kunci = (rid, normal_jenis_poin(p["jenis_poin"]), normal_teks(p["isi"]),
                 normal_teks(p.get("penanggung_jawab", "")), normal_teks(p.get("tenggat", "")))
        if not kunci[2]:
            return
        if kunci not in unik:
            unik[kunci] = {"rapat_id": rid, "jenis_poin": kunci[1], "isi": p["isi"].strip(),
                           "penanggung_jawab": (p.get("penanggung_jawab") or "").strip(),
                           "tenggat": (p.get("tenggat") or "").strip(), "sumber": []}
        if sumber not in unik[kunci]["sumber"]:
            unik[kunci]["sumber"].append(sumber)

    for p in isi.notulen_manual:
        tambah(p["rapat_id"], p, "A")
    for rid in isi.rapat:
        f = folder_sistem / "notulen" / f"{rid}.json"
        if not f.exists():
            cetak(f"Peringatan: notulen sistem rapat {rid} belum ada (jalankan_sistem.py proses/ambil).")
            continue
        n = json.loads(f.read_text(encoding="utf-8")).get("notulen") or {}
        for p in _poin_sistem(n.get("draf")):
            tambah(rid, p, "B_draf")
        if n.get("status") == "disetujui":
            for p in _poin_sistem(n.get("isi")):
                tambah(rid, p, "B_final")
        else:
            cetak(f"Peringatan: notulen rapat {rid} belum disetujui penguji B; B final belum ikut dinilai. "
                  "Setelah disetujui: jalankan_sistem.py ambil, lalu buat lembar lagi.")
    return list(unik.values())


def kumpulkan_jawaban(isi, folder_sistem: Path) -> list[dict]:
    f = folder_sistem / "jawaban_sistem.json"
    sistem = {int(k): v for k, v in json.loads(f.read_text(encoding="utf-8")).items()} if f.exists() else {}
    baris = []
    for no, q in sorted(isi.pertanyaan.items()):
        dasar = {"no": no, "rapat_id": q["rapat_id"], "pertanyaan": q["pertanyaan"],
                 "jawaban_benar": q["jawaban_benar"], "detik_sumber": format_menit(q["detik_sumber"])}
        a = isi.jawaban_manual.get(no)
        if a:
            baris.append({**dasar, "sumber": "A", "jawaban": a["jawaban"],
                          "sumber_disebut": (f"menit {format_menit(a['detik_ditemukan'])}"
                                             if a.get("detik_ditemukan") is not None else "")})
        b = sistem.get(no)
        if b and not b.get("galat"):
            disebut = "; ".join(dict.fromkeys(f"{s.get('judul', '?')}, menit {format_menit(s.get('detik'))}"
                                              for s in b.get("sumber", [])))
            baris.append({**dasar, "sumber": "B", "jawaban": b["jawaban"], "sumber_disebut": disebut})
    return baris


# ---------- Saran ----------
def _teks_poin(p: dict) -> str:
    tambahan = " ".join(x for x in (p.get("penanggung_jawab"), p.get("tenggat")) if x)
    return f"{p['isi']} {tambahan}".strip()


class PenilaiKemiripan:
    """Skor 0-100. e5 = kemiripan makna (model lokal yang sama dengan aplikasi), teks = rapidfuzz."""

    def __init__(self, mode: str):
        self.mode = mode
        self._e5 = None
        if mode == "e5":
            try:
                sys.path.insert(0, str(ROOT / "backend"))
                from app import indeks

                self._e5 = indeks.get_embedder()
            except Exception as e:  # model belum terunduh / tanpa internet: tetap jalan dengan rapidfuzz
                print(f"Peringatan: e5 tidak bisa dimuat ({type(e).__name__}: {e}); saran memakai kemiripan teks.")
                self.mode = "teks"

    def matriks(self, kiri: list[str], kanan: list[str]) -> list[list[float]]:
        if not kiri or not kanan:
            return [[0.0] * len(kanan) for _ in kiri]
        if self.mode == "e5":
            vk, vn = self._e5.simetris(kiri), self._e5.simetris(kanan)

            def cos(a, b):
                na = sum(x * x for x in a) ** 0.5 or 1.0
                nb = sum(x * x for x in b) ** 0.5 or 1.0
                return sum(x * y for x, y in zip(a, b)) / (na * nb)

            return [[round(100 * max(0.0, cos(a, b)), 1) for b in vn] for a in vk]
        from rapidfuzz import fuzz

        return [[round(fuzz.token_set_ratio(normal_teks(a), normal_teks(b)), 1) for b in kanan] for a in kiri]


def saran_poin(poin: list[dict], kunci: dict, penilai: PenilaiKemiripan) -> None:
    for rid in {p["rapat_id"] for p in poin}:
        ps = [p for p in poin if p["rapat_id"] == rid]
        ks = [k for k in kunci.values() if k["rapat_id"] == rid]
        if not ks:
            continue
        m = penilai.matriks([_teks_poin(p) for p in ps], [k["isi"] for k in ks])
        for p, skor in zip(ps, m):
            urut = sorted(zip(skor, ks), key=lambda x: -x[0])
            terbaik = urut[0][0]
            # kunci lain yang hampir sama miripnya ikut disarankan (mis. tugas + tenggatnya)
            p["saran_kunci_id"] = ";".join(k["kunci_id"] for s, k in urut[:3] if s >= terbaik - 3)
            p["saran_skor"] = terbaik


def saran_jawaban(baris: list[dict], penilai: PenilaiKemiripan) -> None:
    m = [penilai.matriks([b["jawaban"]], [b["jawaban_benar"]])[0][0] if b["jawaban"] else 0.0 for b in baris]
    for b, s in zip(baris, m):
        b["saran_skor"] = s


def saran_llm(poin: list[dict], kunci: dict, jawaban: list[dict], provider=None, cetak=print) -> dict:
    """Saran LLM (memakai kuota). Hasil hanya ditulis ke kolom saran_llm."""
    sys.path.insert(0, str(ROOT / "backend"))
    from pydantic import BaseModel

    from app import kuota
    from app.llm import LLMError, get_provider

    class SaranPoin(BaseModel):
        poin_kode: str
        perkiraan: str  # cocok / salah / tidak_ada
        kunci_id: list[str]
        alasan: str

    class SaranPoinDaftar(BaseModel):
        saran: list[SaranPoin]

    class SaranJawaban(BaseModel):
        jawaban_kode: str
        perkiraan: str  # benar / salah
        alasan: str

    class SaranJawabanDaftar(BaseModel):
        saran: list[SaranJawaban]

    sistem = ("Kamu membantu penilai manusia. Beri SARAN singkat dalam bahasa Indonesia. Jangan mengarang. "
              "Keputusan akhir dibuat manusia.")
    provider = provider or get_provider()
    pakai = {"permintaan": 0, "token_total": 0}
    try:
        for rid in sorted({p["rapat_id"] for p in poin}):
            ps = [p for p in poin if p["rapat_id"] == rid]
            ks = [k for k in kunci.values() if k["rapat_id"] == rid]
            prompt = ("POIN KUNCI:\n" + "\n".join(f"- {k['kunci_id']} [{k['jenis_poin']}] {k['isi']}" for k in ks)
                      + "\n\nPOIN NOTULEN:\n" + "\n".join(f"- {p['poin_kode']} [{p['jenis_poin']}] {_teks_poin(p)}"
                                                         for p in ps)
                      + "\n\nUntuk setiap POIN NOTULEN: perkiraan 'cocok' (isinya sama dengan poin kunci; kategori "
                        "boleh beda; sebutkan kunci_id), 'salah' (bertentangan dengan kunci), atau 'tidak_ada' "
                        "(tidak ada padanan di kunci). Alasan maksimal 15 kata.")
            awal = provider.penggunaan.ke_dict()
            with kuota.dicatat(provider, "eval_saran"):
                hasil = provider.generate_json(sistem, prompt, SaranPoinDaftar)
            for k, v in provider.penggunaan.selisih(awal).items():
                if k in pakai:
                    pakai[k] += v
            per_kode = {s.poin_kode: s for s in hasil.saran}
            for p in ps:
                s = per_kode.get(p["poin_kode"])
                if s:
                    p["saran_llm"] = f"{s.perkiraan} {';'.join(s.kunci_id)} — {s.alasan}".strip()
        for i in range(0, len(jawaban), 10):
            bagian = jawaban[i:i + 10]
            prompt = "\n\n".join(f"KODE {b['jawaban_kode']}\nPertanyaan: {b['pertanyaan']}\nJawaban benar: "
                                 f"{b['jawaban_benar']}\nJawaban dinilai: {b['jawaban']}" for b in bagian) + \
                "\n\nUntuk setiap KODE: perkiraan 'benar' atau 'salah', alasan maksimal 15 kata."
            awal = provider.penggunaan.ke_dict()
            with kuota.dicatat(provider, "eval_saran"):
                hasil = provider.generate_json(sistem, prompt, SaranJawabanDaftar)
            for k, v in provider.penggunaan.selisih(awal).items():
                if k in pakai:
                    pakai[k] += v
            per_kode = {s.jawaban_kode: s for s in hasil.saran}
            for b in bagian:
                s = per_kode.get(b["jawaban_kode"])
                if s:
                    b["saran_llm"] = f"{s.perkiraan} — {s.alasan}"
    except LLMError as e:
        cetak(f"Saran LLM berhenti: {e}. Lembar tetap dibuat; kolom saran_llm sebagian kosong.")
    return pakai


# ---------- Tulis lembar ----------
def _ada_penilaian(path: Path) -> bool:
    from umum import baca_xlsx

    for sheet in ("Poin", "Jawaban"):
        try:
            if any(b.get("keputusan") for b in baca_xlsx(path, sheet)):
                return True
        except KeyError:
            pass
    return False


def tulis_xlsx(path: Path, poin: list[dict], jawaban: list[dict], kunci: dict) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Petunjuk"
    for a, b in PETUNJUK:
        ws.append([a, b])
    ws["A1"].font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 120
    for baris in ws.iter_rows():
        for sel in baris:
            sel.alignment = Alignment(wrap_text=True, vertical="top")

    isian_fill = PatternFill("solid", fgColor="FFF4CC")  # kolom yang diisi penilai

    def sheet(nama, kolom, baris, pilihan, lebar):
        w = wb.create_sheet(nama)
        w.append(kolom)
        for b in baris:
            w.append([b.get(k, "") for k in kolom])
        for i, k in enumerate(kolom, 1):
            sel = w.cell(row=1, column=i)
            sel.font = Font(bold=True)
            huruf = sel.column_letter
            w.column_dimensions[huruf].width = lebar.get(k, 14)
            if k in KOLOM_ISIAN_MANUSIA:
                for r in range(1, len(baris) + 2):
                    w.cell(row=r, column=i).fill = isian_fill
        for row in w.iter_rows(min_row=2):
            for sel in row:
                sel.alignment = Alignment(wrap_text=True, vertical="top")
        if pilihan and baris:
            kol = kolom.index("keputusan") + 1
            huruf = w.cell(row=1, column=kol).column_letter
            dv = DataValidation(type="list", formula1='"' + ",".join(pilihan) + '"', allow_blank=True,
                                showErrorMessage=True, errorTitle="Pilihan tidak valid",
                                error="Pilih dari daftar: " + ", ".join(pilihan))
            w.add_data_validation(dv)
            dv.add(f"{huruf}2:{huruf}{len(baris) + 1}")
        w.freeze_panes = "A2"
        w.auto_filter.ref = w.dimensions
        return w

    lebar = {"isi": 60, "jawaban": 60, "pertanyaan": 40, "jawaban_benar": 40, "sumber_disebut": 30,
             "saran_llm": 30, "catatan_penilai": 30, "penanggung_jawab": 18, "keputusan": 12, "kunci_id": 16,
             "saran_kunci_id": 18}
    sheet("Poin", KOLOM_POIN, poin, KEPUTUSAN_POIN, lebar)
    sheet("Jawaban", KOLOM_JAWABAN, jawaban, KEPUTUSAN_JAWABAN, lebar)
    kunci_baris = [{**k, "detik": format_menit(k["detik"])} for k in sorted(kunci.values(),
                                                                          key=lambda k: (k["rapat_id"], k["kunci_id"]))]
    sheet("Kunci", ["kunci_id", "rapat_id", "jenis_poin", "isi", "detik"], kunci_baris, None, lebar)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def buat(isi, folder_kerja: Path, saran: str = "e5", seed: int | None = None, timpa: bool = False,
         provider=None, cetak=print) -> dict:
    folder_sistem = folder_kerja / "sistem"
    folder_lembar = folder("lembar", folder_kerja)
    path = folder_lembar / "lembar_penilaian.xlsx"
    if path.exists() and not timpa and _ada_penilaian(path):
        raise IsianError(f"{path} sudah berisi penilaian. Tidak ditimpa. Pakai --timpa bila memang ingin "
                         "membuat ulang (penilaian lama hilang; simpan salinannya dulu).")
    seed = seed if seed is not None else random.SystemRandom().randrange(10 ** 6)
    acak = random.Random(seed)

    poin = kumpulkan_poin(isi, folder_sistem, cetak)
    acak.shuffle(poin)
    poin.sort(key=lambda p: p["rapat_id"])  # per rapat, urutan sumber teracak di dalamnya
    nomor: dict = {}
    for p in poin:
        nomor[p["rapat_id"]] = nomor.get(p["rapat_id"], 0) + 1
        p["poin_kode"] = f"{p['rapat_id']}-P{nomor[p['rapat_id']]:03d}"

    jawaban = kumpulkan_jawaban(isi, folder_sistem)
    acak.shuffle(jawaban)
    jawaban.sort(key=lambda b: b["no"])
    huruf = {}
    for b in jawaban:
        huruf[b["no"]] = huruf.get(b["no"], 0) + 1
        b["jawaban_kode"] = f"J{b['no']:02d}{'XYZ'[huruf[b['no']] - 1]}"

    pakai_llm = None
    if saran in ("e5", "teks"):
        penilai = PenilaiKemiripan(saran)
        saran_poin(poin, isi.kunci, penilai)
        saran_jawaban(jawaban, penilai)
        saran = penilai.mode
    elif saran == "llm":
        penilai = PenilaiKemiripan("teks")
        saran_poin(poin, isi.kunci, penilai)
        saran_jawaban(jawaban, penilai)
        pakai_llm = saran_llm(poin, isi.kunci, jawaban, provider, cetak)

    tulis_xlsx(path, poin, jawaban, isi.kunci)
    rahasia = ([{"kode": p["poin_kode"], "jenis_lembar": "poin", "rapat_id": p["rapat_id"], "no": "",
                 "sumber": ";".join(p["sumber"])} for p in poin]
               + [{"kode": b["jawaban_kode"], "jenis_lembar": "jawaban", "rapat_id": b["rapat_id"], "no": b["no"],
                   "sumber": b["sumber"]} for b in jawaban])
    tulis_csv(folder_lembar / "sumber_RAHASIA.csv", rahasia, KOLOM_SUMBER)
    info = {"dibuat_pada": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": seed, "saran": saran,
            "jumlah_poin": len(poin), "jumlah_jawaban": len(jawaban),
            "poin_per_sumber": {s: sum(s in p["sumber"] for p in poin) for s in ("A", "B_draf", "B_final")},
            "penggunaan_llm_saran": pakai_llm}
    (folder_lembar / "lembar_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    cetak(f"Lembar penilaian: {path}\n  {len(poin)} poin unik (A {info['poin_per_sumber']['A']}, B draf "
          f"{info['poin_per_sumber']['B_draf']}, B final {info['poin_per_sumber']['B_final']}), "
          f"{len(jawaban)} jawaban. Saran: {saran}.\n  Sumber tiap kode: {folder_lembar / 'sumber_RAHASIA.csv'} "
          "(jangan dibuka penilai).")
    return info


# ---------- Banding dua versi kunci jawaban (untuk penengah) ----------
def banding_kunci(path1: Path, path2: Path, keluaran: Path, mode: str = "teks", ambang: float = 80.0,
                  cetak=print) -> list[dict]:
    """Pasangkan poin kunci dua penyusun per rapat (serakah, skor tertinggi dulu)."""
    k1, k2 = baca_csv(path1), baca_csv(path2)
    penilai = PenilaiKemiripan(mode)
    baris = []
    for rid in sorted({normal_id(b["rapat_id"]) for b in k1 + k2}):
        a = [b for b in k1 if normal_id(b["rapat_id"]) == rid]
        b_ = [b for b in k2 if normal_id(b["rapat_id"]) == rid]
        m = penilai.matriks([x["isi"] for x in a], [x["isi"] for x in b_])
        pasangan = sorted(((m[i][j], i, j) for i in range(len(a)) for j in range(len(b_))), reverse=True)
        pakai_a, pakai_b = set(), set()
        for skor, i, j in pasangan:
            if i in pakai_a or j in pakai_b or skor < ambang * 0.6:
                continue
            pakai_a.add(i)
            pakai_b.add(j)
            sama_jenis = normal_jenis_poin(a[i]["jenis_poin"]) == normal_jenis_poin(b_[j]["jenis_poin"])
            status = "mirip" if skor >= ambang and sama_jenis else ("jenis beda" if skor >= ambang else "periksa")
            baris.append({"rapat_id": rid, "status": status, "skor": skor, "jenis_1": a[i]["jenis_poin"],
                          "isi_1": a[i]["isi"], "detik_1": a[i].get("detik", ""), "jenis_2": b_[j]["jenis_poin"],
                          "isi_2": b_[j]["isi"], "detik_2": b_[j].get("detik", "")})
        for i, x in enumerate(a):
            if i not in pakai_a:
                baris.append({"rapat_id": rid, "status": "hanya penyusun 1", "jenis_1": x["jenis_poin"],
                              "isi_1": x["isi"], "detik_1": x.get("detik", "")})
        for j, x in enumerate(b_):
            if j not in pakai_b:
                baris.append({"rapat_id": rid, "status": "hanya penyusun 2", "jenis_2": x["jenis_poin"],
                              "isi_2": x["isi"], "detik_2": x.get("detik", "")})
    kolom = ["rapat_id", "status", "skor", "jenis_1", "isi_1", "detik_1", "jenis_2", "isi_2", "detik_2",
             "keputusan_penengah", "catatan"]
    tulis_csv(keluaran, baris, kolom)
    beda = sum(b["status"] != "mirip" for b in baris)
    cetak(f"Banding kunci: {keluaran} ({len(baris)} baris, {beda} perlu ditengahi). Penengah menulis "
          "kunci_jawaban.csv final berdasarkan lembar ini.")
    return baris


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="perintah", required=True)
    b = sub.add_parser("buat", help="buat lembar penilaian")
    b.add_argument("--folder", type=Path, default=EVAL_DIR)
    b.add_argument("--saran", choices=["e5", "teks", "llm", "tidak"], default="e5",
                   help="e5/teks = lokal tanpa kuota (bawaan e5); llm = memakai kuota LLM (±5 ribu token/rapat)")
    b.add_argument("--seed", type=int, default=None, help="pengacak (bawaan acak; dicatat di lembar_info.json)")
    b.add_argument("--timpa", action="store_true", help="timpa lembar yang sudah berisi penilaian")
    k = sub.add_parser("banding-kunci", help="bandingkan kunci jawaban dua penyusun")
    k.add_argument("kunci_1", type=Path)
    k.add_argument("kunci_2", type=Path)
    k.add_argument("--keluaran", type=Path, default=EVAL_DIR / "lembar" / "banding_kunci.csv")
    k.add_argument("--saran", choices=["e5", "teks"], default="teks")
    a = ap.parse_args(argv)
    try:
        if a.perintah == "banding-kunci":
            banding_kunci(a.kunci_1, a.kunci_2, a.keluaran, a.saran)
            return 0
        isi = muat(a.folder / "isian", "lembar", cek_audio=False)
        for p in isi.peringatan:
            print("peringatan:", p)
        buat(isi, a.folder, a.saran, a.seed, a.timpa)
    except IsianError as e:
        print(f"Gagal:\n{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
