"""Ekspor notulen yang sudah disetujui ke DOCX dan PDF."""
import io
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from . import waktu
from .bukti import TERBUKTI

log = logging.getLogger(__name__)

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]
JENIS = {"organisasi": "Organisasi", "kampus": "Kampus", "publik": "Publik", "lainnya": "Lainnya"}
CATATAN_KAKI = ("Notulen ini disusun dengan bantuan sistem dari rekaman rapat, lalu diperiksa dan disetujui "
                "notulis. Menit di setiap poin merujuk ke rekaman rapat.")


def format_menit(detik: float) -> str:
    d = max(0, int(detik or 0))
    j, m, s = d // 3600, (d % 3600) // 60, d % 60
    return f"{j}:{m:02d}:{s:02d}" if j else f"{m}:{s:02d}"


def format_tanggal(iso: str) -> str:
    try:
        t = datetime.strptime(iso[:10], "%Y-%m-%d")
        return f"{t.day} {BULAN[t.month - 1]} {t.year}"
    except (ValueError, TypeError):
        return iso or "-"


def format_waktu(dt: Optional[datetime]) -> str:
    if dt is None:
        return "-"
    lokal = waktu.ke_lokal(dt)  # selalu WIB, tidak mengikuti zona waktu server
    return f"{lokal.day} {BULAN[lokal.month - 1]} {lokal.year} {lokal:%H:%M} {lokal.tzname()}"


def _info(rapat, notulen) -> list[tuple[str, str]]:
    return [
        ("Tanggal", format_tanggal(rapat.tanggal)),
        ("Jenis rapat", JENIS.get(rapat.jenis, rapat.jenis)),
        ("Durasi rekaman", format_menit(rapat.durasi_detik)),
        ("Disetujui notulis", format_waktu(notulen.disetujui_pada)),
    ]


def _keterangan_bukti(p: dict) -> str:
    """Baris bukti di bawah setiap poin: kutipan + menit, dan catatan bila tidak terverifikasi."""
    bagian = []
    if p.get("kutipan"):
        bagian.append(f"Bukti (menit {format_menit(p.get('detik', 0))}): “{p['kutipan']}”")
    if p.get("status") != TERBUKTI:
        bagian.append("[kutipan tidak terverifikasi otomatis]" if p.get("kutipan")
                      else "[tanpa kutipan rekaman]")
    if p.get("sumber") == "notulis":
        bagian.append("[ditambahkan notulis]")
    return " ".join(bagian)


def nama_file(rapat, ekstensi: str) -> str:
    aman = "".join(c if c.isalnum() or c in " -_" else "_" for c in rapat.judul).strip()[:60] or "rapat"
    return f"Notulen - {aman} - {rapat.tanggal}.{ekstensi}"


# ---------------- DOCX ----------------
def buat_docx(rapat, notulen, isi: dict) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    gaya = doc.styles["Normal"]
    gaya.font.name = "Calibri"
    gaya.font.size = Pt(11)

    judul = doc.add_heading("NOTULEN RAPAT", level=0)
    judul.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub = doc.add_paragraph(rapat.judul)
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.runs[0].bold = True
    sub.runs[0].font.size = Pt(14)

    def atur_lebar(tabel, lebar_cm: list) -> None:
        # Word memakai lebar kolom grid (gridCol); LibreOffice memakai lebar sel. Set keduanya.
        tabel.autofit = False
        for kolom, lebar in zip(tabel.columns, lebar_cm):
            kolom.width = Cm(lebar)
        for baris in tabel.rows:
            for sel, lebar in zip(baris.cells, lebar_cm):
                sel.width = Cm(lebar)

    tabel = doc.add_table(rows=0, cols=2)
    for k, v in _info(rapat, notulen):
        sel = tabel.add_row().cells
        sel[0].text, sel[1].text = k, v
        sel[0].paragraphs[0].runs[0].bold = True
    atur_lebar(tabel, [4.5, 11.5])

    def bukti(paragraf_induk, p):
        teks = _keterangan_bukti(p)
        if teks:
            r = paragraf_induk.add_run("\n" + teks)
            r.italic = True
            r.font.size = Pt(9)
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    doc.add_heading("Ringkasan", level=1)
    doc.add_paragraph(isi.get("ringkasan", ""))

    doc.add_heading("Keputusan", level=1)
    if not isi.get("keputusan"):
        doc.add_paragraph("Tidak ada.")
    for p in isi.get("keputusan", []):
        par = doc.add_paragraph(p["isi"], style="List Number")
        bukti(par, p)

    doc.add_heading("Tugas", level=1)
    if not isi.get("tugas"):
        doc.add_paragraph("Tidak ada.")
    else:
        t = doc.add_table(rows=1, cols=4)
        t.style = "Light Grid Accent 1"
        for sel, teks in zip(t.rows[0].cells, ["No", "Tugas", "Penanggung jawab", "Tenggat"]):
            sel.text = teks
            sel.paragraphs[0].runs[0].bold = True
        for i, p in enumerate(isi["tugas"], 1):
            sel = t.add_row().cells
            sel[0].text = str(i)
            sel[1].text = p["isi"]
            bukti(sel[1].paragraphs[0], p)
            sel[2].text = p.get("penanggung_jawab") or "-"
            sel[3].text = p.get("tenggat") or "-"
        atur_lebar(t, [1.0, 9.0, 3.3, 3.2])

    doc.add_heading("Poin penting", level=1)
    if not isi.get("poin_penting"):
        doc.add_paragraph("Tidak ada.")
    for p in isi.get("poin_penting", []):
        par = doc.add_paragraph(p["isi"], style="List Bullet")
        bukti(par, p)

    kaki = doc.add_paragraph()
    r = kaki.add_run("\n" + CATATAN_KAKI)
    r.italic = True
    r.font.size = Pt(8)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------- PDF ----------------
