"""STT cloud lewat Groq (STT_PROVIDER=groq), bawaan model whisper-large-v3-turbo.

Untuk server tanpa GPU (DEPLOY.md bagian b). PRIVASI: audio rapat dikirim ke Groq.

Alur:
1. WAV 16 kHz mono → FLAC (lossless, ±setengah ukuran WAV; rekomendasi dokumentasi Groq).
2. Bila FLAC > GROQ_STT_MAKS_MB (bawaan 24; batas akun gratis Groq 25 MB per file), audio dipecah per
   waktu dengan tumpang tindih GROQ_STT_OVERLAP_DETIK di kedua sisi. Segmen dari setiap potongan hanya
   diambil bila titik tengahnya ada di wilayah inti potongan itu, jadi daerah tumpang tindih tidak ganda.
3. POST /openai/v1/audio/transcriptions (response_format=verbose_json, temperature=0) per potongan.
4. Segmen tanpa ucapan dibuang dengan aturan bawaan Whisper (no_speech_prob > 0,6 DAN avg_logprob < -1).
5. Bahasa: Groq hanya memberi satu bahasa per file ("Indonesian"), dipetakan ke kode ISO ("id").
   Jadi bahasa per segmen = bahasa potongannya (beda dengan Whisper lokal yang mendeteksi per segmen).
6. Pemulihan celah: Whisper di Groq bisa berhenti lebih awal setelah rapat berganti bahasa (uji Fase 6b:
   3 kalimat terakhir rapat dummy hilang sesudah bagian berbahasa Inggris, dengan atau tanpa dipecah).
   Bagian audio tanpa segmen ≥ GROQ_STT_CELAH_DETIK (bawaan 8; 0 = mati), di tengah atau di ujung potongan,
   dikirim ulang SEKALI dengan bahasa potongan itu; segmen yang ditemukan disisipkan.
"""
import logging
import math
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Callable, Optional

from .audio import durasi_wav, ke_flac
from .llm import GROQ_URL, _durasi, _format_jam, _sensor
from .stt import HasilTranskripsi, STTProvider, bahasa_dominan, rapikan_segmen

log = logging.getLogger(__name__)

# Kode ISO 639-1 → nama bahasa Whisper (daftar bahasa model Whisper)
_BAHASA_WHISPER = (
    "en:english,zh:chinese,de:german,es:spanish,ru:russian,ko:korean,fr:french,ja:japanese,pt:portuguese,"
    "tr:turkish,pl:polish,ca:catalan,nl:dutch,ar:arabic,sv:swedish,it:italian,id:indonesian,hi:hindi,"
    "fi:finnish,vi:vietnamese,he:hebrew,uk:ukrainian,el:greek,ms:malay,cs:czech,ro:romanian,da:danish,"
    "hu:hungarian,ta:tamil,no:norwegian,th:thai,ur:urdu,hr:croatian,bg:bulgarian,lt:lithuanian,la:latin,"
    "mi:maori,ml:malayalam,cy:welsh,sk:slovak,te:telugu,fa:persian,lv:latvian,bn:bengali,sr:serbian,"
    "az:azerbaijani,sl:slovenian,kn:kannada,et:estonian,mk:macedonian,br:breton,eu:basque,is:icelandic,"
    "hy:armenian,ne:nepali,mn:mongolian,bs:bosnian,kk:kazakh,sq:albanian,sw:swahili,gl:galician,mr:marathi,"
    "pa:punjabi,si:sinhala,km:khmer,sn:shona,yo:yoruba,so:somali,af:afrikaans,oc:occitan,ka:georgian,"
    "be:belarusian,tg:tajik,sd:sindhi,gu:gujarati,am:amharic,yi:yiddish,lo:lao,uz:uzbek,fo:faroese,"
    "ht:haitian creole,ps:pashto,tk:turkmen,nn:nynorsk,mt:maltese,sa:sanskrit,lb:luxembourgish,my:myanmar,"
    "bo:tibetan,tl:tagalog,mg:malagasy,as:assamese,tt:tatar,haw:hawaiian,ln:lingala,ha:hausa,ba:bashkir,"
    "jw:javanese,su:sundanese,yue:cantonese")
NAMA_KE_KODE = {nama: kode for kode, nama in (x.split(":") for x in _BAHASA_WHISPER.split(","))}
KODE_BAHASA = set(NAMA_KE_KODE.values())

AMBANG_TANPA_UCAPAN, AMBANG_LOGPROB = 0.6, -1.0
_JENIS_BATAS = {"RPM": "permintaan per menit", "RPD": "permintaan per hari",
                "ASH": "detik audio per jam", "ASD": "detik audio per hari"}


