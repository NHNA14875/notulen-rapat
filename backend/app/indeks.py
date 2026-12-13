"""Indeks pencarian chatbot: potongan transkrip ±60 detik → embedding lokal → Chroma.

Pencarian bersifat hibrida: kemiripan vektor (multilingual-e5) digabung dengan BM25
(cocok untuk nama, angka, dan istilah persis) memakai Reciprocal Rank Fusion.
"""
import logging
import math
import re
import threading
from collections import Counter
from typing import Optional

from . import config

log = logging.getLogger(__name__)
NAMA_KOLEKSI = "potongan_rapat"


# ---------- Pemotongan transkrip ----------
def potong_transkrip(segmen: list, durasi: Optional[float] = None,
                     overlap: Optional[float] = None) -> list[dict]:
    """Kelompokkan segmen berurutan menjadi potongan ±`durasi` detik, tumpang tindih ±`overlap` detik."""
    durasi = config.CHUNK_DETIK if durasi is None else durasi
    overlap = config.CHUNK_OVERLAP_DETIK if overlap is None else overlap
    potongan, i = [], 0
    while i < len(segmen):
        awal = segmen[i]["mulai_detik"]
        j = i
        while j + 1 < len(segmen) and segmen[j + 1]["selesai_detik"] - awal <= durasi:
            j += 1
        isi = segmen[i:j + 1]
        potongan.append({"mulai_detik": isi[0]["mulai_detik"], "selesai_detik": isi[-1]["selesai_detik"],
                         "segmen": isi})
        if j + 1 >= len(segmen):
            break
        # Potongan berikutnya mulai dari segmen yang masih berada di `overlap` detik terakhir
        batas = isi[-1]["selesai_detik"] - overlap
        k = j + 1
        while k - 1 > i and segmen[k - 1]["mulai_detik"] >= batas:
            k -= 1
        i = k
    return potongan


def teks_potongan(p: dict) -> str:
    return "\n".join(f"[{s['mulai_detik']:.1f}] {s['teks']}" for s in p["segmen"])


# ---------- Embedding ----------
class EmbedderE5:
    """intfloat/multilingual-e5-* butuh awalan 'query: ' dan 'passage: '."""

    def __init__(self, nama_model: str):
        import torch
        from sentence_transformers import SentenceTransformer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = SentenceTransformer(nama_model, device=device)
        self.nama = f"{nama_model} ({device})"
        self._kunci = threading.Lock()

    def _encode(self, teks: list[str]) -> list[list[float]]:
        with self._kunci:
            return self.model.encode(teks, normalize_embeddings=True, batch_size=32).tolist()

    def passage(self, teks: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in teks])

    def query(self, teks: str) -> list[float]:
        return self._encode([f"query: {teks}"])[0]

    def simetris(self, teks: list[str]) -> list[list[float]]:
        """Untuk membandingkan dua teks sejenis (mis. dua poin notulen), e5 menyarankan awalan 'query: '."""
        return self._encode([f"query: {t}" for t in teks])


_embedder = None
_kunci_embedder = threading.Lock()


def get_embedder():
    global _embedder
    with _kunci_embedder:
        if _embedder is None:
            _embedder = EmbedderE5(config.EMBEDDING_MODEL)
            log.info("Embedding dimuat: %s", _embedder.nama)
        return _embedder


def pemanasan() -> None:
    """Muat model embedding + Chroma di latar saat server start, agar pertanyaan pertama tidak lambat."""
    try:
        get_koleksi()
        get_embedder().query("pemanasan")
    except Exception:
        log.warning("Pemanasan indeks gagal", exc_info=True)


# ---------- Chroma ----------
_koleksi = None
_kunci_koleksi = threading.Lock()


def get_koleksi():
    global _koleksi
    with _kunci_koleksi:
        if _koleksi is None:
            import chromadb
            from chromadb.config import Settings

            # Telemetri dimatikan: isi rapat bersifat pribadi
            klien = chromadb.PersistentClient(path=str(config.CHROMA_DIR),
                                              settings=Settings(anonymized_telemetry=False))
            _koleksi = klien.get_or_create_collection(
                NAMA_KOLEKSI, configuration={"hnsw": {"space": "cosine"}}, embedding_function=None)
        return _koleksi


