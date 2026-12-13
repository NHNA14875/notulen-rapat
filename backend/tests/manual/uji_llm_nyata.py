"""Uji teknis LLM SUNGGUHAN (memakai kuota) pada rapat yang sudah ditranskripsi: notulen + pertanyaan chatbot.

Hasil TIDAK disimpan ke database (draf notulen rapat tidak berubah); disimpan sebagai JSON di --keluar.
Provider dan model mengikuti .env (LLM_PROVIDER, GEMINI_*/GROQ_*/OLLAMA_*).
Hanya untuk rapat DUMMY atau rekaman latihan. JANGAN dipakai untuk rekaman di data/uji/.

    python -m tests.manual.uji_llm_nyata --rapat 1 --label groq-default
    python -m tests.manual.uji_llm_nyata --rapat 1 --reasoning low --label groq-low
    python -m tests.manual.uji_llm_nyata --rapat 1 --maks-karakter 900 --tanpa-chat --label groq-pecah
"""
import argparse
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from app import chatbot, config, jobs
from app.db import init_db
from app.llm import LLMError, get_provider
from app.notulen import susun_notulen

# Pertanyaan teknis untuk rapat dummy #1 (sama dengan uji Fase 5; jawabannya diketahui dari naskah dummy).
# Bukan pertanyaan penelitian.
PERTANYAAN_DUMMY = [
    "Kapan dan di mana seminar diadakan?",
    "Siapa yang mengirim surat undangan ke pembicara kedua dan kapan tenggatnya?",
    "Berapa anggaran maksimal yang disepakati?",
    "Aplikasi apa yang dipakai untuk formulir pendaftaran?",
    "Siapa yang memegang publikasi Instagram?",
    "Berapa harga tiket masuk seminar?",
    "When is the next meeting?",
]


def _info_rapat(rapat_id: int) -> dict:
    from sqlmodel import Session

    from app.db import Rapat, engine

    with Session(engine) as s:
        r = s.get(Rapat, rapat_id)
        if r is None:
            raise SystemExit(f"Rapat {rapat_id} tidak ditemukan")
        if "data/uji" in (r.path_audio_asli or "").replace("\\", "/"):
            raise SystemExit("Rekaman data/uji/ khusus uji akhir; tidak boleh dipakai di sini.")
        return {"judul": r.judul, "tanggal": r.tanggal, "diindeks": r.diindeks}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapat", type=int, default=1)
    ap.add_argument("--label", default="")
    ap.add_argument("--reasoning", default=None,
                    help="Menimpa GROQ_REASONING_EFFORT(_CHAT) / GEMINI_THINKING_LEVEL(_CHAT) untuk run ini")
    ap.add_argument("--maks-karakter", type=int, default=None, help="Paksa pemecahan transkrip")
    ap.add_argument("--tanpa-chat", action="store_true")
    ap.add_argument("--tanpa-notulen", action="store_true")
    ap.add_argument("--keluar", default=str(config.DATA_DIR / "uji_llm"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    init_db()
    info = _info_rapat(a.rapat)
    segmen = jobs.ambil_segmen(a.rapat)
    hasil = {"label": a.label, "rapat_id": a.rapat, "dijalankan_pada": datetime.now(timezone.utc).isoformat(),
             "panjang_transkrip_karakter": sum(len(f"[{s['mulai_detik']:.1f}] {s['teks']}") + 1 for s in segmen)}

    def provider(tujuan):
        p = get_provider(tujuan=tujuan)
        if a.reasoning is not None:  # menimpa .env hanya untuk run ini
            if hasattr(p, "reasoning_effort"):
                p.reasoning_effort = a.reasoning.lower()
            elif hasattr(p, "thinking_level"):
                p.thinking_level = a.reasoning.upper()
        return p

    if not a.tanpa_notulen:
        p = provider("notulen")
        hasil["model"] = p.nama
        hasil["reasoning"] = getattr(p, "reasoning_effort", getattr(p, "thinking_level", "")) or "bawaan model"
        mulai = time.perf_counter()
        try:
            n = susun_notulen(segmen, info["judul"], info["tanggal"], provider=p, maks_karakter=a.maks_karakter)
            hasil["notulen"] = n
            m = n["meta"]
            print(f"\nNOTULEN {p.nama}: {m['jumlah_bagian']} bagian, {m['jumlah_status']}, "
                  f"{m['waktu_proses_detik']} s, pemakaian {m['penggunaan_llm']}")
            for bagian in ("keputusan", "tugas", "poin_penting"):
                for x in n[bagian]:
                    print(f"  [{bagian}] {x['status']:>15} {x['skor']:5.1f} {x['detik']:7.2f}  {x['isi']}")
        except LLMError as e:
            hasil["notulen_error"] = str(e)
            print("NOTULEN GAGAL:", e)
        hasil["notulen_detik"] = round(time.perf_counter() - mulai, 2)
        hasil["info_batas_setelah_notulen"] = getattr(p, "info_batas", {})

    if not a.tanpa_chat:
        if not info["diindeks"]:
            raise SystemExit("Rapat belum diindeks untuk chatbot")
        p = provider("chat")
        hasil["model_chat"] = p.nama
        hasil["reasoning_chat"] = getattr(p, "reasoning_effort", getattr(p, "thinking_level", "")) or "bawaan model"
        info_rapat = {a.rapat: {"judul": info["judul"], "tanggal": info["tanggal"]}}
        hasil["chat"] = []
        print(f"\nCHAT {p.nama}")
        for q in PERTANYAAN_DUMMY:
            mulai = time.perf_counter()
            try:
                j = chatbot.jawab(q, a.rapat, info_rapat, jobs.ambil_segmen, provider=p)
                j["pertanyaan"] = q
            except LLMError as e:
                j = {"pertanyaan": q, "error": str(e)}
            j["detik_total"] = round(time.perf_counter() - mulai, 2)
            hasil["chat"].append(j)
            if "error" in j:
                print(f"  GAGAL ({j['detik_total']} s) {q}: {j['error']}")
            else:
                sumber = ", ".join(f"{s['detik']:.0f}s {s['status']} {s['skor']:.0f}" for s in j["sumber"])
                print(f"  ({j['detik_total']} s, {j['penggunaan_llm'].get('token_total', 0)} token) {q}\n"
                      f"     → {j['jawaban']} [{sumber}]")
        hasil["info_batas_setelah_chat"] = getattr(p, "info_batas", {})
        hasil["penggunaan_chat"] = p.penggunaan.ke_dict()

    keluar = Path(a.keluar)
    keluar.mkdir(parents=True, exist_ok=True)
    nama = f"{datetime.now():%Y%m%d-%H%M%S}_{a.label or 'run'}.json"
    (keluar / nama).write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nTersimpan: {keluar / nama}")
    if "info_batas_setelah_chat" in hasil or "info_batas_setelah_notulen" in hasil:
        print("Sisa batas:", hasil.get("info_batas_setelah_chat") or hasil.get("info_batas_setelah_notulen"))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
