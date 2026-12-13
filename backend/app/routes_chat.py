"""Endpoint chatbot tanya jawab (satu rapat atau semua rapat)."""
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from . import chatbot, jobs
from .auth import wajib_login
from .db import ChatLog, Rapat, get_session, sebagai_utc
from .llm import LLMError

router = APIRouter(prefix="/api/chat", tags=["chat"], dependencies=[Depends(wajib_login)])


class Pertanyaan(BaseModel):
    pertanyaan: str
    rapat_id: Optional[int] = None  # None = cari di semua rapat


def _keluaran(log: ChatLog) -> dict:
    return {"id": log.id, "rapat_id": log.rapat_id, "pertanyaan": log.pertanyaan, "jawaban": log.jawaban,
            "jawaban_dengan_sumber": log.jawaban_dengan_sumber, "ditemukan": log.ditemukan,
            "tanpa_sumber": log.tanpa_sumber, "sumber": json.loads(log.sumber_json), "model": log.model,
            "waktu_server_detik": log.waktu_server_detik, "waktu_tampil_detik": log.waktu_tampil_detik,
            "tunggu_batas_detik": log.tunggu_batas_detik,
            "dibuat_pada": sebagai_utc(log.dibuat_pada)}


@router.post("")
def tanya(data: Pertanyaan, session: Session = Depends(get_session)):
    pertanyaan = data.pertanyaan.strip()
    if not pertanyaan:
        raise HTTPException(400, "Pertanyaan kosong.")
    if data.rapat_id is not None:
        r = session.get(Rapat, data.rapat_id)
        if r is None:
            raise HTTPException(404, "Rapat tidak ditemukan")
        if not r.diindeks:
            raise HTTPException(409, "Rapat ini belum siap ditanyai (indeks chatbot belum dibuat). "
                                     "Tunggu proses selesai atau klik 'Indeks ulang'.")
        daftar = [r]
    else:
        daftar = session.exec(select(Rapat).where(Rapat.diindeks == True)).all()  # noqa: E712
        if not daftar:
            raise HTTPException(409, "Belum ada rapat yang siap ditanyai.")
    info = {r.id: {"judul": r.judul, "tanggal": r.tanggal} for r in daftar}
    try:
        hasil = chatbot.jawab(pertanyaan, data.rapat_id, info, jobs.ambil_segmen)
    except LLMError as e:
        raise HTTPException(502, str(e))
    log = ChatLog(rapat_id=data.rapat_id, pertanyaan=pertanyaan, jawaban=hasil["jawaban"],
                  jawaban_dengan_sumber=hasil["jawaban_dengan_sumber"], ditemukan=hasil["ditemukan"],
                  tanpa_sumber=hasil["tanpa_sumber"], sumber_json=json.dumps(hasil["sumber"], ensure_ascii=False),
                  model=hasil["model"], waktu_server_detik=hasil["waktu_server_detik"],
                  tunggu_batas_detik=hasil.get("penggunaan_llm", {}).get("tunggu_batas_detik", 0.0))
    session.add(log)
    session.commit()
    session.refresh(log)
    return _keluaran(log)


class WaktuTampil(BaseModel):
    detik: float


@router.post("/{chat_id}/waktu")
def lapor_waktu_tampil(chat_id: int, data: WaktuTampil, session: Session = Depends(get_session)):
    """Browser melaporkan lama dari tombol kirim sampai jawaban tampil (RQ2)."""
    log = session.get(ChatLog, chat_id)
    if log is None:
        raise HTTPException(404, "Riwayat chat tidak ditemukan")
    if log.waktu_tampil_detik is None and 0 <= data.detik < 3600:
        log.waktu_tampil_detik = round(data.detik, 2)
        session.add(log)
        session.commit()
    return {"waktu_tampil_detik": log.waktu_tampil_detik}


@router.get("")
def riwayat(rapat_id: Optional[int] = None, batas: int = 50, session: Session = Depends(get_session)):
    """Riwayat chat untuk satu rapat (rapat_id) atau mode semua rapat (tanpa rapat_id)."""
    q = select(ChatLog).where(ChatLog.rapat_id == rapat_id) if rapat_id is not None \
        else select(ChatLog).where(ChatLog.rapat_id == None)  # noqa: E711
    rows = session.exec(q.order_by(ChatLog.dibuat_pada.desc()).limit(min(batas, 200))).all()
    return [_keluaran(x) for x in reversed(rows)]
