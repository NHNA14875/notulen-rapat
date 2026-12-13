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
TAHAP_INDEKS = "indeks"
TAHAP_NOTULEN = "notulen"
INDEKS_SAJA = "indeks_saja"  # pengindeksan latar untuk rapat lama, tanpa mengubah status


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


def tahap_awal(rapat_id: int) -> str:
    """Tahap pertama yang belum selesai, untuk melanjutkan pekerjaan yang gagal/terputus."""
    if not sudah_ditranskripsi(rapat_id):
        return TAHAP_TRANSKRIPSI
    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        return TAHAP_NOTULEN if r and r.diindeks else TAHAP_INDEKS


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
              pesan="Mengirim audio ke Groq dan mentranskripsi..." if stt.nama_provider() == "groq"
              else "Memuat model Whisper dan mentranskripsi...")
    hasil = stt.transkripsi(config.AUDIO_DIR / nama_wav, _pelacak_progres(rapat_id))
    simpan_segmen(rapat_id, hasil.segmen)
    waktu = time.perf_counter() - mulai
    _perbarui(rapat_id, bahasa=hasil.bahasa, model_stt=hasil.model, device_stt=hasil.device,
              waktu_transkripsi_detik=round(waktu, 2), tunggu_batas_stt_detik=hasil.tunggu_batas_detik,
              progres=100.0,
              pesan=f"Transkripsi selesai ({len(hasil.segmen)} segmen).")


def _tahap_indeks(rapat_id: int, ubah_status: bool = True) -> None:
    """Indeks chatbot. Kegagalan tidak menghentikan pembuatan notulen (fitur utama)."""
    from . import indeks

    if ubah_status:
        _perbarui(rapat_id, pesan="Membuat indeks pencarian chatbot...")
    mulai = time.perf_counter()
    try:
        jumlah = indeks.indeks_rapat(rapat_id, ambil_segmen(rapat_id))
        _perbarui(rapat_id, diindeks=True, waktu_indeks_detik=round(time.perf_counter() - mulai, 2))
        log.info("Rapat %s diindeks: %d potongan", rapat_id, jumlah)
    except Exception as e:
        log.error("Indeks rapat %s gagal: %s", rapat_id, traceback.format_exc())
        _perbarui(rapat_id, diindeks=False)
        if ubah_status:
            _perbarui(rapat_id, pesan=f"Indeks chatbot gagal ({type(e).__name__}); notulen tetap dibuat.")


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
                         progres=_pelacak_progres(rapat_id), rapat_id=rapat_id)
    simpan_notulen(rapat_id, data)
    jumlah = data["meta"]["jumlah_status"]
    tunggu = data["meta"].get("penggunaan_llm", {}).get("tunggu_batas_detik", 0.0)
    _perbarui(rapat_id, waktu_notulen_detik=round(time.perf_counter() - mulai, 2),
              tunggu_batas_notulen_detik=round(tunggu, 2), progres=100.0,
              pesan=f"Notulen selesai: {jumlah.get('terbukti', 0)} poin terbukti, "
                    f"{jumlah.get('perlu_diperiksa', 0)} perlu diperiksa.")


# Urutan tahap. Fase berikutnya menambahkan tahap lain (mis. indeks chatbot) di sini.
TAHAP: list[tuple[str, callable]] = [
    (TAHAP_TRANSKRIPSI, _tahap_transkripsi),
    (TAHAP_INDEKS, _tahap_indeks),
    (TAHAP_NOTULEN, _tahap_notulen),
]


def proses_rapat(rapat_id: int, mulai_dari: str = TAHAP_TRANSKRIPSI) -> None:
    if mulai_dari == INDEKS_SAJA:
        _tahap_indeks(rapat_id, ubah_status=False)
        return
    nama_tahap = [n for n, _ in TAHAP]
    if mulai_dari != TAHAP_TRANSKRIPSI:
        # Jangan melompati tahap yang belum pernah selesai
        awal = tahap_awal(rapat_id)
        if nama_tahap.index(awal) < nama_tahap.index(mulai_dari):
            mulai_dari = awal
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
            # Rapat lama yang selesai sebelum fitur chatbot ada: indeks di latar belakang
            tanpa_indeks = [r.id for r in s.exec(select(Rapat).where(
                Rapat.status == STATUS_SELESAI, Rapat.diindeks == False)).all()]  # noqa: E712
        for rapat_id in ids:
            antrekan(rapat_id, tahap_awal(rapat_id))
        for rapat_id in tanpa_indeks:
            if sudah_ditranskripsi(rapat_id):
                antrekan(rapat_id, INDEKS_SAJA)


def antrekan(rapat_id: int, mulai_dari: str = TAHAP_TRANSKRIPSI) -> None:
    _antrian.put((rapat_id, mulai_dari))
