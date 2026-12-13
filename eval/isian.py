"""Memuat dan memeriksa isian tim (data/eval/isian/). Dipakai semua skrip eval/.

Tahap:
- "sistem"  : rapat + pertanyaan (cukup untuk jalankan_sistem.py)
- "lembar"  : + kunci_jawaban, notulen_manual, jawaban_manual (lembar_penilaian.py)
- "metrik"  : + waktu_manual (hitung_metrik.py)
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

from umum import (JENIS_KUNCI, JENIS_POIN, JENIS_RAPAT, UJI_DIR, IsianError, baca_tabel, detik_dari_teks,
                  normal_jenis_poin)

TAHAP = {"sistem": ("rapat", "pertanyaan"),
         "lembar": ("rapat", "pertanyaan", "kunci_jawaban", "notulen_manual", "jawaban_manual"),
         "metrik": ("rapat", "pertanyaan", "kunci_jawaban", "notulen_manual", "jawaban_manual", "waktu_manual")}
JUMLAH_RAPAT, JUMLAH_PERTANYAAN = 12, 30  # rancangan uji (PANDUAN_UJI.md)


@dataclass
class Isian:
    rapat: dict = field(default_factory=dict)        # rapat_id → baris
    pertanyaan: dict = field(default_factory=dict)   # no (int) → baris
    kunci: dict = field(default_factory=dict)        # kunci_id → baris
    notulen_manual: list = field(default_factory=list)
    jawaban_manual: dict = field(default_factory=dict)  # no → baris
    waktu_notulen: dict = field(default_factory=dict)   # rapat_id → detik
    waktu_pertanyaan: dict = field(default_factory=dict)  # no → detik
    peringatan: list = field(default_factory=list)


def normal_id(nilai: str) -> str:
    return (nilai or "").strip().upper()


def muat(folder: Path, tahap: str = "metrik", uji_dir: Path = UJI_DIR, cek_audio: bool = True) -> Isian:
    """Lempar IsianError berisi SEMUA kesalahan sekaligus, supaya tim bisa memperbaiki dalam satu kali."""
    galat, isi = [], Isian()
    tabel = {}
    for nama in TAHAP[tahap]:
        try:
            tabel[nama] = baca_tabel(folder, nama)
        except IsianError as e:
            galat.append(str(e))
    if galat:
        raise IsianError("\n".join(galat))

    # rapat.csv
    for i, b in enumerate(tabel["rapat"], 2):
        rid = normal_id(b["rapat_id"])
        lokasi = f"rapat.csv baris {i}"
        if not rid:
            galat.append(f"{lokasi}: rapat_id kosong.")
            continue
        if rid in isi.rapat:
            galat.append(f"{lokasi}: rapat_id {rid} ganda.")
        if b["jenis_rapat"].lower() not in JENIS_RAPAT:
            galat.append(f"{lokasi}: jenis_rapat '{b['jenis_rapat']}' harus salah satu dari {', '.join(JENIS_RAPAT)}.")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", b["tanggal"]):
            galat.append(f"{lokasi}: tanggal '{b['tanggal']}' harus YYYY-MM-DD.")
        if not b["bahasa_rapat"]:
            galat.append(f"{lokasi}: bahasa_rapat kosong (mis. indonesia, campuran, jawa).")
        if not b["judul"]:
            galat.append(f"{lokasi}: judul kosong.")
        if (b.get("izin_peserta") or "").strip().lower() not in ("ya", "y", "yes"):
            galat.append(f"{lokasi}: izin_peserta harus 'ya'. Rekaman hanya boleh dipakai dengan izin peserta rapat.")
        if cek_audio:
            audio = (uji_dir / b["file_audio"]).resolve()
            if not b["file_audio"] or uji_dir.resolve() not in audio.parents:
                galat.append(f"{lokasi}: file_audio harus nama file di {uji_dir}.")
            elif not audio.is_file():
                galat.append(f"{lokasi}: {audio} tidak ditemukan.")
        b = {**b, "rapat_id": rid, "jenis_rapat": b["jenis_rapat"].lower(),
             "bahasa_rapat": b["bahasa_rapat"].strip().lower()}
        isi.rapat[rid] = b

    def cek_rapat(rid, lokasi, boleh_kosong=False):
        if not rid and boleh_kosong:
            return
        if rid not in isi.rapat:
            galat.append(f"{lokasi}: rapat_id '{rid}' tidak ada di rapat.csv.")

    def cek_detik(nilai, lokasi, nama):
        try:
            return detik_dari_teks(nilai)
        except IsianError as e:
            galat.append(f"{lokasi}: {nama}: {e}")

    # pertanyaan.csv
    for i, b in enumerate(tabel["pertanyaan"], 2):
        lokasi = f"pertanyaan.csv baris {i}"
        if not b["no"].isdigit():
            galat.append(f"{lokasi}: no '{b['no']}' harus angka.")
            continue
        no = int(b["no"])
        if no in isi.pertanyaan:
            galat.append(f"{lokasi}: no {no} ganda.")
        rid = normal_id(b["rapat_id"])
        cek_rapat(rid, lokasi, boleh_kosong=True)  # kosong = pertanyaan lintas rapat
        if not b["pertanyaan"] or not b["jawaban_benar"]:
            galat.append(f"{lokasi}: pertanyaan dan jawaban_benar wajib diisi.")
        isi.pertanyaan[no] = {**b, "no": no, "rapat_id": rid,
                              "detik_sumber": cek_detik(b["detik_sumber"], lokasi, "detik_sumber")}

    if tahap == "sistem":
        _selesai(isi, galat)
        return isi

    # kunci_jawaban.csv
    for i, b in enumerate(tabel["kunci_jawaban"], 2):
        lokasi = f"kunci_jawaban.csv baris {i}"
        kid, rid, jenis = normal_id(b["kunci_id"]), normal_id(b["rapat_id"]), normal_jenis_poin(b["jenis_poin"])
        if not kid or kid in isi.kunci:
            galat.append(f"{lokasi}: kunci_id '{kid}' kosong atau ganda.")
            continue
        if " " in kid:
            galat.append(f"{lokasi}: kunci_id '{kid}' tidak boleh berisi spasi.")
        cek_rapat(rid, lokasi)
        if jenis not in JENIS_KUNCI:
            galat.append(f"{lokasi}: jenis_poin '{b['jenis_poin']}' harus {', '.join(JENIS_KUNCI)}.")
        if not b["isi"]:
            galat.append(f"{lokasi}: isi kosong.")
        detik = cek_detik(b["detik"], lokasi, "detik")
        if detik is None:
            isi.peringatan.append(f"{lokasi}: detik kosong (dianjurkan diisi untuk mengecek sumber).")
        isi.kunci[kid] = {**b, "kunci_id": kid, "rapat_id": rid, "jenis_poin": jenis, "detik": detik}

    # notulen_manual.csv
    for i, b in enumerate(tabel["notulen_manual"], 2):
        lokasi = f"notulen_manual.csv baris {i}"
        rid, jenis = normal_id(b["rapat_id"]), normal_jenis_poin(b["jenis_poin"])
        cek_rapat(rid, lokasi)
        if jenis not in JENIS_POIN:
            galat.append(f"{lokasi}: jenis_poin '{b['jenis_poin']}' harus {', '.join(JENIS_POIN)}.")
        if not b["isi"]:
            galat.append(f"{lokasi}: isi kosong.")
        isi.notulen_manual.append({**b, "rapat_id": rid, "jenis_poin": jenis,
                                   "penanggung_jawab": b.get("penanggung_jawab", ""), "tenggat": b.get("tenggat", "")})

    # jawaban_manual.csv
    for i, b in enumerate(tabel["jawaban_manual"], 2):
        lokasi = f"jawaban_manual.csv baris {i}"
        if not b["no"].isdigit() or int(b["no"]) not in isi.pertanyaan:
            galat.append(f"{lokasi}: no '{b['no']}' tidak ada di pertanyaan.csv.")
            continue
        if int(b["no"]) in isi.jawaban_manual:
            galat.append(f"{lokasi}: no {b['no']} ganda.")
        isi.jawaban_manual[int(b["no"])] = {**b, "no": int(b["no"]),
                                            "detik_ditemukan": cek_detik(b.get("detik_ditemukan"), lokasi,
                                                                         "detik_ditemukan")}

    rapat_berkunci = {k["rapat_id"] for k in isi.kunci.values()}
    for rid in isi.rapat:
        if rid not in rapat_berkunci:
            isi.peringatan.append(f"Rapat {rid} belum punya kunci jawaban.")
        if not any(p["rapat_id"] == rid for p in isi.notulen_manual):
            isi.peringatan.append(f"Rapat {rid} belum punya notulen manual (A).")
    for no in isi.pertanyaan:
        if no not in isi.jawaban_manual:
            isi.peringatan.append(f"Pertanyaan {no} belum dijawab penguji A (jawaban_manual.csv).")

    if tahap == "metrik":
        for i, b in enumerate(tabel["waktu_manual"], 2):
            lokasi = f"waktu_manual.csv baris {i}"
            jenis = b["jenis"].strip().lower()
            durasi = cek_detik(b["durasi"], lokasi, "durasi")
            if durasi is None or durasi <= 0:
                galat.append(f"{lokasi}: durasi kosong atau 0.")
                continue
            if jenis == "notulen":
                rid = normal_id(b["rapat_id"])
                cek_rapat(rid, lokasi)
                if rid in isi.waktu_notulen:
                    galat.append(f"{lokasi}: waktu notulen rapat {rid} ganda.")
                isi.waktu_notulen[rid] = durasi
            elif jenis == "pertanyaan":
                if not b["no"].isdigit() or int(b["no"]) not in isi.pertanyaan:
                    galat.append(f"{lokasi}: no '{b['no']}' tidak ada di pertanyaan.csv.")
                    continue
                if int(b["no"]) in isi.waktu_pertanyaan:
                    galat.append(f"{lokasi}: waktu pertanyaan {b['no']} ganda.")
                isi.waktu_pertanyaan[int(b["no"])] = durasi
            else:
                galat.append(f"{lokasi}: jenis '{b['jenis']}' harus 'notulen' atau 'pertanyaan'.")
        for rid in isi.rapat:
            if rid not in isi.waktu_notulen:
                isi.peringatan.append(f"Waktu membuat notulen manual rapat {rid} belum diisi.")
        for no in isi.pertanyaan:
            if no not in isi.waktu_pertanyaan:
                isi.peringatan.append(f"Waktu mencari jawaban manual pertanyaan {no} belum diisi.")

    _selesai(isi, galat)
    return isi


def _selesai(isi: Isian, galat: list) -> None:
    if galat:
        raise IsianError("\n".join(galat))
    if len(isi.rapat) != JUMLAH_RAPAT:
        isi.peringatan.append(f"Jumlah rapat {len(isi.rapat)}, rancangan uji {JUMLAH_RAPAT}.")
    if len(isi.pertanyaan) != JUMLAH_PERTANYAAN:
        isi.peringatan.append(f"Jumlah pertanyaan {len(isi.pertanyaan)}, rancangan uji {JUMLAH_PERTANYAAN}.")