_KANDIDAT_FONT = [
    # (biasa, tebal, miring) — Windows lalu Linux/Docker (paket fonts-dejavu-core)
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/ariali.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
    ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
     "/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf"),
]
_font_pdf: Optional[tuple[str, str, str]] = None


def _daftarkan_font() -> tuple[str, str, str]:
    """Font TTF Unicode agar kutipan non-Latin-1 tetap tampil. Cadangan: Helvetica (hanya Latin-1)."""
    global _font_pdf
    if _font_pdf:
        return _font_pdf
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for biasa, tebal, miring in _KANDIDAT_FONT:
        if all(Path(f).is_file() for f in (biasa, tebal, miring)):
            pdfmetrics.registerFont(TTFont("NotulenSans", biasa))
            pdfmetrics.registerFont(TTFont("NotulenSans-Bold", tebal))
            pdfmetrics.registerFont(TTFont("NotulenSans-Italic", miring))
            addMapping("NotulenSans", 0, 0, "NotulenSans")
            addMapping("NotulenSans", 1, 0, "NotulenSans-Bold")
            addMapping("NotulenSans", 0, 1, "NotulenSans-Italic")
            addMapping("NotulenSans", 1, 1, "NotulenSans-Bold")
            _font_pdf = ("NotulenSans", "NotulenSans-Bold", "NotulenSans-Italic")
            return _font_pdf
    log.warning("Font TTF Unicode tidak ditemukan; PDF memakai Helvetica (karakter non-Latin bisa hilang).")
    _font_pdf = ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique")
    return _font_pdf


def buat_pdf(rapat, notulen, isi: dict) -> bytes:
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (ListFlowable, ListItem, Paragraph, SimpleDocTemplate,
                                    Table, TableStyle)

    biasa, tebal, miring = _daftarkan_font()
    s_judul = ParagraphStyle("judul", fontName=tebal, fontSize=18, alignment=TA_CENTER, spaceAfter=4)
    s_sub = ParagraphStyle("sub", fontName=tebal, fontSize=13, alignment=TA_CENTER, spaceAfter=12)
    s_h1 = ParagraphStyle("h1", fontName=tebal, fontSize=13, spaceBefore=12, spaceAfter=6,
                          textColor=colors.HexColor("#1e3a8a"))
    s_teks = ParagraphStyle("teks", fontName=biasa, fontSize=10.5, leading=14)
    s_bukti = ParagraphStyle("bukti", fontName=miring, fontSize=8.5, leading=11,
                             textColor=colors.HexColor("#555555"))
    s_kaki = ParagraphStyle("kaki", fontName=miring, fontSize=8, leading=10, spaceBefore=16)

    def poin(p) -> list:
        isi_poin = [Paragraph(escape(p["isi"]), s_teks)]
        ket = _keterangan_bukti(p)
        if ket:
            isi_poin.append(Paragraph(escape(ket), s_bukti))
        return isi_poin

    cerita = [Paragraph("NOTULEN RAPAT", s_judul), Paragraph(escape(rapat.judul), s_sub)]
    info = Table([[Paragraph(f"<b>{escape(k)}</b>", s_teks), Paragraph(escape(v), s_teks)]
                  for k, v in _info(rapat, notulen)], colWidths=[4.5 * cm, 11.5 * cm])
    info.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                              ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    cerita += [info, Paragraph("Ringkasan", s_h1), Paragraph(escape(isi.get("ringkasan", "")), s_teks)]

    def daftar_poin(judul: str, daftar: list, bernomor: bool) -> list:
        hasil = [Paragraph(judul, s_h1)]
        if not daftar:
            return hasil + [Paragraph("Tidak ada.", s_teks)]
        opsi = {"bulletType": "1", "bulletFormat": "%s."} if bernomor else {"bulletType": "bullet", "start": "•"}
        return hasil + [ListFlowable([ListItem(poin(p), leftIndent=14) for p in daftar],
                                     bulletFontName=biasa, bulletFontSize=10, leftIndent=14, **opsi)]

    cerita += daftar_poin("Keputusan", isi.get("keputusan", []), bernomor=True)
    cerita += _tabel_tugas(isi, poin, s_h1, s_teks)
    cerita += daftar_poin("Poin penting", isi.get("poin_penting", []), bernomor=False)
    cerita.append(Paragraph(escape(CATATAN_KAKI), s_kaki))

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title=f"Notulen - {rapat.judul}").build(cerita)
    return buf.getvalue()


def _tabel_tugas(isi, poin, s_h1, s_teks) -> list:
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, Table, TableStyle

    hasil = [Paragraph("Tugas", s_h1)]
    tugas = isi.get("tugas", [])
    if not tugas:
        return hasil + [Paragraph("Tidak ada.", s_teks)]
    baris = [[Paragraph(f"<b>{h}</b>", s_teks) for h in ("No", "Tugas", "Penanggung jawab", "Tenggat")]]
    for i, p in enumerate(tugas, 1):
        baris.append([Paragraph(str(i), s_teks), poin(p),
                      Paragraph(escape(p.get("penanggung_jawab") or "-"), s_teks),
                      Paragraph(escape(p.get("tenggat") or "-"), s_teks)])
    t = Table(baris, colWidths=[1 * cm, 8.6 * cm, 3.4 * cm, 3.6 * cm], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return hasil + [t]
