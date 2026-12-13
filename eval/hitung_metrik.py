r"""Menghitung metrik RQ1 dan RQ2 dari lembar penilaian yang sudah diisi manusia.

    backend\.venv\Scripts\python.exe eval\hitung_metrik.py

Membaca  : data/eval/isian/ (rapat, kunci, pertanyaan, waktu_manual), data/eval/lembar/lembar_penilaian.xlsx
           (sudah dinilai) + sumber_RAHASIA.csv, data/eval/sistem/ (notulen, jawaban, waktu sistem).
Menulis  : data/eval/hasil/hasil_metrik.md (tabel siap tempel), hasil_metrik.json, per_rapat.csv, grafik_*.png.

RQ1 (kualitas), untuk A (manual), B (sistem, notulen final yang disetujui) dan B draf (sebelum dikoreksi):
- Poin kunci tercatat (apa pun kategorinya) = poin kunci yang dicocokkan penilai dengan ≥1 poin "cocok" / semua
  poin kunci (recall).
- Kategori benar = poin kunci yang tercatat oleh poin dengan kategori yang sama (tenggat: tugas atau tenggat).
- Poin salah = jumlah poin dengan keputusan "salah".
- Jawaban benar = jawaban dengan keputusan "benar" dari semua pertanyaan (tidak dijawab = tidak benar).
- Sumber tepat = jawaban yang menyebut menit dalam ±60 detik dari detik_sumber kunci.
RQ2 (waktu): rata-rata per rapat / per pertanyaan. Waktu tunggu batas token per menit Groq dicatat terpisah.
Angka hanya dihitung dari data yang ada; bagian yang belum lengkap ditulis di hasil.
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean

from isian import muat, normal_id
from umum import (EVAL_DIR, JENIS_KUNCI, KEPUTUSAN_JAWABAN, KEPUTUSAN_POIN, IsianError, baca_csv, baca_xlsx,
                  daftar_id, folder, format_durasi, persen, tulis_csv)

JENDELA_SUMBER = 60.0  # detik, sama dengan jendela verifikasi bukti aplikasi
POLA_TIDAK_ADA = re.compile(r"^\s*(tidak ada|tidak ditemukan|tidak dibahas|tidak disebut)", re.I)


def kategori_benar(jenis_kunci: str, jenis_poin: str) -> bool:
    if jenis_kunci == "tenggat":
        return jenis_poin in ("tugas", "tenggat")  # sistem menulis tenggat di dalam tugas
    return jenis_kunci == jenis_poin


def _normal_keputusan(nilai: str) -> str:
    return re.sub(r"[\s-]+", "_", (nilai or "").strip().lower())


# ---------- Muat ----------
def muat_lembar(folder_lembar: Path) -> tuple[list, list]:
    xlsx = folder_lembar / "lembar_penilaian.xlsx"
    if xlsx.exists():
        return baca_xlsx(xlsx, "Poin"), baca_xlsx(xlsx, "Jawaban")
    if (folder_lembar / "poin.csv").exists():  # bila penilai menyimpan ulang sebagai CSV
        return baca_csv(folder_lembar / "poin.csv"), baca_csv(folder_lembar / "jawaban.csv")
    raise IsianError(f"{xlsx} tidak ada. Buat dulu dengan lembar_penilaian.py buat.")


def muat_sumber(folder_lembar: Path) -> dict:
    path = folder_lembar / "sumber_RAHASIA.csv"
    if not path.exists():
        raise IsianError(f"{path} tidak ada (dibuat bersama lembar penilaian).")
    return {b["kode"].upper(): [s for s in b["sumber"].split(";") if s] for b in baca_csv(path)}


def muat_sistem(folder_sistem: Path, isi) -> dict:
    notulen = {}
    for rid in isi.rapat:
        f = folder_sistem / "notulen" / f"{rid}.json"
        if f.exists():
            notulen[rid] = json.loads(f.read_text(encoding="utf-8"))
    f = folder_sistem / "jawaban_sistem.json"
    jawaban = {int(k): v for k, v in json.loads(f.read_text(encoding="utf-8")).items()} if f.exists() else {}
    f = folder_sistem / "rapat_sistem.json"
    peta = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return {"notulen": notulen, "jawaban": jawaban, "peta": peta}


def periksa_lembar(isi, poin_mentah: list, jawaban_mentah: list, sumber: dict) -> tuple[list, list]:
    galat, poin, jawaban = [], [], []
    for i, b in enumerate(poin_mentah, 2):
        kode = b.get("poin_kode", "").upper()
        lokasi = f"Poin baris {i} ({kode})"
        if kode not in sumber:
            galat.append(f"{lokasi}: kode tidak dikenal (baris ditambah atau kode diubah?).")
            continue
        kep = _normal_keputusan(b.get("keputusan"))
        kunci = daftar_id(b.get("kunci_id"))
        if kep and kep not in KEPUTUSAN_POIN:
            galat.append(f"{lokasi}: keputusan '{b.get('keputusan')}' harus {', '.join(KEPUTUSAN_POIN)}.")
        if kep == "cocok" and not kunci:
            galat.append(f"{lokasi}: keputusan cocok tetapi kunci_id kosong.")
        rid = normal_id(b.get("rapat_id"))
        for kid in kunci:
            if kid not in isi.kunci:
                galat.append(f"{lokasi}: kunci_id {kid} tidak ada di kunci_jawaban.csv.")
            elif isi.kunci[kid]["rapat_id"] != rid:
                galat.append(f"{lokasi}: kunci_id {kid} milik rapat {isi.kunci[kid]['rapat_id']}, bukan {rid}.")
        poin.append({"kode": kode, "rapat_id": rid, "jenis_poin": b.get("jenis_poin", ""), "keputusan": kep,
                     "kunci": kunci, "sumber": sumber[kode]})
    for i, b in enumerate(jawaban_mentah, 2):
        kode = b.get("jawaban_kode", "").upper()
        lokasi = f"Jawaban baris {i} ({kode})"
        if kode not in sumber:
            galat.append(f"{lokasi}: kode tidak dikenal.")
            continue
        kep = _normal_keputusan(b.get("keputusan"))
        if kep and kep not in KEPUTUSAN_JAWABAN:
            galat.append(f"{lokasi}: keputusan '{b.get('keputusan')}' harus {', '.join(KEPUTUSAN_JAWABAN)}.")
        jawaban.append({"kode": kode, "no": int(b["no"]), "keputusan": kep, "sumber": sumber[kode][0]})
    if galat:
        raise IsianError("Lembar penilaian belum benar:\n" + "\n".join(galat))
    return poin, jawaban


# ---------- Hitung ----------
def _cakupan(isi, sistem) -> dict:
    return {"A": {p["rapat_id"] for p in isi.notulen_manual},
            "B_draf": {rid for rid, d in sistem["notulen"].items() if (d.get("notulen") or {}).get("draf")},
            "B_final": {rid for rid, d in sistem["notulen"].items()
                        if (d.get("notulen") or {}).get("status") == "disetujui"}}


def metrik_poin(isi, poin, rapat: set, sumber_: str, jenis_kunci=None) -> dict:
    kunci = {k: v for k, v in isi.kunci.items() if v["rapat_id"] in rapat
             and (jenis_kunci is None or v["jenis_poin"] == jenis_kunci)}
    ps = [p for p in poin if sumber_ in p["sumber"] and p["rapat_id"] in rapat]
    tercatat, kat = set(), set()
    for p in ps:
        if p["keputusan"] != "cocok":
            continue
        for kid in p["kunci"]:
            if kid in kunci:
                tercatat.add(kid)
                if kategori_benar(kunci[kid]["jenis_poin"], p["jenis_poin"]):
                    kat.add(kid)
    return {"rapat": len(rapat), "kunci": len(kunci), "tercatat": len(tercatat), "kategori_benar": len(kat),
            "persen_tercatat": persen(len(tercatat), len(kunci)), "persen_kategori_benar": persen(len(kat), len(kunci)),
            "poin": len(ps), "salah": sum(p["keputusan"] == "salah" for p in ps),
            "tambahan": sum(p["keputusan"] == "tidak_ada" for p in ps),
            "belum_dinilai": sum(not p["keputusan"] for p in ps)}


def _sumber_tepat_b(q, j, peta) -> bool:
    id_app = (peta.get(q["rapat_id"]) or {}).get("id_aplikasi") if q["rapat_id"] else None
    return any(abs(float(s.get("detik", -1e9)) - q["detik_sumber"]) <= JENDELA_SUMBER
               and (id_app is None or s.get("rapat_id") == id_app) for s in (j or {}).get("sumber", []))


def metrik_jawaban(isi, jawaban, sistem, pertanyaan: set, sumber_: str) -> dict:
    rows = {j["no"]: j for j in jawaban if j["sumber"] == sumber_ and j["no"] in pertanyaan}
    layak = [no for no in pertanyaan if isi.pertanyaan[no]["detik_sumber"] is not None
             and not POLA_TIDAK_ADA.match(isi.pertanyaan[no]["jawaban_benar"])]
    tepat = 0
    for no in layak:
        q = isi.pertanyaan[no]
        if sumber_ == "A":
            d = (isi.jawaban_manual.get(no) or {}).get("detik_ditemukan")
            tepat += d is not None and abs(d - q["detik_sumber"]) <= JENDELA_SUMBER
        else:
            tepat += _sumber_tepat_b(q, sistem["jawaban"].get(no), sistem["peta"])
    benar = sum(r["keputusan"] == "benar" for r in rows.values())
    return {"pertanyaan": len(pertanyaan), "dijawab": len(rows), "benar": benar,
            "persen_benar": persen(benar, len(pertanyaan)), "belum_dinilai": sum(not r["keputusan"] for r in rows.values()),
            "sumber_layak": len(layak), "sumber_tepat": tepat, "persen_sumber_tepat": persen(tepat, len(layak))}


def _rata(xs):
    xs = [x for x in xs if x is not None]
    return round(mean(xs), 2) if xs else None


def _hemat(a, b):
    return round(100.0 * (a - b) / a, 1) if a and b is not None else None


def waktu_b_rapat(d: dict) -> dict | None:
    r, n = d.get("rapat") or {}, d.get("notulen") or {}
    if n.get("status") != "disetujui":
        return None
    proses = sum(float(r.get(k) or 0) for k in ("waktu_transkripsi_detik", "waktu_indeks_detik", "waktu_notulen_detik"))
    tunggu = float(r.get("tunggu_batas_stt_detik") or 0) + float(r.get("tunggu_batas_notulen_detik") or 0)
    koreksi = float(n.get("durasi_aktif_detik") or 0)
    return {"proses": proses, "tunggu": tunggu, "koreksi": koreksi, "total": proses + koreksi,
            "durasi_rekaman": float(r.get("durasi_detik") or 0)}


def metrik_waktu(isi, sistem, rapat: set, pertanyaan: set) -> dict:
    a_not = {rid: isi.waktu_notulen[rid] for rid in rapat if rid in isi.waktu_notulen}
    b_not = {rid: w for rid in rapat if rid in sistem["notulen"] and (w := waktu_b_rapat(sistem["notulen"][rid]))}
    pasangan = sorted(set(a_not) & set(b_not))
    a_jwb = {no: isi.waktu_pertanyaan[no] for no in pertanyaan if no in isi.waktu_pertanyaan}
    b_jwb = {no: j for no in pertanyaan if (j := sistem["jawaban"].get(no)) and not j.get("galat")}
    pasangan_j = sorted(set(a_jwb) & set(b_jwb))
    return {
        "notulen": {
            "n_a": len(a_not), "n_b": len(b_not), "n_pasangan": len(pasangan),
            "a": _rata(a_not.values()), "b_total": _rata(w["total"] for w in b_not.values()),
            "b_proses": _rata(w["proses"] for w in b_not.values()),
            "b_tunggu_batas": _rata(w["tunggu"] for w in b_not.values()),
            "b_koreksi": _rata(w["koreksi"] for w in b_not.values()),
            "b_total_tanpa_tunggu": _rata(w["total"] - w["tunggu"] for w in b_not.values()),
            "hemat_persen": _hemat(_rata(a_not[r] for r in pasangan), _rata(b_not[r]["total"] for r in pasangan)),
            "hemat_persen_tanpa_tunggu": _hemat(_rata(a_not[r] for r in pasangan),
                                                _rata(b_not[r]["total"] - b_not[r]["tunggu"] for r in pasangan)),
        },
        "jawaban": {
            "n_a": len(a_jwb), "n_b": len(b_jwb), "n_pasangan": len(pasangan_j),
            "a": _rata(a_jwb.values()), "b": _rata(j["waktu_jawab_detik"] for j in b_jwb.values()),
            "b_tunggu_batas": _rata(j.get("tunggu_batas_detik", 0.0) for j in b_jwb.values()),
            "b_tanpa_tunggu": _rata(j["waktu_jawab_detik"] - j.get("tunggu_batas_detik", 0.0) for j in b_jwb.values()),
            "hemat_persen": _hemat(_rata(a_jwb[n] for n in pasangan_j),
                                   _rata(b_jwb[n]["waktu_jawab_detik"] for n in pasangan_j)),
        },
    }


def ringkas(isi, poin, jawaban, sistem, cakupan, rapat: set, pertanyaan: set) -> dict:
    return {
        "rapat": len(rapat), "pertanyaan": len(pertanyaan),
        "rq1": {"poin": {s: metrik_poin(isi, poin, rapat & cakupan[s], s) for s in ("A", "B_final", "B_draf")},
                "jawaban": {s: metrik_jawaban(isi, jawaban, sistem, pertanyaan, s) for s in ("A", "B")}},
        "rq2": metrik_waktu(isi, sistem, rapat, pertanyaan),
    }


def hitung(isi, poin, jawaban, sistem) -> dict:
    cakupan = _cakupan(isi, sistem)
    semua_r, semua_q = set(isi.rapat), set(isi.pertanyaan)
    dummy = sorted(rid for rid, b in isi.rapat.items()
                   if "dummy" in f"{rid} {b.get('judul', '')} {b.get('catatan', '')} {b.get('file_audio', '')}".lower())
    hasil = {"dibuat_pada": datetime.now().astimezone().isoformat(timespec="seconds"), "rapat_dummy": dummy,
             "jumlah_rapat": len(semua_r), "jumlah_pertanyaan": len(semua_q),
             "jumlah_kunci": len(isi.kunci), "jendela_sumber_detik": JENDELA_SUMBER,
             "keseluruhan": ringkas(isi, poin, jawaban, sistem, cakupan, semua_r, semua_q)}
    hasil["per_jenis_kunci"] = {jk: {s: metrik_poin(isi, poin, semua_r & cakupan[s], s, jk)
                                     for s in ("A", "B_final", "B_draf")} for jk in JENIS_KUNCI}
    for nama, kolom in (("per_jenis_rapat", "jenis_rapat"), ("per_bahasa_rapat", "bahasa_rapat")):
        kelompok = {}
        for nilai in sorted({b[kolom] for b in isi.rapat.values()}):
            r = {rid for rid, b in isi.rapat.items() if b[kolom] == nilai}
            q = {no for no, p in isi.pertanyaan.items() if p["rapat_id"] in r}
            kelompok[nilai] = ringkas(isi, poin, jawaban, sistem, cakupan, r, q)
        lintas = {no for no, p in isi.pertanyaan.items() if not p["rapat_id"]}
        if lintas:
            kelompok["lintas rapat (pertanyaan saja)"] = ringkas(isi, poin, jawaban, sistem, cakupan, set(), lintas)
        hasil[nama] = kelompok

    # Kelengkapan: hanya angka dari data yang ada; yang kurang ditulis
    kurang = []
    for s, nama in (("A", "notulen manual (A)"), ("B_draf", "notulen sistem (B draf)"),
                    ("B_final", "notulen B yang disetujui")):
        hilang = sorted(semua_r - cakupan[s])
        if hilang:
            kurang.append(f"{nama} belum ada untuk rapat: {', '.join(hilang)}")
    belum_poin = sum(not p["keputusan"] for p in poin)
    belum_jwb = sum(not j["keputusan"] for j in jawaban)
    if belum_poin or belum_jwb:
        kurang.append(f"belum dinilai: {belum_poin} poin dan {belum_jwb} jawaban di lembar penilaian")
    for s in ("A", "B"):
        n = sum(j["sumber"] == s for j in jawaban)
        if n < len(semua_q):
            kurang.append(f"jawaban {s} baru {n} dari {len(semua_q)} pertanyaan")
    w = hasil["keseluruhan"]["rq2"]
    if w["notulen"]["n_a"] < len(semua_r):
        kurang.append(f"waktu notulen manual baru {w['notulen']['n_a']} dari {len(semua_r)} rapat")
    if w["notulen"]["n_b"] < len(semua_r):
        kurang.append(f"waktu B (notulen disetujui) baru {w['notulen']['n_b']} dari {len(semua_r)} rapat")
    if w["jawaban"]["n_a"] < len(semua_q):
        kurang.append(f"waktu mencari jawaban manual baru {w['jawaban']['n_a']} dari {len(semua_q)} pertanyaan")
    hasil["lengkap"] = not kurang
    hasil["kekurangan"] = kurang
    hasil["peringatan_isian"] = isi.peringatan

    per_rapat = []
    for rid, b in isi.rapat.items():
        baris = {"rapat_id": rid, "judul": b["judul"], "jenis_rapat": b["jenis_rapat"], "bahasa_rapat": b["bahasa_rapat"],
                 "kunci": sum(1 for k in isi.kunci.values() if k["rapat_id"] == rid)}
        for s in ("A", "B_final", "B_draf"):
            ada = rid in cakupan[s]
            m = metrik_poin(isi, poin, {rid}, s)
            baris.update({f"tercatat_{s}": m["tercatat"] if ada else "", f"kategori_benar_{s}": m["kategori_benar"] if ada else "",
                          f"salah_{s}": m["salah"] if ada else ""})
        wb = waktu_b_rapat(sistem["notulen"][rid]) if rid in sistem["notulen"] else None
        baris.update({"waktu_notulen_A_detik": isi.waktu_notulen.get(rid, ""),
                      "waktu_notulen_B_detik": round(wb["total"], 1) if wb else "",
                      "proses_sistem_B_detik": round(wb["proses"], 1) if wb else "",
                      "tunggu_batas_B_detik": round(wb["tunggu"], 1) if wb else "",
                      "koreksi_notulis_B_detik": round(wb["koreksi"], 1) if wb else "",
                      "durasi_rekaman_detik": round(wb["durasi_rekaman"], 1) if wb else ""})
        per_rapat.append(baris)
    hasil["per_rapat"] = per_rapat
    return hasil


# ---------- Tabel Markdown ----------
def _p(m: dict, a: str, b: str) -> str:
    """'85,0% (34/40)' untuk metrik poin kunci; '–' bila belum ada data."""
    return "–" if m.get(b) is None else f"{m[b]:.1f}% ({m[a]}/{m['kunci']})".replace(".", ",", 1)


def _pj(m: dict) -> str:
    return "–" if m["persen_benar"] is None else f"{m['benar']}/{m['pertanyaan']} ({m['persen_benar']:.1f}%)".replace(".", ",")


def _ps(m: dict) -> str:
    return "–" if m["persen_sumber_tepat"] is None else \
        f"{m['sumber_tepat']}/{m['sumber_layak']} ({m['persen_sumber_tepat']:.1f}%)".replace(".", ",")


def _w(x) -> str:
    return "–" if x is None else format_durasi(x)


def _h(x) -> str:
    return "–" if x is None else f"{x:.1f}%".replace(".", ",")


def tabel_utama(k: dict, n_q: int) -> list[str]:
    p, j, w = k["rq1"]["poin"], k["rq1"]["jawaban"], k["rq2"]
    a, b, d = p["A"], p["B_final"], p["B_draf"]
    baris = [
        ("RQ1", "Poin kunci tercatat (apa pun kategorinya)", _p(a, "tercatat", "persen_tercatat"),
         _p(b, "tercatat", "persen_tercatat")),
        ("RQ1", "Poin kunci tercatat dengan kategori benar", _p(a, "kategori_benar", "persen_kategori_benar"),
         _p(b, "kategori_benar", "persen_kategori_benar")),
        ("RQ1", "Jumlah poin salah", str(a["salah"]) if a["rapat"] else "–", str(b["salah"]) if b["rapat"] else "–"),
        ("RQ1", f"Jawaban benar (dari {n_q} pertanyaan)", _pj(j["A"]), _pj(j["B"])),
        ("RQ1", f"Jawaban menyebut menit sumber yang tepat (±{JENDELA_SUMBER:.0f} detik)", _ps(j["A"]), _ps(j["B"])),
        ("RQ1", "Poin kunci tercatat: draf sistem sebelum dikoreksi notulis", "–", _p(d, "tercatat", "persen_tercatat")),
        ("RQ1", "Kategori benar: draf sistem sebelum dikoreksi notulis", "–",
         _p(d, "kategori_benar", "persen_kategori_benar")),
        ("RQ1", "Jumlah poin salah: draf sistem sebelum dikoreksi notulis", "–", str(d["salah"]) if d["rapat"] else "–"),
        ("RQ2", "Rata-rata waktu membuat notulen per rapat", _w(w["notulen"]["a"]), _w(w["notulen"]["b_total"])),
        ("RQ2", "– proses sistem (transkripsi + indeks + notulen)", "–", _w(w["notulen"]["b_proses"])),
        ("RQ2", "– di antaranya menunggu batas token per menit Groq", "–", _w(w["notulen"]["b_tunggu_batas"])),
        ("RQ2", "– koreksi notulis sampai Setujui", "–", _w(w["notulen"]["b_koreksi"])),
        ("RQ2", "Penghematan waktu membuat notulen", "–", _h(w["notulen"]["hemat_persen"])),
        ("RQ2", "Rata-rata waktu mencari jawaban per pertanyaan", _w(w["jawaban"]["a"]), _w(w["jawaban"]["b"])),
        ("RQ2", "– di antaranya menunggu batas token per menit Groq", "–", _w(w["jawaban"]["b_tunggu_batas"])),
        ("RQ2", "Penghematan waktu mencari jawaban", "–", _h(w["jawaban"]["hemat_persen"])),
    ]
    return ["| RQ | Metrik | A: manual | B: sistem |", "|---|---|---|---|"] + [f"| {' | '.join(b)} |" for b in baris]


def tabel_kelompok(kelompok: dict, judul_kolom: str) -> list[str]:
    rq1 = [f"| {judul_kolom} | Rapat | Pertanyaan | Tercatat A | Tercatat B | Kategori benar A | Kategori benar B "
           "| Poin salah A | Poin salah B | Jawaban benar A | Jawaban benar B |", "|---|" + "---|" * 10]
    rq2 = [f"| {judul_kolom} | Waktu notulen A | Waktu notulen B | Tunggu batas Groq (notulen B) "
           "| Waktu jawab A | Waktu jawab B | Tunggu batas Groq (jawab B) |", "|---|" + "---|" * 6]
    for nama, k in kelompok.items():
        p, j, w = k["rq1"]["poin"], k["rq1"]["jawaban"], k["rq2"]
        rq1.append(f"| {nama} | {k['rapat']} | {k['pertanyaan']} | "
                   f"{_p(p['A'], 'tercatat', 'persen_tercatat')} | {_p(p['B_final'], 'tercatat', 'persen_tercatat')} | "
                   f"{_p(p['A'], 'kategori_benar', 'persen_kategori_benar')} | "
                   f"{_p(p['B_final'], 'kategori_benar', 'persen_kategori_benar')} | "
                   f"{p['A']['salah'] if p['A']['rapat'] else '–'} | {p['B_final']['salah'] if p['B_final']['rapat'] else '–'} | "
                   f"{_pj(j['A'])} | {_pj(j['B'])} |")
        rq2.append(f"| {nama} | {_w(w['notulen']['a'])} | {_w(w['notulen']['b_total'])} | "
                   f"{_w(w['notulen']['b_tunggu_batas'])} | {_w(w['jawaban']['a'])} | {_w(w['jawaban']['b'])} | "
                   f"{_w(w['jawaban']['b_tunggu_batas'])} |")
    return ["**RQ1**", ""] + rq1 + ["", "**RQ2**", ""] + rq2


def tulis_markdown(hasil: dict) -> str:
    k = hasil["keseluruhan"]
    out = ["# Hasil metrik uji A (manual) vs B (sistem)", "",
           f"Dibuat otomatis oleh `eval/hitung_metrik.py` pada {hasil['dibuat_pada']}. "
           f"{hasil['jumlah_rapat']} rapat, {hasil['jumlah_kunci']} poin kunci, {hasil['jumlah_pertanyaan']} pertanyaan.", ""]
    if hasil.get("rapat_dummy"):
        out += [f"> **DATA DUMMY — BUKAN HASIL UJI.** Rapat berlabel dummy: {', '.join(hasil['rapat_dummy'])}. "
                "Jangan pakai angka ini di laporan atau slide.", ""]
    if hasil["lengkap"]:
        out += ["Status data: **LENGKAP**.", ""]
    else:
        out += ["Status data: **BELUM LENGKAP**. Angka di bawah hanya dari data yang sudah ada:", ""]
        out += [f"- {x}" for x in hasil["kekurangan"]] + [""]
    out += ["## Tabel utama", ""] + tabel_utama(k, hasil["jumlah_pertanyaan"]) + [""]
    out += ["B: sistem = notulen yang sudah dikoreksi dan disetujui penguji B; waktunya = proses sistem + koreksi "
            "notulis. Baris \"draf sistem\" menilai notulen buatan sistem sebelum dikoreksi. Penghematan dihitung "
            "dari rapat/pertanyaan yang punya waktu A dan B.", ""]
    out += ["## Per jenis rapat", ""] + tabel_kelompok(hasil["per_jenis_rapat"], "Jenis rapat") + [""]
    out += ["## Per bahasa rapat", ""] + tabel_kelompok(hasil["per_bahasa_rapat"], "Bahasa rapat") + [""]
    out += ["## Poin kunci tercatat per jenis poin", "",
            "| Jenis poin kunci | Jumlah | Tercatat A | Tercatat B | Kategori benar A | Kategori benar B |",
            "|---|---|---|---|---|---|"]
    for jk, m in hasil["per_jenis_kunci"].items():
        out.append(f"| {jk} | {m['A']['kunci'] or m['B_final']['kunci']} | {_p(m['A'], 'tercatat', 'persen_tercatat')} | "
                   f"{_p(m['B_final'], 'tercatat', 'persen_tercatat')} | "
                   f"{_p(m['A'], 'kategori_benar', 'persen_kategori_benar')} | "
                   f"{_p(m['B_final'], 'kategori_benar', 'persen_kategori_benar')} |")
    out += ["", "## Definisi", "",
            "- **Poin kunci tercatat**: poin kunci yang dicocokkan penilai dengan sedikitnya satu poin notulen "
            "berkeputusan *cocok*, apa pun kategori poin itu.",
            "- **Kategori benar**: poin kunci yang tercatat oleh poin berkategori sama (kunci *tenggat* dianggap "
            "benar bila tercatat sebagai *tugas* atau *tenggat*).",
            "- **Poin salah**: poin berkeputusan *salah* (keliru atau tidak pernah dibahas).",
            "- **Tunggu batas Groq**: waktu menunggu batas token/permintaan per menit Groq (HTTP 429) sebelum "
            "mencoba lagi; sudah termasuk dalam waktu B, ditampilkan terpisah.", ""]
    return "\n".join(out)


# ---------- Grafik ----------
WARNA = {"A": "#257de0", "B": "#f47230", "tunggu": "#00b894", "koreksi": "#f2a600"}  # urutan palet tervalidasi
TINTA, TINTA_2, GARIS, SUMBU = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
TEBAL_PX, CELAH_PX, SUDUT_PX = 18, 2, 4


def _gaya(plt):
    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9, "text.color": TINTA,
                         "axes.edgecolor": SUMBU, "axes.labelcolor": TINTA_2, "xtick.color": TINTA_2,
                         "ytick.color": TINTA, "axes.spines.top": False, "axes.spines.right": False})


class _Skala:
    """Konversi piksel → satuan data untuk sumbu yang batasnya sudah tetap (batang horizontal)."""

    def __init__(self, ax):
        bbox = ax.get_window_extent()
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        self.dx, self.dy = (x1 - x0) / bbox.width, abs(y1 - y0) / bbox.height


def _batang(ax, sk, y, x0, panjang, warna, ujung_bulat=True):
    """Batang horizontal: ujung data membulat 4 px, pangkal persegi."""
    from matplotlib.patches import FancyBboxPatch, Rectangle

    if panjang <= 0:
        return
    tinggi = TEBAL_PX * sk.dy
    rx, ry = SUDUT_PX * sk.dx, SUDUT_PX * sk.dy
    if ujung_bulat and panjang > 2 * rx:
        ax.add_patch(FancyBboxPatch((x0, y - tinggi / 2), panjang, tinggi, boxstyle=f"round,pad=0,rounding_size={rx}",
                                    mutation_aspect=ry / rx, facecolor=warna, edgecolor="none", zorder=3))
        ax.add_patch(Rectangle((x0, y - tinggi / 2), panjang - rx, tinggi, facecolor=warna, edgecolor="none", zorder=3))
    else:
        ax.add_patch(Rectangle((x0, y - tinggi / 2), panjang, tinggi, facecolor=warna, edgecolor="none", zorder=3))


def _sumbu(ax, label_y, xmaks, xlabel):
    ax.set_xlim(0, xmaks)
    ax.set_ylim(len(label_y) - 0.5, -0.5)
    ax.set_yticks(range(len(label_y)), label_y)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GARIS, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel(xlabel)


def _legenda(fig, item):
    from matplotlib.patches import Patch

    fig.legend(handles=[Patch(facecolor=w, label=n) for n, w in item], loc="upper left", ncol=len(item),
               frameon=False, bbox_to_anchor=(0.01, 0.93), labelcolor=TINTA_2, handlelength=1.0, handleheight=1.0)


def _judul(fig, judul, sub):
    fig.text(0.01, 0.985, judul, fontsize=11, fontweight="semibold", color=TINTA, va="top")
    if sub:
        fig.text(0.99, 0.985, sub, fontsize=8, color=TINTA_2, va="top", ha="right")


def grafik_kelompok_persen(path: Path, judul: str, sub: str, label: list, nilai_a: list, nilai_b: list,
                           panel: list | None = None) -> Path:
    """Batang horizontal berkelompok A vs B, skala 0–100%. panel = [(judul_panel, nilai_a, nilai_b), ...]."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _gaya(plt)
    panel = panel or [("", nilai_a, nilai_b)]
    tinggi = 1.25 + 0.55 * len(label)
    fig, axes = plt.subplots(1, len(panel), figsize=(8.0 if len(panel) > 1 else 7.0, tinggi), dpi=200,
                             sharey=True, squeeze=False)
    fig.subplots_adjust(top=1 - 0.62 / tinggi, bottom=0.45 / tinggi + 0.05, left=0.2, right=0.97, wspace=0.12)
    for ax, (jp, va, vb) in zip(axes[0], panel):
        _sumbu(ax, label, 112, "persen")
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        if jp:
            ax.set_title(jp, loc="left", fontsize=9, color=TINTA, pad=4)
        sk = _Skala(ax)
        geser = (TEBAL_PX / 2 + CELAH_PX / 2) * sk.dy
        for i, (a, b) in enumerate(zip(va, vb)):
            for v, w, y in ((a, WARNA["A"], i - geser), (b, WARNA["B"], i + geser)):
                if v is None:
                    ax.text(1, y, "belum ada", va="center", fontsize=7, color=TINTA_2)
                    continue
                _batang(ax, sk, y, 0, v, w)
                ax.text(v + 1.5, y, f"{v:.0f}%", va="center", fontsize=7, color=TINTA)
    _judul(fig, judul, sub)
    _legenda(fig, [("A: manual", WARNA["A"]), ("B: sistem", WARNA["B"])])
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def grafik_rq2(path: Path, w: dict, judul: str = "RQ2: rata-rata waktu") -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _gaya(plt)
    n, j = w["notulen"], w["jawaban"]
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 2.6), dpi=200)
    fig.subplots_adjust(top=0.66, bottom=0.2, left=0.1, right=0.97, wspace=0.35)
    data = [
        ("Membuat notulen (menit per rapat)", 60.0, n["a"],
         [(max(0.0, (n["b_proses"] or 0) - (n["b_tunggu_batas"] or 0)), WARNA["B"]),
          (n["b_tunggu_batas"] or 0, WARNA["tunggu"]), (n["b_koreksi"] or 0, WARNA["koreksi"])],
         n["b_total"], "menit"),
        ("Mencari jawaban (detik per pertanyaan)", 1.0, j["a"],
         [(j["b_tanpa_tunggu"] or 0, WARNA["B"]), (j["b_tunggu_batas"] or 0, WARNA["tunggu"])], j["b"], "detik"),
    ]
    for ax, (jp, satuan, a, bagian_b, total_b, label_x) in zip(axes, data):
        nilai = [x / satuan for x in (a, total_b) if x is not None]
        xmaks = (max(nilai) * 1.25) if nilai else 1.0
        _sumbu(ax, ["A: manual", "B: sistem"], xmaks, label_x)
        ax.set_title(jp, loc="left", fontsize=9, color=TINTA, pad=4)
        sk = _Skala(ax)
        if a is not None:
            _batang(ax, sk, 0, 0, a / satuan, WARNA["A"])
            ax.text(a / satuan + xmaks * 0.015, 0, f"{a / satuan:.1f}".replace(".", ","), va="center", fontsize=8)
        else:
            ax.text(xmaks * 0.01, 0, "belum ada", va="center", fontsize=7, color=TINTA_2)
        if total_b is not None:
            x, isi_ = 0.0, [(v / satuan, c) for v, c in bagian_b if v > 0]
            for k, (v, c) in enumerate(isi_):
                celah = CELAH_PX * sk.dx if k else 0.0
                _batang(ax, sk, 1, x + celah, v - celah, c, ujung_bulat=k == len(isi_) - 1)
                x += v
            ax.text(total_b / satuan + xmaks * 0.015, 1, f"{total_b / satuan:.1f}".replace(".", ","), va="center",
                    fontsize=8)
        else:
            ax.text(xmaks * 0.01, 1, "belum ada", va="center", fontsize=7, color=TINTA_2)
    _judul(fig, judul, "tunggu batas Groq sudah termasuk dalam waktu B")
    _legenda(fig, [("A: manual", WARNA["A"]), ("B: proses sistem", WARNA["B"]),
                   ("B: tunggu batas token/menit Groq", WARNA["tunggu"]), ("B: koreksi notulis", WARNA["koreksi"])])
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def buat_grafik(hasil: dict, folder_hasil: Path) -> list[Path]:
    k = hasil["keseluruhan"]
    p, j = k["rq1"]["poin"], k["rq1"]["jawaban"]
    tanda = "DATA DUMMY, BUKAN HASIL UJI — " if hasil.get("rapat_dummy") else ""
    berkas = [grafik_kelompok_persen(
        folder_hasil / "grafik_rq1.png", tanda + "RQ1: kualitas notulen dan jawaban", "B = notulen yang disetujui",
        ["Poin kunci tercatat", "Kategori benar", "Jawaban benar"],
        [p["A"]["persen_tercatat"], p["A"]["persen_kategori_benar"], j["A"]["persen_benar"]],
        [p["B_final"]["persen_tercatat"], p["B_final"]["persen_kategori_benar"], j["B"]["persen_benar"]]),
        grafik_rq2(folder_hasil / "grafik_rq2.png", k["rq2"], tanda + "RQ2: rata-rata waktu")]
    for nama, judul in (("per_jenis_rapat", "Poin kunci per jenis rapat"),
                        ("per_bahasa_rapat", "Poin kunci per bahasa rapat")):
        kel = {g: v for g, v in hasil[nama].items() if v["rq1"]["poin"]["A"]["rapat"] or v["rq1"]["poin"]["B_final"]["rapat"]}
        if not kel:
            continue
        label = list(kel)
        ambil = lambda s, m: [kel[g]["rq1"]["poin"][s][m] for g in label]  # noqa: E731
        berkas.append(grafik_kelompok_persen(
            folder_hasil / f"grafik_{nama}.png", tanda + judul, "B = notulen yang disetujui", label, [], [],
            panel=[("Tercatat (apa pun kategorinya)", ambil("A", "persen_tercatat"), ambil("B_final", "persen_tercatat")),
                   ("Kategori benar", ambil("A", "persen_kategori_benar"), ambil("B_final", "persen_kategori_benar"))]))
    return berkas