class STTError(RuntimeError):
    pass


def kode_bahasa(nilai) -> str:
    """"Indonesian" → "id"; kode yang sudah ISO dibiarkan; tidak dikenal → kosong."""
    v = str(nilai or "").strip().lower()
    if v in KODE_BAHASA:
        return v
    return NAMA_KE_KODE.get(v, "")


def rencana_potongan(durasi: float, n: int, overlap: float) -> list:
    """n potongan sama panjang. Setiap item: (mulai_file, panjang_file, inti_awal, inti_akhir).
    Potongan memuat inti ± overlap; segmen diambil bila titik tengahnya di [inti_awal, inti_akhir)."""
    panjang = durasi / n
    hasil = []
    for k in range(n):
        inti_awal, inti_akhir = k * panjang, (k + 1) * panjang
        mulai = max(0.0, inti_awal - overlap)
        selesai = min(durasi, inti_akhir + overlap)
        hasil.append((mulai, selesai - mulai,
                      -math.inf if k == 0 else inti_awal,
                      math.inf if k == n - 1 else inti_akhir))
    return hasil


def buang_ulangan(sebelumnya: str, teks: str, maks_kata: int = 4) -> str:
    """Audio celah dimulai 0,5 detik lebih awal agar kata pertama tidak terpotong, sehingga kata terakhir
    segmen sebelumnya bisa terulang ("...for this event." + "event. Setuju, ..."). Buang ulangan itu."""
    kata_sebelumnya = re.findall(r"\w+", sebelumnya.lower())
    token = teks.split()
    norm = [re.sub(r"\W+", "", w.lower()) for w in token]
    for k in range(min(maks_kata, len(token), len(kata_sebelumnya)), 0, -1):
        if norm[:k] == kata_sebelumnya[-k:]:
            return " ".join(token[k:])
    return teks


def _tanpa_ucapan(s: dict) -> bool:
    try:
        return (float(s.get("no_speech_prob") or 0) > AMBANG_TANPA_UCAPAN
                and float(s.get("avg_logprob") or 0) < AMBANG_LOGPROB)
    except (TypeError, ValueError):
        return False


