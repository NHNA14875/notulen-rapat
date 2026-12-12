"""Model database (SQLite lewat SQLModel)."""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, Session, SQLModel, create_engine

from .config import DB_PATH

engine = create_engine(
    f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False}
)

STATUS_MENUNGGU = "menunggu"
STATUS_TRANSKRIPSI = "transkripsi"
STATUS_NOTULEN = "menyusun_notulen"
STATUS_SELESAI = "selesai"
STATUS_GAGAL = "gagal"

JENIS_RAPAT = ("organisasi", "kampus", "publik", "lainnya")


class Rapat(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    judul: str
    tanggal: str  # YYYY-MM-DD
    jenis: str = "lainnya"
    status: str = STATUS_MENUNGGU
    progres: float = 0.0  # 0-100 untuk tahap yang sedang berjalan
    pesan: str = ""  # pesan status / error yang ditampilkan di UI
    nama_file_asli: str = ""
    path_audio_asli: str = ""
    path_wav: str = ""
    durasi_detik: float = 0.0
    bahasa: str = ""  # bahasa dominan
    model_stt: str = ""
    device_stt: str = ""
    waktu_transkripsi_detik: float = 0.0
    waktu_notulen_detik: float = 0.0
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Segmen(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    rapat_id: int = Field(index=True, foreign_key="rapat.id")
    urutan: int
    mulai_detik: float
    selesai_detik: float
    teks: str
    bahasa: str = ""


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