# ---------- Utama ----------
def jalankan(folder_kerja: Path, grafik: bool = True, cetak=print) -> dict:
    isi = muat(folder_kerja / "isian", "metrik", cek_audio=False)
    folder_lembar = folder_kerja / "lembar"
    poin, jawaban = periksa_lembar(isi, *muat_lembar(folder_lembar), muat_sumber(folder_lembar))
    sistem = muat_sistem(folder_kerja / "sistem", isi)
    hasil = hitung(isi, poin, jawaban, sistem)
    folder_hasil = folder("hasil", folder_kerja)
    md = tulis_markdown(hasil)
    (folder_hasil / "hasil_metrik.md").write_text(md, encoding="utf-8")
    (folder_hasil / "hasil_metrik.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    tulis_csv(folder_hasil / "per_rapat.csv", hasil["per_rapat"])
    if grafik:
        hasil["grafik"] = [str(p) for p in buat_grafik(hasil, folder_hasil)]
    cetak(md.split("## Per jenis rapat")[0])
    if hasil["rapat_dummy"]:
        cetak("PERINGATAN: isian berisi rapat berlabel dummy. Angka ini BUKAN hasil uji.")
    cetak(f"Tersimpan di {folder_hasil}: hasil_metrik.md, hasil_metrik.json, per_rapat.csv"
          + (", grafik_*.png" if grafik else ""))
    return hasil


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", type=Path, default=EVAL_DIR, help="folder kerja (bawaan data/eval)")
    ap.add_argument("--tanpa-grafik", action="store_true")
    a = ap.parse_args(argv)
    try:
        jalankan(a.folder, grafik=not a.tanpa_grafik)
    except IsianError as e:
        print(f"Gagal:\n{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
