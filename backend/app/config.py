"""Konfigurasi aplikasi. Semua nilai dibaca dari .env di root proyek."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")
# Windows tanpa Developer Mode tidak mendukung symlink cache Hugging Face; peringatannya tidak berbahaya
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

DATA_DIR = Path(os.getenv("DATA_DIR", ROOT_DIR / "data"))
AUDIO_DIR = DATA_DIR / "audio"
TRANSKRIP_DIR = DATA_DIR / "transkrip"
CHROMA_DIR = DATA_DIR / "chroma"
DB_PATH = DATA_DIR / "notulen.db"

for _d in (DATA_DIR, AUDIO_DIR, TRANSKRIP_DIR, CHROMA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Kosong = SQLite di DATA_DIR. Bisa diganti mis. postgresql+psycopg://user:pass@host/db
DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{DB_PATH.as_posix()}"


def _bool(nama: str, bawaan: bool) -> bool:
    nilai = os.getenv(nama)
    if nilai is None or nilai.strip() == "":
        return bawaan
    return nilai.strip().lower() in ("1", "true", "ya", "yes")


def _float(nama: str, bawaan: float) -> float:
    nilai = os.getenv(nama)
    return float(nilai) if nilai not in (None, "") else bawaan


# --- LLM ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").strip()

# --- Speech-to-text ---
# local = Whisper di mesin ini; gemini/groq = STT cloud (Fase 6b)
STT_PROVIDER = os.getenv("STT_PROVIDER", "local").strip().lower()
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "large-v3-turbo").strip()
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cuda").strip()
# Model cadangan bila GPU tidak bisa dipakai sama sekali
WHISPER_CPU_MODEL = os.getenv("WHISPER_CPU_MODEL", "small").strip()
# Deteksi bahasa di setiap segmen (rapat campuran Indonesia-Inggris/daerah)
WHISPER_LANG_PER_SEGMENT = _bool("WHISPER_LANG_PER_SEGMENT", True)
# Kosongkan untuk deteksi otomatis; isi "id" untuk memaksa bahasa Indonesia
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "").strip() or None

# Lokasi ffmpeg bila tidak ada di PATH
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "").strip()

# --- Verifikasi bukti ---
# Skor minimal (0-100) agar kutipan dianggap cocok dengan transkrip
AMBANG_BUKTI = _float("AMBANG_BUKTI", 80.0)
# Jendela pencarian kutipan di sekitar detik yang disebut LLM
JENDELA_BUKTI_DETIK = _float("JENDELA_BUKTI_DETIK", 60.0)
# Kutipan lebih pendek dari ini terlalu umum (mis. "setuju") untuk dijadikan bukti
MIN_KATA_KUTIPAN = int(_float("MIN_KATA_KUTIPAN", 3))

# --- Notulen ---
# Transkrip lebih panjang dari ini dipecah per bagian lalu digabung (±4 karakter per token)
NOTULEN_MAKS_KARAKTER = int(_float("NOTULEN_MAKS_KARAKTER", 120000))
NOTULEN_OVERLAP_DETIK = _float("NOTULEN_OVERLAP_DETIK", 30.0)
# Penggabungan poin ganda antarbagian (lihat app/gabung.py dan LAPORAN Fase 6)
GABUNG_AMBANG_TINGGI = _float("GABUNG_AMBANG_TINGGI", 0.95)  # kemiripan e5 yang cukup sendirian
GABUNG_AMBANG_SEDANG = _float("GABUNG_AMBANG_SEDANG", 0.88)  # ... asal kata kunci isi banyak yang sama
GABUNG_MIN_KATA = _float("GABUNG_MIN_KATA", 0.5)  # tumpang tindih kata kunci minimal (0-1)
# Kata yang muncul di ≥ 20% poin satu rapat dianggap kata topik dan tidak dihitung sebagai kata kunci
GABUNG_KATA_TOPIK = _float("GABUNG_KATA_TOPIK", 0.2)

# --- Chatbot ---
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small").strip()
CHUNK_DETIK = _float("CHUNK_DETIK", 60.0)
CHUNK_OVERLAP_DETIK = _float("CHUNK_OVERLAP_DETIK", 10.0)
# Muat model embedding saat server start (pertanyaan pertama tidak menunggu ±10 detik)
PEMANASAN_EMBEDDING = _bool("PEMANASAN_EMBEDDING", True)

FORMAT_AUDIO = {".mp3", ".wav", ".m4a", ".webm"}
