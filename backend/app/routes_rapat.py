"""Endpoint rapat: unggah audio, status, transkrip, audio."""
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, delete, select

from . import config, jobs, waktu
from .auth import wajib_login
from .db import (JENIS_RAPAT, STATUS_GAGAL, STATUS_MENUNGGU, STATUS_NOTULEN,
                 STATUS_TRANSKRIPSI, ChatLog, Notulen, Rapat, Segmen, get_session)

router = APIRouter(prefix="/api/rapat", tags=["rapat"], dependencies=[Depends(wajib_login)])


def _ambil(session: Session, rapat_id: int) -> Rapat:
    r = session.get(Rapat, rapat_id)
    if r is None:
        raise HTTPException(404, "Rapat tidak ditemukan")
    return r


@router.post("")
def unggah(
    file: UploadFile = File(...),
    judul: str = Form(...),
    tanggal: str = Form(""),  # kosong = hari ini menurut Asia/Jakarta, bukan jam server
    jenis: str = Form("lainnya"),
    session: Session = Depends(get_session),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in config.FORMAT_AUDIO:
        raise HTTPException(400, f"Format {ext or '(tanpa ekstensi)'} tidak didukung. "
                                 f"Gunakan: {', '.join(sorted(config.FORMAT_AUDIO))}")
    if jenis not in JENIS_RAPAT:
        raise HTTPException(400, f"Jenis rapat harus salah satu dari: {', '.join(JENIS_RAPAT)}")
    if not judul.strip():
        raise HTTPException(400, "Judul rapat wajib diisi")
    tanggal = tanggal.strip() or waktu.hari_ini()
    if not waktu.tanggal_valid(tanggal):
        raise HTTPException(400, f"Tanggal rapat '{tanggal}' tidak valid. Gunakan format YYYY-MM-DD, "
                                 f"misalnya {waktu.hari_ini()}.")

    r = Rapat(judul=judul.strip(), tanggal=tanggal, jenis=jenis,
              nama_file_asli=file.filename or "", status=STATUS_MENUNGGU,
              pesan="Menunggu giliran diproses.")
    session.add(r)
    session.commit()
    session.refresh(r)
    nama = f"{r.id}_asli{ext}"
    with open(config.AUDIO_DIR / nama, "wb") as f:
        shutil.copyfileobj(file.file, f)
    r.path_audio_asli = nama
    session.add(r)
    session.commit()
    session.refresh(r)
    jobs.antrekan(r.id)
    return r


@router.get("")
def daftar(session: Session = Depends(get_session)):
    return session.exec(select(Rapat).order_by(Rapat.dibuat_pada.desc())).all()


@router.get("/{rapat_id}")
def detail(rapat_id: int, session: Session = Depends(get_session)):
    return _ambil(session, rapat_id)


@router.get("/{rapat_id}/transkrip")
def transkrip(rapat_id: int, session: Session = Depends(get_session)):
    _ambil(session, rapat_id)
    return session.exec(select(Segmen).where(Segmen.rapat_id == rapat_id)
                        .order_by(Segmen.urutan)).all()


@router.get("/{rapat_id}/audio")
def audio(rapat_id: int, session: Session = Depends(get_session)):
    r = _ambil(session, rapat_id)
    nama = r.path_wav or r.path_audio_asli
    path = config.AUDIO_DIR / nama if nama else None
    if not path or not path.exists():
        raise HTTPException(404, "Audio belum tersedia")
    return FileResponse(path)


@router.post("/{rapat_id}/ulang")
def proses_ulang(rapat_id: int, session: Session = Depends(get_session)):
    r = _ambil(session, rapat_id)
    if r.status != STATUS_GAGAL:
        raise HTTPException(400, "Hanya rapat berstatus gagal yang bisa diproses ulang")
    # Lanjutkan dari tahap yang belum selesai (tidak perlu transkripsi ulang)
    mulai_dari = jobs.tahap_awal(r.id)
    r.status, r.progres, r.pesan = STATUS_MENUNGGU, 0.0, "Diantrekan ulang."
    session.add(r)
    session.commit()
    session.refresh(r)
    jobs.antrekan(r.id, mulai_dari)
    return r


@router.post("/{rapat_id}/indeks-ulang")
def indeks_ulang(rapat_id: int, session: Session = Depends(get_session)):
    """Membuat ulang indeks chatbot dari transkrip (mis. setelah indeks gagal)."""
    _ambil(session, rapat_id)
    if not jobs.sudah_ditranskripsi(rapat_id):
        raise HTTPException(400, "Transkrip belum ada.")
    jobs.antrekan(rapat_id, jobs.INDEKS_SAJA)
    return {"ok": True}


@router.delete("/{rapat_id}")
def hapus(rapat_id: int, session: Session = Depends(get_session)):
    r = _ambil(session, rapat_id)
    if r.status in (STATUS_TRANSKRIPSI, STATUS_NOTULEN):
        raise HTTPException(409, "Rapat sedang diproses. Tunggu sampai selesai atau gagal.")
    for nama in (r.path_audio_asli, r.path_wav):
        if nama:
            (config.AUDIO_DIR / nama).unlink(missing_ok=True)
    (config.TRANSKRIP_DIR / f"{rapat_id}.json").unlink(missing_ok=True)
    session.exec(delete(Segmen).where(Segmen.rapat_id == rapat_id))
    session.exec(delete(Notulen).where(Notulen.rapat_id == rapat_id))
    session.exec(delete(ChatLog).where(ChatLog.rapat_id == rapat_id))
    try:
        from . import indeks

        indeks.hapus_indeks(rapat_id)
    except Exception:  # indeks belum pernah dibuat / Chroma tidak tersedia
        pass
    session.delete(r)
    session.commit()
    return {"ok": True}
