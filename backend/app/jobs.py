"""Antrian pekerjaan latar belakang: konversi → transkripsi → (notulen).

Satu worker saja karena GPU hanya muat satu model Whisper besar sekaligus.
"""
import json
import logging
import queue
import threading
import time
import traceback

from sqlmodel import Session, delete, select

from . import config
from .audio import ke_wav_16k
from .db import (STATUS_GAGAL, STATUS_MENUNGGU, STATUS_NOTULEN, STATUS_SELESAI,
                 STATUS_TRANSKRIPSI, Rapat, Segmen, engine)

log = logging.getLogger(__name__)
_antrian: "queue.Queue[int]" = queue.Queue()
_worker: threading.Thread | None = None


def _perbarui(rapat_id: int, **kolom) -> None:
    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        if r is None:
            return
        for k, v in kolom.items():
            setattr(r, k, v)
        s.add(r)
        s.commit()


def simpan_segmen(rapat_id: int, segmen: list) -> None:
    with Session(engine) as s:
        s.exec(delete(Segmen).where(Segmen.rapat_id == rapat_id))
        for seg in segmen:
            s.add(Segmen(rapat_id=rapat_id, urutan=seg["id"], mulai_detik=seg["mulai_detik"],
                         selesai_detik=seg["selesai_detik"], teks=seg["teks"],
                         bahasa=seg.get("bahasa", "")))
        s.commit()
    path = config.TRANSKRIP_DIR / f"{rapat_id}.json"
    path.write_text(json.dumps(segmen, ensure_ascii=False, indent=1), encoding="utf-8")


def _tahap_transkripsi(rapat_id: int) -> None:
    from . import stt

    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        sumber = config.AUDIO_DIR / r.path_audio_asli
    _perbarui(rapat_id, status=STATUS_TRANSKRIPSI, progres=0.0, pesan="Mengonversi audio...")
    mulai = time.perf_counter()
    nama_wav = f"{rapat_id}.wav"
    durasi = ke_wav_16k(sumber, config.AUDIO_DIR / nama_wav)
    _perbarui(rapat_id, path_wav=nama_wav, durasi_detik=durasi,
              pesan="Memuat model Whisper dan mentranskripsi...")

    terakhir = [0.0]

    def progres(p: float) -> None:
        # Batasi penulisan ke DB: paling sering tiap 1% kemajuan
        if p - terakhir[0] >= 0.01 or p >= 1.0:
            terakhir[0] = p
            _perbarui(rapat_id, progres=round(p * 100, 1))

    hasil = stt.transkripsi(config.AUDIO_DIR / nama_wav, progres)
    simpan_segmen(rapat_id, hasil.segmen)
    waktu = time.perf_counter() - mulai
    _perbarui(rapat_id, bahasa=hasil.bahasa, model_stt=hasil.model, device_stt=hasil.device,
              waktu_transkripsi_detik=round(waktu, 2), progres=100.0,
              pesan=f"Transkripsi selesai ({len(hasil.segmen)} segmen).")


# Tahap setelah transkripsi (diisi fase berikutnya: notulen, indeks chatbot).
TAHAP_LANJUTAN: list = []


def proses_rapat(rapat_id: int) -> None:
    try:
        _tahap_transkripsi(rapat_id)
        for tahap in TAHAP_LANJUTAN:
            tahap(rapat_id)
        _perbarui(rapat_id, status=STATUS_SELESAI, progres=100.0)
    except Exception as e:
        log.error("Rapat %s gagal: %s", rapat_id, traceback.format_exc())
        _perbarui(rapat_id, status=STATUS_GAGAL, pesan=f"{type(e).__name__}: {str(e)[:500]}")


def _loop() -> None:
    while True:
        rapat_id = _antrian.get()
        try:
            proses_rapat(rapat_id)
        finally:
            _antrian.task_done()


def mulai_worker() -> None:
    """Jalankan worker dan antrekan ulang rapat yang terputus saat server mati."""
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_loop, name="worker-rapat", daemon=True)
        _worker.start()
        with Session(engine) as s:
            belum = s.exec(select(Rapat).where(
                Rapat.status.in_([STATUS_MENUNGGU, STATUS_TRANSKRIPSI, STATUS_NOTULEN]))).all()
            for r in belum:
                r.status, r.progres, r.pesan = STATUS_MENUNGGU, 0.0, "Diantrekan ulang."
                s.add(r)
            s.commit()
            for r in belum:
                _antrian.put(r.id)


def antrekan(rapat_id: int) -> None:
    _antrian.put(rapat_id)