def hapus_indeks(rapat_id: int) -> None:
    get_koleksi().delete(where={"rapat_id": rapat_id})


def indeks_rapat(rapat_id: int, segmen: list) -> int:
    """(Ulang) indeks satu rapat. Mengembalikan jumlah potongan."""
    koleksi = get_koleksi()
    koleksi.delete(where={"rapat_id": rapat_id})
    potongan = potong_transkrip(segmen)
    if not potongan:
        return 0
    teks = [teks_potongan(p) for p in potongan]
    koleksi.add(
        ids=[f"{rapat_id}-{i}" for i in range(len(potongan))],
        embeddings=get_embedder().passage([" ".join(s["teks"] for s in p["segmen"]) for p in potongan]),
        documents=teks,
        metadatas=[{"rapat_id": rapat_id, "urutan": i, "mulai_detik": p["mulai_detik"],
                    "selesai_detik": p["selesai_detik"]} for i, p in enumerate(potongan)],
    )
    return len(potongan)


# ---------- Pencarian hibrida ----------
def _token(teks: str) -> list[str]:
    return re.findall(r"\w+", teks.lower())


def peringkat_bm25(kueri: str, dokumen: list[str], k1: float = 1.5, b: float = 0.75) -> list[int]:
    """Indeks dokumen terurut dari skor BM25 tertinggi (hanya yang skornya > 0)."""
    token_dok = [_token(d) for d in dokumen]
    n = len(token_dok)
    if n == 0:
        return []
    rata = sum(len(t) for t in token_dok) / n or 1.0
    df = Counter(w for t in token_dok for w in set(t))
    skor = []
    for t in token_dok:
        tf = Counter(t)
        s = 0.0
        for w in set(_token(kueri)):
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / rata))
        skor.append(s)
    return [i for i in sorted(range(n), key=lambda i: -skor[i]) if skor[i] > 0]


def gabung_rrf(daftar_peringkat: list[list[str]], k: int = 60) -> list[str]:
    skor: dict = {}
    for peringkat in daftar_peringkat:
        for posisi, id_ in enumerate(peringkat):
            skor[id_] = skor.get(id_, 0.0) + 1.0 / (k + posisi + 1)
    return sorted(skor, key=lambda i: -skor[i])


def cari(pertanyaan: str, rapat_id: Optional[int] = None, k: int = 6) -> list[dict]:
    """Potongan paling relevan: [{id, rapat_id, mulai_detik, selesai_detik, teks}]."""
    koleksi = get_koleksi()
    where = {"rapat_id": rapat_id} if rapat_id is not None else None
    semua = koleksi.get(where=where, include=["documents", "metadatas"])
    if not semua["ids"]:
        return []
    per_id = {i: (d, m) for i, d, m in zip(semua["ids"], semua["documents"], semua["metadatas"])}
    n_vektor = min(max(k * 2, 10), len(per_id))
    hasil_vektor = koleksi.query(query_embeddings=[get_embedder().query(pertanyaan)],
                                 n_results=n_vektor, where=where)
    peringkat_vektor = hasil_vektor["ids"][0]
    ids = semua["ids"]
    peringkat_kata = [ids[i] for i in peringkat_bm25(pertanyaan, semua["documents"])][:n_vektor]
    terpilih = gabung_rrf([peringkat_vektor, peringkat_kata])[:k]
    keluaran = []
    for id_ in terpilih:
        dok, meta = per_id[id_]
        keluaran.append({"id": id_, "rapat_id": meta["rapat_id"], "mulai_detik": meta["mulai_detik"],
                         "selesai_detik": meta["selesai_detik"], "teks": dok})
    # Urutkan per rapat lalu waktu agar konteks untuk LLM runtut
    return sorted(keluaran, key=lambda p: (p["rapat_id"], p["mulai_detik"]))
