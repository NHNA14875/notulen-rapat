"""Model database (SQLite lewat SQLModel)."""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, Session, SQLModel, create_engine

from .config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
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
    waktu_indeks_detik: float = 0.0  # indeks chatbot (embedding), di antara transkripsi dan notulen
    # Bagian dari waktu di atas yang habis untuk MENUNGGU batas laju provider cloud (429 per menit),
    # dicatat terpisah untuk RQ2. 0 untuk Whisper lokal.
    tunggu_batas_stt_detik: float = 0.0
    tunggu_batas_notulen_detik: float = 0.0
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    selesai_pada: Optional[datetime] = None  # semua tahap sistem selesai
    diindeks: bool = False  # potongan transkrip sudah masuk indeks chatbot


class Segmen(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    rapat_id: int = Field(index=True, foreign_key="rapat.id")
    urutan: int
    mulai_detik: float
    selesai_detik: float
    teks: str
    bahasa: str = ""


class Notulen(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    rapat_id: int = Field(index=True, unique=True, foreign_key="rapat.id")
    # Hasil asli sistem (tidak pernah diubah notulis) — dipakai untuk evaluasi B: sistem
    draf_json: str = "{}"
    # Versi yang diedit notulis; setelah disetujui menjadi notulen resmi
    isi_json: str = "{}"
    status: str = "draf"  # draf / disetujui
    model_llm: str = ""
    waktu_proses_detik: float = 0.0
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    diperbarui_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Pencatatan waktu koreksi notulis (RQ2)
    dibuka_pertama_pada: Optional[datetime] = None  # notulis pertama kali membuka draf
    disetujui_pada: Optional[datetime] = None  # terakhir kali menekan Setujui
    durasi_aktif_detik: float = 0.0  # waktu halaman terbuka DAN notulis aktif (tidak diam > 2 menit)
    durasi_total_detik: float = 0.0  # dibuka_pertama_pada → disetujui_pada (jam dinding)


class ChatLog(SQLModel, table=True):
    """Riwayat tanya jawab chatbot, termasuk waktu (RQ2: waktu mencari informasi)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    rapat_id: Optional[int] = Field(default=None, index=True)  # None = semua rapat
    pertanyaan: str
    jawaban: str = ""
    jawaban_dengan_sumber: str = ""
    ditemukan: bool = False
    tanpa_sumber: bool = False
    sumber_json: str = "[]"
    model: str = ""
    waktu_server_detik: float = 0.0  # pencarian + LLM + verifikasi di server
    waktu_tampil_detik: Optional[float] = None  # dari tombol kirim sampai jawaban tampil (diukur browser)
    tunggu_batas_detik: float = 0.0  # bagian waktu_server yang habis menunggu batas LLM per menit (RQ2)
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Pengguna(SQLModel, table=True):
    """Akun login (Fase 6b). Dibuat lewat `python -m app.akun tambah <username>`."""
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)  # huruf kecil
    hash_sandi: str  # scrypt$n$r$p$garam$hash (lihat auth.py); sandi asli tidak pernah disimpan
    aktif: bool = True
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Sesi(SQLModel, table=True):
    """Sesi login. Cookie hanya berisi token acak; database hanya menyimpan HMAC token itu."""
    id: Optional[int] = Field(default=None, primary_key=True)
    token_hash: str = Field(index=True, unique=True)
    pengguna_id: int = Field(index=True, foreign_key="pengguna.id")
    dibuat_pada: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    kedaluwarsa_pada: datetime


def sebagai_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """SQLite mengembalikan datetime tanpa zona; semua waktu disimpan dalam UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _tambah_kolom_baru() -> None:
    """Migrasi sederhana: tambahkan kolom model yang belum ada di tabel SQLite lama."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    with engine.begin() as conn:
        for tabel in SQLModel.metadata.sorted_tables:
            if not insp.has_table(tabel.name):
                continue
            ada = {k["name"] for k in insp.get_columns(tabel.name)}
            for kolom in tabel.columns:
                if kolom.name not in ada:
                    tipe = kolom.type.compile(engine.dialect)
                    bawaan = ""
                    if kolom.default is not None and kolom.default.is_scalar:
                        nilai = kolom.default.arg
                        nilai = int(nilai) if isinstance(nilai, bool) else nilai
                        if isinstance(nilai, str):
                            nilai = "'" + nilai.replace("'", "''") + "'"
                        bawaan = f" DEFAULT {nilai}"
                    conn.execute(text(
                        f'ALTER TABLE "{tabel.name}" ADD COLUMN "{kolom.name}" {tipe}{bawaan}'))


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _tambah_kolom_baru()


def get_session():
    with Session(engine) as session:
        yield session
