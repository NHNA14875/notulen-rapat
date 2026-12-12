"""Antrian pekerjaan latar belakang: konversi → transkripsi → notulen.

Satu worker saja karena GPU hanya muat satu model Whisper besar sekaligus.
Setiap pekerjaan bisa dimulai dari tahap tertentu, sehingga kegagalan di tahap notulen
(mis. kuota Gemini habis) bisa diulang tanpa mentranskripsi ulang.
"""
import json
import logging
import queue
import threading
import time
import traceback
from datetime import datetime, timezone

from sqlmodel import Session, delete, select

from . import config
from .audio import ke_wav_16k
from .db import (STATUS_GAGAL, STATUS_MENUNGGU, STATUS_NOTULEN, STATUS_SELESAI,
                 STATUS_TRANSKRIPSI, Notulen, Rapat, Segmen, engine)
from .llm import LLMError

log = logging.getLogger(__name__)
_antrian: "queue.Queue[tuple[int, str]]" = queue.Queue()
_worker: threading.Thread | None = None

TAHAP_TRANSKRIPSI = "transkripsi"
TAHAP_NOTULEN = "notulen"


def _perbarui(rapat_id: int, **kolom) -> None:
    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        if r is None:
            return
        for k, v in kolom.items():
            setattr(r, k, v)
        s.add(r)
        s.commit()


def _pelacak_progres(rapat_id: int):
    terakhir = [0.0]

    def progres(p: float) -> None:
        # Batasi penulisan ke DB: paling sering tiap 1% kemajuan
        if p - terakhir[0] >= 0.01 or p >= 1.0:
            terakhir[0] = p
            _perbarui(rapat_id, progres=round(p * 100, 1))

    return progres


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


def ambil_segmen(rapat_id: int) -> list:
    with Session(engine) as s:
        rows = s.exec(select(Segmen).where(Segmen.rapat_id == rapat_id).order_by(Segmen.urutan)).all()
        return [{"id": r.urutan, "mulai_detik": r.mulai_detik, "selesai_detik": r.selesai_detik,
                 "teks": r.teks, "bahasa": r.bahasa} for r in rows]


def sudah_ditranskripsi(rapat_id: int) -> bool:
    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        return bool(r and r.path_wav and r.waktu_transkripsi_detik > 0
                    and (config.AUDIO_DIR / r.path_wav).exists())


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
    hasil = stt.transkripsi(config.AUDIO_DIR / nama_wav, _pelacak_progres(rapat_id))
    simpan_segmen(rapat_id, hasil.segmen)
    waktu = time.perf_counter() - mulai
    _perbarui(rapat_id, bahasa=hasil.bahasa, model_stt=hasil.model, device_stt=hasil.device,
              waktu_transkripsi_detik=round(waktu, 2), progres=100.0,
              pesan=f"Transkripsi selesai ({len(hasil.segmen)} segmen).")


def simpan_notulen(rapat_id: int, data: dict) -> None:
    teks = json.dumps(data, ensure_ascii=False)
    sekarang = datetime.now(timezone.utc)
    with Session(engine) as s:
        n = s.exec(select(Notulen).where(Notulen.rapat_id == rapat_id)).first()
        if n is None:
            n = Notulen(rapat_id=rapat_id)
        n.draf_json = teks
        n.isi_json = teks
        n.status = "draf"
        n.model_llm = data.get("meta", {}).get("model", "")
        n.waktu_proses_detik = data.get("meta", {}).get("waktu_proses_detik", 0.0)
        n.dibuat_pada = sekarang
        n.diperbarui_pada = sekarang
        s.add(n)
        s.commit()


def _tahap_notulen(rapat_id: int) -> None:
    from .notulen import susun_notulen

    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        judul, tanggal = r.judul, r.tanggal
    _perbarui(rapat_id, status=STATUS_NOTULEN, progres=0.0,
              pesan="Menyusun notulen dengan LLM dan memverifikasi kutipan...")
    mulai = time.perf_counter()
    data = susun_notulen(ambil_segmen(rapat_id), judul=judul, tanggal=tanggal,
                         progres=_pelacak_progres(rapat_id))
    simpan_notulen(rapat_id, data)
    jumlah = data["meta"]["jumlah_status"]
    _perbarui(rapat_id, waktu_notulen_detik=round(time.perf_counter() - mulai, 2), progres=100.0,
              pesan=f"Notulen selesai: {jumlah.get('terbukti', 0)} poin terbukti, "
                    f"{jumlah.get('perlu_diperiksa', 0)} perlu diperiksa.")


# Urutan tahap. Fase berikutnya menambahkan tahap lain (mis. indeks chatbot) di sini.
TAHAP: list[tuple[str, callable]] = [
    (TAHAP_TRANSKRIPSI, _tahap_transkripsi),
    (TAHAP_NOTULEN, _tahap_notulen),
]


def proses_rapat(rapat_id: int, mulai_dari: str = TAHAP_TRANSKRIPSI) -> None:
    nama_tahap = [n for n, _ in TAHAP]
    if mulai_dari != TAHAP_TRANSKRIPSI and not sudah_ditranskripsi(rapat_id):
        mulai_dari = TAHAP_TRANSKRIPSI
    try:
        for nama, fungsi in TAHAP[nama_tahap.index(mulai_dari):]:
            fungsi(rapat_id)
        _perbarui(rapat_id, status=STATUS_SELESAI, progres=100.0, selesai_pada=datetime.now(timezone.utc))
    except LLMError as e:
        # Transkrip tetap tersimpan; notulen bisa diulang setelah masalah LLM beres
        log.error("Rapat %s: LLM gagal: %s", rapat_id, e)
        _perbarui(rapat_id, status=STATUS_GAGAL,
                  pesan=f"Transkrip sudah tersimpan, tetapi notulen gagal dibuat. {e}")
    except Exception as e:
        log.error("Rapat %s gagal: %s", rapat_id, traceback.format_exc())
        _perbarui(rapat_id, status=STATUS_GAGAL, pesan=f"{type(e).__name__}: {str(e)[:500]}")


def _loop() -> None:
    while True:
        rapat_id, mulai_dari = _antrian.get()
        try:
            proses_rapat(rapat_id, mulai_dari)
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
            ids = [r.id for r in belum]
        for rapat_id in ids:
            antrekan(rapat_id, TAHAP_NOTULEN if sudah_ditranskripsi(rapat_id) else TAHAP_TRANSKRIPSI)


def antrekan(rapat_id: int, mulai_dari: str = TAHAP_TRANSKRIPSI) -> None:
    _antrian.put((rapat_id, mulai_dari))
