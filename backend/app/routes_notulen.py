"""Endpoint notulen: lihat, koreksi notulis, setujui, ekspor, dan pencatatan waktu (RQ2)."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlmodel import Session, select

from . import jobs
from .auth import wajib_login
from .bukti import BAGIAN_BERBUKTI, ringkasan_status, verifikasi_notulen
from .db import (STATUS_MENUNGGU, STATUS_NOTULEN, STATUS_TRANSKRIPSI, Notulen, Rapat,
                 get_session, sebagai_utc)
from .ekspor import buat_docx, buat_pdf, nama_file

router = APIRouter(prefix="/api/rapat/{rapat_id}/notulen", tags=["notulen"],
                   dependencies=[Depends(wajib_login)])

DRAF, DISETUJUI = "draf", "disetujui"
# Satu laporan waktu aktif dari browser paling banyak sebesar ini (mencegah angka tak wajar)
MAKS_DETIK_PER_LAPORAN = 120.0


def _rapat_dan_notulen(session: Session, rapat_id: int) -> tuple[Rapat, Notulen]:
    r = session.get(Rapat, rapat_id)
    if r is None:
        raise HTTPException(404, "Rapat tidak ditemukan")
    n = session.exec(select(Notulen).where(Notulen.rapat_id == rapat_id)).first()
    if n is None:
        raise HTTPException(404, "Notulen belum dibuat")
    return r, n


def _wajib_draf(n: Notulen) -> None:
    if n.status != DRAF:
        raise HTTPException(409, "Notulen sudah disetujui. Klik 'Edit lagi' untuk mengubahnya.")


def statistik_koreksi(draf: dict, akhir: dict) -> dict:
    """Perbandingan hasil asli sistem dengan versi notulis (berdasarkan id poin)."""
    id_draf = {p["id"] for b in BAGIAN_BERBUKTI for p in draf.get(b, [])}
    semua = [p for b in BAGIAN_BERBUKTI for p in akhir.get(b, [])]
    id_akhir = {p["id"] for p in semua}
    return {
        "poin_sistem": len(id_draf),
        "dipertahankan_tanpa_ubah": sum(1 for p in semua if p["id"] in id_draf and not p.get("diedit")),
        "diedit": sum(1 for p in semua if p["id"] in id_draf and p.get("diedit")),
        "dihapus": len(id_draf - id_akhir),
        "ditambah_notulis": sum(1 for p in semua if p["id"] not in id_draf),
        "ringkasan_diedit": draf.get("ringkasan", "") != akhir.get("ringkasan", ""),
    }


def _keluaran(r: Rapat, n: Notulen) -> dict:
    isi = json.loads(n.isi_json)
    return {
        "rapat_id": r.id, "status": n.status, "model_llm": n.model_llm,
        "waktu_proses_detik": n.waktu_proses_detik,
        "dibuat_pada": sebagai_utc(n.dibuat_pada), "diperbarui_pada": sebagai_utc(n.diperbarui_pada),
        "dibuka_pertama_pada": sebagai_utc(n.dibuka_pertama_pada),
        "disetujui_pada": sebagai_utc(n.disetujui_pada),
        "durasi_aktif_detik": round(n.durasi_aktif_detik, 1),
        "durasi_total_detik": round(n.durasi_total_detik, 1),
        "statistik_koreksi": statistik_koreksi(json.loads(n.draf_json), isi),
        "isi": isi,
    }


@router.get("")
def lihat(rapat_id: int, draf: bool = False, session: Session = Depends(get_session)):
    """draf=true: sertakan juga notulen asli buatan sistem sebelum dikoreksi notulis (untuk alat uji eval/)."""
    r, n = _rapat_dan_notulen(session, rapat_id)
    keluaran = _keluaran(r, n)
    if draf:
        keluaran["draf"] = json.loads(n.draf_json)
    return keluaran


# ---------- Koreksi notulis ----------
class PoinEdit(BaseModel):
    id: Optional[str] = None
    isi: str
    kutipan: str = ""
    detik: float = 0.0
    penanggung_jawab: str = ""
    tenggat: str = ""


class NotulenEdit(BaseModel):
    ringkasan: str
    keputusan: list[PoinEdit] = []
    tugas: list[PoinEdit] = []
    poin_penting: list[PoinEdit] = []


def terapkan_edit(lama: dict, edit: NotulenEdit, segmen: list) -> dict:
    """Gabungkan suntingan notulis dengan notulen lama, lalu verifikasi ulang bukti."""
    lama_per_id = {p["id"]: (b, p) for b in BAGIAN_BERBUKTI for p in lama.get(b, [])}
    baru = {"ringkasan": edit.ringkasan.strip()}
    for bagian in BAGIAN_BERBUKTI:
        daftar = []
        for pe in getattr(edit, bagian):
            if not pe.isi.strip():
                continue  # poin kosong dianggap dihapus
            nilai = {"isi": pe.isi.strip(), "kutipan": pe.kutipan.strip(), "detik": max(0.0, pe.detik)}
            if bagian == "tugas":
                nilai |= {"penanggung_jawab": pe.penanggung_jawab.strip(), "tenggat": pe.tenggat.strip()}
            if pe.id in lama_per_id:
                bagian_lama, p_lama = lama_per_id[pe.id]
                p = {k: v for k, v in p_lama.items() if k not in ("penanggung_jawab", "tenggat")}
                bukti_berubah = (nilai["kutipan"] != p_lama.get("kutipan", "")
                                 or abs(nilai["detik"] - float(p_lama.get("detik", 0))) > 0.05)
                isi_berubah = (bukti_berubah or bagian != bagian_lama
                               or any(nilai[k] != p_lama.get(k, "") for k in nilai if k not in ("detik",)))
                p.update(nilai)
                if bukti_berubah:
                    p.pop("detik_llm", None)  # verifikasi ulang memakai detik baru dari notulis
                if isi_berubah:
                    p["diedit"] = True
            else:
                p = {"id": uuid.uuid4().hex[:10], "sumber": "notulis", **nilai}
            daftar.append(p)
        baru[bagian] = daftar
    verifikasi_notulen(baru, segmen)
    baru["meta"] = {**lama.get("meta", {}), "jumlah_status": ringkasan_status(baru)}
    return baru


@router.put("")
def simpan(rapat_id: int, edit: NotulenEdit, session: Session = Depends(get_session)):
    r, n = _rapat_dan_notulen(session, rapat_id)
    _wajib_draf(n)
    baru = terapkan_edit(json.loads(n.isi_json), edit, jobs.ambil_segmen(rapat_id))
    n.isi_json = json.dumps(baru, ensure_ascii=False)
    n.diperbarui_pada = datetime.now(timezone.utc)
    session.add(n)
    session.commit()
    session.refresh(n)
    return _keluaran(r, n)


# ---------- Pencatatan waktu notulis (RQ2) ----------
class LaporanWaktu(BaseModel):
    detik: float = 0.0


def _tambah_waktu_aktif(n: Notulen, detik: float) -> None:
    n.durasi_aktif_detik += min(max(0.0, detik), MAKS_DETIK_PER_LAPORAN)


@router.post("/buka")
def buka(rapat_id: int, session: Session = Depends(get_session)):
    """Dipanggil saat halaman notulen dibuka. Mencatat pertama kali notulis membuka draf."""
    r, n = _rapat_dan_notulen(session, rapat_id)
    if n.status == DRAF and n.dibuka_pertama_pada is None:
        n.dibuka_pertama_pada = datetime.now(timezone.utc)
        session.add(n)
        session.commit()
        session.refresh(n)
    return {"dibuka_pertama_pada": sebagai_utc(n.dibuka_pertama_pada)}


@router.post("/waktu")
def lapor_waktu(rapat_id: int, laporan: LaporanWaktu = Body(...),
                session: Session = Depends(get_session)):
    """Browser melaporkan detik aktif (halaman terlihat dan notulis tidak diam) secara berkala."""
    r, n = _rapat_dan_notulen(session, rapat_id)
    if n.status == DRAF:
        _tambah_waktu_aktif(n, laporan.detik)
        session.add(n)
        session.commit()
    return {"durasi_aktif_detik": round(n.durasi_aktif_detik, 1)}


@router.post("/setujui")
def setujui(rapat_id: int, laporan: LaporanWaktu = Body(default=LaporanWaktu()),
            session: Session = Depends(get_session)):
    r, n = _rapat_dan_notulen(session, rapat_id)
    _wajib_draf(n)
    sekarang = datetime.now(timezone.utc)
    _tambah_waktu_aktif(n, laporan.detik)
    if n.dibuka_pertama_pada is None:
        n.dibuka_pertama_pada = sekarang
    n.status = DISETUJUI
    n.disetujui_pada = sekarang
    n.durasi_total_detik = (sekarang - sebagai_utc(n.dibuka_pertama_pada)).total_seconds()
    session.add(n)
    session.commit()
    session.refresh(n)
    return _keluaran(r, n)


@router.post("/buka-kembali")
def buka_kembali(rapat_id: int, session: Session = Depends(get_session)):
    """Kembali ke draf. Waktu aktif terus bertambah; durasi dihitung ulang saat disetujui lagi."""
    r, n = _rapat_dan_notulen(session, rapat_id)
    if n.status == DISETUJUI:
        n.status = DRAF
        session.add(n)
        session.commit()
        session.refresh(n)
    return _keluaran(r, n)


# ---------- Ekspor ----------
@router.get("/ekspor")
def ekspor(rapat_id: int, format: Literal["docx", "pdf"] = "docx",
           session: Session = Depends(get_session)):
    r, n = _rapat_dan_notulen(session, rapat_id)
    if n.status != DISETUJUI:
        raise HTTPException(409, "Hanya notulen yang sudah disetujui yang bisa diekspor.")
    isi = json.loads(n.isi_json)
    n.disetujui_pada = sebagai_utc(n.disetujui_pada)
    if format == "docx":
        data = buat_docx(r, n, isi)
        tipe = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        data = buat_pdf(r, n, isi)
        tipe = "application/pdf"
    from urllib.parse import quote

    nama = nama_file(r, format)
    return Response(data, media_type=tipe, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nama)}"})


# ---------- Susun ulang draf ----------
@router.post("/buat-ulang")
def buat_ulang(rapat_id: int, session: Session = Depends(get_session)):
    """Menyusun ulang draf notulen dari transkrip yang sudah ada (menimpa draf sebelumnya)."""
    r = session.get(Rapat, rapat_id)
    if r is None:
        raise HTTPException(404, "Rapat tidak ditemukan")
    if r.status in (STATUS_MENUNGGU, STATUS_TRANSKRIPSI, STATUS_NOTULEN):
        raise HTTPException(409, "Rapat masih diproses.")
    if not jobs.sudah_ditranskripsi(rapat_id):
        raise HTTPException(400, "Transkrip belum ada.")
    n = session.exec(select(Notulen).where(Notulen.rapat_id == rapat_id)).first()
    if n is not None and n.status == DISETUJUI:
        raise HTTPException(409, "Notulen sudah disetujui; tidak bisa disusun ulang.")
    r.status, r.progres, r.pesan = STATUS_MENUNGGU, 0.0, "Menunggu giliran menyusun ulang notulen."
    session.add(r)
    session.commit()
    session.refresh(r)
    jobs.antrekan(rapat_id, jobs.TAHAP_NOTULEN)
    return r