class GroqSTTProvider(STTProvider):
    nama = "groq"

    def __init__(self, api_key: str, model: str = "whisper-large-v3-turbo", maks_mb: float = 24.0,
                 overlap_detik: float = 5.0, timeout_detik: float = 300.0, percobaan: int = 4,
                 tunggu_maks_detik: float = 90.0, bahasa: Optional[str] = None, celah_detik: float = 8.0,
                 url: str = GROQ_URL,
                 transport=None, tidur: Callable[[float], None] = time.sleep):
        if not api_key:
            raise STTError("STT_PROVIDER=groq butuh GROQ_API_KEY di file .env.")
        self.model = model
        self.maks_byte = int(maks_mb * 1024 * 1024)
        self.overlap = overlap_detik
        self.timeout = timeout_detik
        self.percobaan = max(1, percobaan)
        self.tunggu_maks = tunggu_maks_detik
        self.bahasa = (bahasa or "").strip().lower() or None
        self.celah = celah_detik
        self.url = url.rstrip("/")
        self._api_key = api_key  # hanya dipakai di header permintaan, tidak pernah dicetak
        self._transport = transport
        self._tidur = tidur
        self.tunggu_batas_detik = 0.0

    @classmethod
    def dari_env(cls) -> "GroqSTTProvider":
        def angka(nama, bawaan):
            v = os.getenv(nama, "").strip()
            return float(v) if v else bawaan

        return cls(api_key=os.getenv("GROQ_API_KEY", "").strip(),
                   model=os.getenv("GROQ_STT_MODEL", "").strip() or "whisper-large-v3-turbo",
                   maks_mb=angka("GROQ_STT_MAKS_MB", 24.0),
                   overlap_detik=angka("GROQ_STT_OVERLAP_DETIK", 5.0),
                   timeout_detik=angka("GROQ_STT_TIMEOUT_DETIK", 300.0),
                   celah_detik=angka("GROQ_STT_CELAH_DETIK", 8.0),
                   bahasa=os.getenv("WHISPER_LANGUAGE", "").strip() or None)

    # ---------- Permintaan ke Groq ----------
    def _error_atau_jeda(self, r) -> float:
        """Untuk respons gagal: kembalikan jeda (detik) bila layak diulang, atau lempar STTError."""
        try:
            err = r.json().get("error") or {}
        except ValueError:
            err = {}
        pesan = _sensor(str(err.get("message") if isinstance(err, dict) else err) or r.text or "")[:300]
        kode = r.status_code
        if kode == 401:
            raise STTError("GROQ_API_KEY ditolak Groq (401). Periksa key di .env / console.groq.com/keys.")
        if kode == 404 or "does not exist" in pesan.lower():
            raise STTError(f"Model STT '{self.model}' tidak ditemukan di Groq ({kode}). Periksa GROQ_STT_MODEL.")
        if kode == 413:
            raise STTError(f"File audio terlalu besar untuk Groq (413). Turunkan GROQ_STT_MAKS_MB "
                           f"(sekarang {self.maks_byte / 1048576:.0f} MB). Detail: {pesan}")
        if kode == 429:
            cocok = re.search(r"\((RPM|RPD|ASH|ASD)\)", pesan)
            jenis = cocok.group(1) if cocok else ""
            waktu = re.search(r"try again in ([\d.hms]+)", pesan)
            jeda = _durasi(waktu.group(1)) if waktu else _durasi(r.headers.get("retry-after", ""))
            if jeda and jeda <= self.tunggu_maks:
                log.warning("Batas STT Groq (%s) tercapai, menunggu %.0f detik.", jenis or "?", jeda)
                return jeda + 1
            batas = _JENIS_BATAS.get(jenis, "kuota")
            lagi = f" Coba lagi dalam ±{_format_jam(jeda)}." if jeda else ""
            raise STTError(f"Batas STT Groq tercapai ({batas}).{lagi} Transkripsi bisa diulang lewat "
                           "'Proses ulang', atau pakai STT_PROVIDER=local.")
        if kode >= 500:
            return 0.0  # gangguan server: diulang dengan jeda bertahap
        raise STTError(f"Groq menolak audio ({kode}): {pesan}")

    def _kirim(self, http, path: Path, bahasa: Optional[str] = None) -> dict:
        import httpx

        data = {"model": self.model, "response_format": "verbose_json", "temperature": "0"}
        if bahasa or self.bahasa:
            data["language"] = bahasa or self.bahasa
        for ke in range(1, self.percobaan + 1):
            jeda_bertahap = min(60.0, 5.0 * 2 ** (ke - 1))
            try:
                with open(path, "rb") as f:
                    r = http.post(f"{self.url}/audio/transcriptions", data=data,
                                  files={"file": (path.name, f, "audio/flac")})
            except httpx.HTTPError as e:
                if ke == self.percobaan:
                    raise STTError(f"Koneksi ke Groq gagal ({type(e).__name__}). Periksa internet lalu "
                                   "klik 'Proses ulang'.") from e
                log.warning("STT Groq: %s, mencoba lagi dalam %.0f detik", type(e).__name__, jeda_bertahap)
                self._tidur(jeda_bertahap)
                continue
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError as e:
                    raise STTError(f"Jawaban STT Groq tidak bisa dibaca: {r.text[:200]}") from e
            jeda = self._error_atau_jeda(r)  # error yang tidak layak diulang langsung dilempar
            if ke == self.percobaan:
                raise STTError(f"STT Groq gagal setelah {ke} percobaan (HTTP {r.status_code}).")
            if r.status_code == 429 and jeda:
                self.tunggu_batas_detik += jeda  # dicatat terpisah dari waktu kerja (RQ2)
            self._tidur(jeda or jeda_bertahap)
        raise STTError("STT Groq gagal.")  # tidak tercapai

    # ---------- Transkripsi ----------
    def _siapkan_potongan(self, path_wav: Path, durasi: float, folder: Path) -> list:
        utuh = folder / "audio.flac"
        ke_flac(path_wav, utuh)
        ukuran = utuh.stat().st_size
        if ukuran <= self.maks_byte:
            return [(utuh, 0.0, -math.inf, math.inf)]
        n = max(2, math.ceil(ukuran / (self.maks_byte * 0.9)))
        for _ in range(20):
            potongan = []
            for k, (mulai, panjang, a, b) in enumerate(rencana_potongan(durasi, n, self.overlap)):
                f = folder / f"bagian_{k:03d}.flac"
                ke_flac(path_wav, f, mulai, panjang)
                potongan.append((f, mulai, a, b))
            if all(f.stat().st_size <= self.maks_byte for f, *_ in potongan):
                return potongan
            n += 1
        raise STTError("Audio tidak bisa dipecah di bawah batas ukuran Groq. Periksa GROQ_STT_MAKS_MB.")

    def _segmen_absolut(self, hasil: dict, offset: float, panjang: float, kode: str) -> tuple:
        """Segmen respons Groq → detik absolut; segmen tanpa ucapan dibuang. Mengembalikan (segmen, dibuang)."""
        daftar = hasil.get("segments")
        if daftar is None and str(hasil.get("text", "")).strip():
            daftar = [{"start": 0.0, "end": panjang, "text": hasil["text"]}]
        keluar, dibuang = [], 0
        for s in daftar or []:
            if _tanpa_ucapan(s):
                dibuang += 1
                continue
            keluar.append({"mulai_detik": offset + float(s.get("start") or 0),
                           "selesai_detik": offset + float(s.get("end") or 0),
                           "teks": s.get("text", ""), "bahasa": kode})
        return keluar, dibuang

    def _celah(self, segmen: list, awal: float, akhir: float) -> list:
        """Rentang [a, b) tanpa segmen yang panjangnya ≥ self.celah detik."""
        if self.celah <= 0:
            return []
        hasil, batas = [], awal
        for s in sorted(segmen, key=lambda x: x["mulai_detik"]):
            if s["mulai_detik"] - batas >= self.celah:
                hasil.append((batas, s["mulai_detik"]))
            batas = max(batas, s["selesai_detik"])
        if akhir - batas >= self.celah:
            hasil.append((batas, akhir))
        return hasil

    def transkripsi(self, path_wav: Path, progres: Callable[[float], None] = lambda p: None) -> HasilTranskripsi:
        import httpx

        durasi = durasi_wav(path_wav)
        self.tunggu_batas_detik = 0.0
        segmen, dibuang, bahasa_potongan, dipulihkan = [], 0, [], []
        with tempfile.TemporaryDirectory(prefix="stt_groq_") as tmp, \
                httpx.Client(transport=self._transport, timeout=self.timeout,
                             headers={"Authorization": f"Bearer {self._api_key}"}) as http:
            folder = Path(tmp)
            potongan = self._siapkan_potongan(path_wav, durasi, folder)
            for i, (f, offset, inti_awal, inti_akhir) in enumerate(potongan):
                akhir = durasi if i == len(potongan) - 1 else min(durasi, inti_akhir + self.overlap)
                hasil = self._kirim(http, f)
                kode = kode_bahasa(hasil.get("language"))
                bahasa_potongan.append(kode)
                milik, n_buang = self._segmen_absolut(hasil, offset, akhir - offset, kode)
                dibuang += n_buang
                # Isi celah sekali, dengan bahasa potongan ini (lihat docstring modul, nomor 6)
                for k, (a, b) in enumerate(self._celah(milik, offset, akhir)):
                    g = folder / f"celah_{i:03d}_{k:03d}.flac"
                    mulai = max(0.0, a - 0.5)
                    ke_flac(path_wav, g, mulai, min(durasi, b + 0.5) - mulai)
                    tambahan, n_buang = self._segmen_absolut(self._kirim(http, g, kode or None), mulai, b - mulai, kode)
                    dibuang += n_buang
                    tambahan = sorted((s for s in tambahan if a <= (s["mulai_detik"] + s["selesai_detik"]) / 2 < b),
                                      key=lambda s: s["mulai_detik"])
                    sebelum = [s for s in milik if s["selesai_detik"] <= a + 0.01]
                    if tambahan and sebelum:
                        terakhir = max(sebelum, key=lambda s: s["selesai_detik"])
                        tambahan[0]["teks"] = buang_ulangan(terakhir["teks"], tambahan[0]["teks"])
                    milik += tambahan
                    dipulihkan.append((round(a, 1), round(b, 1), len(tambahan)))
                for s in milik:
                    if inti_awal <= (s["mulai_detik"] + s["selesai_detik"]) / 2 < inti_akhir:
                        s["selesai_detik"] = min(s["selesai_detik"], durasi)
                        segmen.append(s)
                progres((i + 1) / len(potongan))
        segmen = rapikan_segmen(segmen)
        catatan = [f"STT cloud Groq ({self.model}): audio dikirim ke Groq.",
                   f"{len(potongan)} potongan FLAC; bahasa per potongan: {', '.join(b or '?' for b in bahasa_potongan)}."]
        if dipulihkan:
            catatan.append("Celah tanpa segmen dikirim ulang: " + "; ".join(
                f"{a}-{b} s → {n} segmen" for a, b, n in dipulihkan) + ".")
        if dibuang:
            catatan.append(f"{dibuang} segmen tanpa ucapan dibuang.")
        if self.tunggu_batas_detik:
            catatan.append(f"Menunggu batas Groq per menit/jam: {self.tunggu_batas_detik:.0f} detik.")
        return HasilTranskripsi(segmen=segmen, bahasa=bahasa_dominan(segmen) or next(
            (b for b in bahasa_potongan if b), ""), durasi_detik=durasi, model=f"groq/{self.model}",
            device="cloud", catatan=catatan, tunggu_batas_detik=round(self.tunggu_batas_detik, 2))
