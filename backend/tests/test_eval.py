"""Alat uji Fase 7 (eval/) dengan data DUMMY: isian contoh di eval/contoh_dummy/, audio nada sintetis,
STT dan LLM tiruan, dan penilaian manusia yang DISIMULASIKAN oleh test (label dummy). Tidak ada API sungguhan.

Angka harapan dihitung manual dari isian dummy (lihat komentar di test_alur_lengkap_dummy)."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlmodel import Session

from app import stt
from app.audio import cari_ffmpeg
from app.db import Rapat, engine
from tests.bantuan import masuk

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))
import cek_isian  # noqa: E402
import hitung_metrik as hm  # noqa: E402
import isian as isian_mod  # noqa: E402
import jalankan_sistem as js  # noqa: E402
import lembar_penilaian as lp  # noqa: E402
import umum  # noqa: E402

CONTOH = ROOT / "eval" / "contoh_dummy" / "isian"

SEGMEN = {  # transkrip dummy per rapat
    "D01": [(0, 10, "Selamat pagi, kita mulai rapat persiapan seminar.", "id"),
            (10, 20, "Kita sepakati seminar diadakan tanggal dua puluh Maret.", "id"),
            (20, 30, "Budi bertugas memesan aula kampus.", "id"),
            (30, 40, "Pemesanan aula paling lambat hari Jumat.", "id")],
    "D02": [(0, 10, "Okay team, let's start the meeting.", "en"),
            (10, 20, "Kita putuskan iuran anggota naik menjadi dua puluh ribu.", "id"),
            (20, 30, "Sari will prepare the financial report.", "en")],
    "D03": [(0, 10, "Warga sepakat kerja bakti setiap hari Minggu.", "id"),
            (10, 20, "Disepakati juga pos ronda dibangun di ujung gang.", "id")],
}
NOTULEN = {  # jawaban LLM tiruan (dummy)
    "D01": {"ringkasan": "dummy", "keputusan": [
        {"isi": "Seminar diadakan tanggal 20 Maret", "kutipan": "seminar diadakan tanggal dua puluh Maret", "detik": 12}],
        "tugas": [{"penanggung_jawab": "Budi", "isi": "Memesan aula kampus", "tenggat": "Jumat",
                   "kutipan": "Budi bertugas memesan aula kampus", "detik": 22}],
        "poin_penting": [{"isi": "Rapat membahas persiapan seminar", "kutipan": "kita mulai rapat persiapan seminar",
                          "detik": 2}]},
    "D02": {"ringkasan": "dummy", "keputusan": [
        {"isi": "Rapat berikutnya hari Senin", "kutipan": "rapat berikutnya hari Senin", "detik": 5}],  # karangan
        "tugas": [{"penanggung_jawab": "Sari", "isi": "Menyiapkan laporan keuangan", "tenggat": "",
                   "kutipan": "Sari will prepare the financial report", "detik": 22}],
        "poin_penting": [{"isi": "Iuran anggota naik menjadi dua puluh ribu",
                          "kutipan": "iuran anggota naik menjadi dua puluh ribu", "detik": 12}]},
    "D03": {"ringkasan": "dummy", "keputusan": [
        {"isi": "Kerja bakti setiap hari Minggu", "kutipan": "Warga sepakat kerja bakti setiap hari Minggu", "detik": 2}],
        "tugas": [], "poin_penting": []},
}
# Penilaian manusia yang DISIMULASIKAN (dummy): teks poin → (keputusan, kunci_id)
PENILAIAN_POIN = {
    "seminar tanggal 20 maret": ("cocok", "D01-K01"),
    "pesan aula kampus": ("Cocok", "D01-K02"),
    "iuran naik jadi 20 ribu": ("cocok", "D02-K01"),
    "sari siapkan laporan keuangan": ("cocok", "D02-K02"),  # kategori salah (poin penting vs tugas)
    "kerja bakti tiap minggu": ("cocok", "D03-K01"),
    "pos ronda dibangun": ("cocok", "D03-K02"),
    "ronda dimulai bulan depan": ("salah", ""),
    "seminar diadakan tanggal 20 maret": ("cocok", "D01-K01"),
    "memesan aula kampus": ("cocok", "D01-K02; D01-K03"),  # tugas + tenggatnya
    "rapat membahas persiapan seminar": ("tidak ada", ""),
    "rapat berikutnya hari senin": ("salah", ""),
    "menyiapkan laporan keuangan": ("cocok", "D02-K02"),
    "iuran anggota naik menjadi dua puluh ribu": ("cocok", "d02-k01"),  # kategori salah (poin penting)
    "kerja bakti setiap hari minggu": ("cocok", "D03-K01"),
    "pos ronda dibangun di ujung gang": ("cocok", "D03-K02"),  # ditambah notulis B
}


@pytest.fixture
def kerja(tmp_path):
    """Folder kerja dummy: isian contoh + audio nada 2 detik di folder uji sementara."""
    folder_kerja, uji = tmp_path / "eval", tmp_path / "uji"
    shutil.copytree(CONTOH, folder_kerja / "isian")
    uji.mkdir()
    for nama in ("dummy_d01.mp3", "dummy_d02.mp3", "dummy_d03.mp3"):
        subprocess.run([cari_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "sine=frequency=300:duration=2", str(uji / nama)], check=True)
    return folder_kerja, uji


# ---------- Bagian kecil ----------
def test_baca_csv_excel_titik_koma_dan_cp1252(tmp_path):
    f = tmp_path / "x.csv"
    f.write_bytes("No;Jawaban\r\n1;Rapat ditunda sampai Senin – dummy\r\n\r\n".encode("cp1252"))
    assert umum.baca_csv(f) == [{"no": "1", "jawaban": "Rapat ditunda sampai Senin – dummy"}]
    f.write_text("﻿no,jawaban\n2,\"a, b\"\n", encoding="utf-8")
    assert umum.baca_csv(f) == [{"no": "2", "jawaban": "a, b"}]


def test_pengurai_waktu():
    assert umum.detik_dari_teks("1:02:03") == 3723 and umum.detik_dari_teks("12:34") == 754
    assert umum.detik_dari_teks("754,5") == 754.5 and umum.detik_dari_teks("1m30s") == 90
    assert umum.detik_dari_teks("2 menit 5 detik") == 125 and umum.detik_dari_teks("") is None
    with pytest.raises(umum.IsianError):
        umum.detik_dari_teks("sebentar")
    assert umum.format_menit(754) == "12:34" and umum.format_menit(3723) == "1:02:03"
    assert umum.daftar_id("d01-k02; D01-K03") == ["D01-K02", "D01-K03"]


def test_isian_contoh_valid_dan_kesalahan_dilaporkan_sekaligus(kerja):
    folder_kerja, uji = kerja
    isi = isian_mod.muat(folder_kerja / "isian", "metrik", uji_dir=uji)
    assert len(isi.rapat) == 3 and len(isi.kunci) == 7 and isi.waktu_pertanyaan[2] == 150
    assert isi.notulen_manual[-1]["jenis_poin"] == "poin_penting"  # "poin penting" dinormalkan
    assert any("rancangan uji 12" in p for p in isi.peringatan)

    rapat = folder_kerja / "isian" / "rapat.csv"
    teks = rapat.read_text(encoding="utf-8-sig")
    rapat.write_text(teks.replace("kampus,indonesia,ya", "kampus,indonesia,belum")
                     .replace("dummy_d03.mp3", "../rahasia.mp3"), encoding="utf-8-sig")
    (folder_kerja / "isian" / "kunci_jawaban.csv").open("a", encoding="utf-8").write("D09-K01,D09,putusan,x,99\n")
    with pytest.raises(umum.IsianError) as e:
        isian_mod.muat(folder_kerja / "isian", "metrik", uji_dir=uji)
    pesan = str(e.value)
    assert "izin_peserta" in pesan and "file_audio harus nama file" in pesan
    assert "D09" in pesan and "putusan" in pesan


def test_cek_isian_menyalin_template_bila_belum_ada(tmp_path, capsys):
    assert cek_isian.main(["--folder", str(tmp_path / "eval")]) == 1
    assert sorted(p.name for p in (tmp_path / "eval" / "isian").iterdir()) == sorted(
        p.name for p in umum.TEMPLATE_DIR.glob("*.csv"))
    assert "Template disalin" in capsys.readouterr().out


def test_banding_kunci_untuk_penengah(tmp_path):
    k1, k2 = tmp_path / "k1.csv", tmp_path / "k2.csv"
    umum.tulis_csv(k1, [{"rapat_id": "R01", "jenis_poin": "keputusan", "isi": "Seminar diadakan 20 Maret", "detik": "12"},
                        {"rapat_id": "R01", "jenis_poin": "tugas", "isi": "Budi memesan aula", "detik": "22"}])
    umum.tulis_csv(k2, [{"rapat_id": "R01", "jenis_poin": "keputusan", "isi": "Seminar diadakan tanggal 20 Maret",
                         "detik": "12"},
                        {"rapat_id": "R01", "jenis_poin": "keputusan", "isi": "Konsumsi dari kas himpunan", "detik": "40"}])
    baris = lp.banding_kunci(k1, k2, tmp_path / "banding.csv", cetak=lambda *a: None)
    status = sorted(b["status"] for b in baris)
    assert status == ["hanya penyusun 1", "hanya penyusun 2", "mirip"]
    assert (tmp_path / "banding.csv").exists()


def test_kategori_benar():
    assert hm.kategori_benar("tenggat", "tugas") and hm.kategori_benar("tenggat", "tenggat")
    assert hm.kategori_benar("keputusan", "keputusan") and not hm.kategori_benar("keputusan", "poin_penting")
    assert not hm.kategori_benar("tugas", "poin_penting")


# ---------- Alur lengkap ----------
def _stt_palsu(path_wav, progres=lambda p: None):
    with Session(engine) as s:
        judul = s.get(Rapat, int(Path(path_wav).stem)).judul
    rid = next(r for r, j in (("D01", "kampus"), ("D02", "organisasi"), ("D03", "publik")) if j in judul)
    segmen = [{"id": i, "mulai_detik": a, "selesai_detik": b, "teks": t, "bahasa": bhs}
              for i, (a, b, t, bhs) in enumerate(SEGMEN[rid])]
    return stt.HasilTranskripsi(segmen=segmen, bahasa="id", durasi_detik=segmen[-1]["selesai_detik"],
                                model="palsu", device="cpu")


def _tunggu(llm_palsu, detik):
    """Seolah menunggu batas token per menit Groq: benar-benar menunggu (singkat) supaya waktu terukur ikut naik."""
    time.sleep(detik)
    llm_palsu.penggunaan.tunggu_batas_detik += detik


def _llm_dispatcher(llm_palsu):
    def jawab(prompt):
        if "POTONGAN TRANSKRIP" in prompt:
            q = prompt.rsplit("PERTANYAAN:", 1)[1].strip()
            bagian = prompt.split("[P")[1:]

            def nomor(kata):
                return next(i for i, b in enumerate(bagian, 1) if kata in b)

            if q.startswith("Kapan"):
                return {"ditemukan": True, "jawaban": "Tanggal 20 Maret.", "sumber": [
                    {"potongan": nomor("dua puluh Maret"), "detik": 12, "kutipan": "seminar diadakan tanggal dua puluh Maret"}]}
            if q.startswith("Siapa"):
                _tunggu(llm_palsu, 0.2)
                return {"ditemukan": True, "jawaban": "Sari.", "sumber": [
                    {"potongan": nomor("financial"), "detik": 22, "kutipan": "Sari will prepare the financial report"}]}
            if q.startswith("Berapa"):
                return {"ditemukan": False, "jawaban": "", "sumber": []}
            return {"ditemukan": True, "jawaban": "Rapat organisasi iuran anggota.", "sumber": [
                {"potongan": nomor("iuran"), "detik": 12, "kutipan": "iuran anggota naik menjadi dua puluh ribu"}]}
        rid = next(r for r, j in (("D01", "kampus"), ("D02", "organisasi"), ("D03", "publik")) if j in prompt)
        if rid == "D02":
            _tunggu(llm_palsu, 0.3)
        return NOTULEN[rid]
    return jawab


def _koreksi_penguji_b(c, peta):
    """Penguji B (disimulasikan, dummy): D01 langsung disetujui, D02 poin karangan dihapus, D03 poin ditambah.
    Waktu aktif dilaporkan seperti halaman web (maks 120 detik per laporan): 600, 360, 840 detik."""
    for rid, laporan in (("D01", 5), ("D02", 3), ("D03", 7)):
        id_app = peta[rid]["id_aplikasi"]
        url = f"/api/rapat/{id_app}/notulen"
        c.post(f"{url}/buka")
        isi = c.get(url).json()["isi"]
        bagian = {b: [{k: p.get(k, "") for k in ("id", "isi", "kutipan", "detik", "penanggung_jawab", "tenggat")}
                      for p in isi[b]] for b in ("keputusan", "tugas", "poin_penting")}
        if rid == "D02":
            bagian["keputusan"] = []
        if rid == "D03":
            bagian["keputusan"].append({"isi": "Pos ronda dibangun di ujung gang",
                                        "kutipan": "pos ronda dibangun di ujung gang", "detik": 12})
        if rid != "D01":
            assert c.put(url, json={"ringkasan": isi["ringkasan"], **bagian}).status_code == 200
        for _ in range(laporan - 1):
            c.post(f"{url}/waktu", json={"detik": 120})
        assert c.post(f"{url}/setujui", json={"detik": 120}).json()["status"] == "disetujui"


def _nilai_lembar(path: Path, lewati_jawaban: str | None = None):
    """Penilai manusia DISIMULASIKAN (dummy): isi kolom keputusan dan kunci_id di Excel."""
    wb = load_workbook(path)
    ws = wb["Poin"]
    kolom = {c.value: c.column for c in ws[1]}
    for r in range(2, ws.max_row + 1):
        teks = umum.normal_teks(ws.cell(r, kolom["isi"]).value)
        kep, kid = PENILAIAN_POIN[teks]
        ws.cell(r, kolom["keputusan"]).value = kep
        ws.cell(r, kolom["kunci_id"]).value = kid
    ws = wb["Jawaban"]
    kolom = {c.value: c.column for c in ws[1]}
    for r in range(2, ws.max_row + 1):
        kode, jawaban = ws.cell(r, kolom["jawaban_kode"]).value, ws.cell(r, kolom["jawaban"]).value
        if kode == lewati_jawaban:
            continue
        ws.cell(r, kolom["keputusan"]).value = "salah" if jawaban == "Budi" else "benar"
    wb.save(path)


def test_alur_lengkap_dummy(kerja, monkeypatch, llm_palsu):
    from app.main import app

    folder_kerja, uji = kerja
    folder_sistem = umum.folder("sistem", folder_kerja)
    isi = isian_mod.muat(folder_kerja / "isian", "metrik", uji_dir=uji)
    monkeypatch.setattr(stt, "transkripsi", _stt_palsu)
    llm_palsu.jawaban = [_llm_dispatcher(llm_palsu)] * 30
    tidur = lambda d: time.sleep(0.05)  # noqa: E731

    with TestClient(app) as c:
        masuk(c)
        api = js.Api(c)
        api.masuk_bila_perlu()
        hasil = js.proses(api, isi, folder_sistem, uji, jeda_poll=0, cetak=lambda *a: None, tidur=tidur)
        assert hasil == {"selesai": ["D01", "D02", "D03"], "gagal": []}
        peta = json.loads((folder_sistem / "rapat_sistem.json").read_text(encoding="utf-8"))
        n_llm = len(llm_palsu.prompt)
        # Dijalankan lagi (mis. besoknya): tidak ada unggahan ulang, tidak ada panggilan LLM baru
        assert js.proses(api, isi, folder_sistem, uji, cetak=lambda *a: None)["selesai"] == ["D01", "D02", "D03"]
        assert json.loads((folder_sistem / "rapat_sistem.json").read_text(encoding="utf-8")) == peta
        assert len(llm_palsu.prompt) == n_llm

        jawaban = js.tanya(api, isi, folder_sistem, jeda=0, cetak=lambda *a: None, tidur=lambda d: None)
        assert sorted(jawaban) == [1, 2, 3, 4] and not any(j.get("galat") for j in jawaban.values())
        assert jawaban[2]["tunggu_batas_detik"] == 0.2 and jawaban[2]["waktu_jawab_detik"] >= 0.2 and jawaban[3]["ditemukan"] is False
        assert jawaban[4]["id_aplikasi"] is None  # pertanyaan lintas rapat
        assert c.get(f"/api/chat?rapat_id={peta['D01']['id_aplikasi']}").json()[-1]["waktu_tampil_detik"] is not None
        n_llm = len(llm_palsu.prompt)
        js.tanya(api, isi, folder_sistem, jeda=0, cetak=lambda *a: None)
        assert len(llm_palsu.prompt) == n_llm  # yang sudah dijawab tidak ditanyakan lagi

        assert js.ambil(api, isi, folder_sistem, cetak=lambda *a: None) == ["D01", "D02", "D03"]  # belum disetujui
        _koreksi_penguji_b(c, peta)
        assert js.ambil(api, isi, folder_sistem, cetak=lambda *a: None) == []

    waktu = {b["rapat_id"]: b for b in umum.baca_csv(folder_sistem / "waktu_sistem.csv")}
    assert waktu["D02"]["tunggu_batas_notulen_detik"] == "0.3" and waktu["D01"]["koreksi_aktif_detik"] == "600.0"
    assert waktu["D03"]["status_notulen"] == "disetujui"

    # Lembar penilaian tersamar
    info = lp.buat(isi, folder_kerja, saran="e5", seed=7, cetak=lambda *a: None)
    assert info["jumlah_poin"] == 15 and info["poin_per_sumber"] == {"A": 7, "B_draf": 7, "B_final": 7}
    assert info["jumlah_jawaban"] == 8
    lembar = folder_kerja / "lembar" / "lembar_penilaian.xlsx"
    wb = load_workbook(lembar)
    assert wb.sheetnames == ["Petunjuk", "Poin", "Jawaban", "Kunci"]
    kepala = [c.value for c in wb["Poin"][1]]
    assert "sumber" not in kepala and kepala == lp.KOLOM_POIN
    nilai = {str(c.value) for row in wb["Poin"].iter_rows(min_row=2) for c in row if c.value is not None}
    assert not nilai & {"A", "B", "B_draf", "B_final", "sistem", "notulis"}  # sumber tidak bocor
    assert wb["Poin"].data_validations.dataValidation[0].formula1 == '"cocok,salah,tidak_ada"'
    assert all(r[kepala.index("saran_kunci_id")] for r in wb["Poin"].iter_rows(min_row=2, values_only=True))
    rahasia = {b["kode"]: b["sumber"] for b in umum.baca_csv(folder_kerja / "lembar" / "sumber_RAHASIA.csv")}
    # poin yang tidak diubah notulis dinilai sekali: D01 3 + D02 2 + D03 1
    assert list(rahasia.values()).count("B_draf;B_final") == 6
    assert "B_draf" in rahasia.values() and "B_final" in rahasia.values()

    # Penilaian belum lengkap → hasil ditandai BELUM LENGKAP
    _nilai_lembar(lembar, lewati_jawaban="J03X")
    hasil = hm.jalankan(folder_kerja, grafik=False, cetak=lambda *a: None)
    assert hasil["lengkap"] is False and "belum dinilai: 0 poin dan 1 jawaban" in hasil["kekurangan"][0]
    md = (folder_kerja / "hasil" / "hasil_metrik.md").read_text(encoding="utf-8")
    assert "BELUM LENGKAP" in md

    # Lembar yang sudah berisi penilaian tidak boleh tertimpa
    with pytest.raises(umum.IsianError, match="(?i)tidak ditimpa"):
        lp.buat(isi, folder_kerja, saran="teks", cetak=lambda *a: None)

    _nilai_lembar(lembar)
    hasil = hm.jalankan(folder_kerja, grafik=True, cetak=lambda *a: None)
    assert hasil["lengkap"] is True, hasil["kekurangan"]
    k = hasil["keseluruhan"]
    p, j, w = k["rq1"]["poin"], k["rq1"]["jawaban"], k["rq2"]
    # A: tercatat 6/7 (D01-K03 tenggat terlewat), kategori benar 5/7 (D02-K02 sebagai poin penting), salah 1
    assert (p["A"]["tercatat"], p["A"]["kategori_benar"], p["A"]["salah"]) == (6, 5, 1)
    assert p["A"]["persen_tercatat"] == 85.7 and p["A"]["persen_kategori_benar"] == 71.4
    # B final: 7/7, kategori 6/7 (D02-K01 sebagai poin penting), salah 0 (poin karangan dihapus notulis), tambahan 1
    assert (p["B_final"]["tercatat"], p["B_final"]["kategori_benar"], p["B_final"]["salah"],
            p["B_final"]["tambahan"]) == (7, 6, 0, 1)
    # B draf: D03-K02 belum ada, poin karangan masih ada
    assert (p["B_draf"]["tercatat"], p["B_draf"]["kategori_benar"], p["B_draf"]["salah"]) == (6, 5, 1)
    # Jawaban: A 3/4 (no 2 salah), B 4/4; sumber tepat A 2/3 (no 2 tanpa menit), B 3/3 (no 3 tidak dihitung)
    assert (j["A"]["benar"], j["B"]["benar"], j["A"]["pertanyaan"]) == (3, 4, 4)
    assert (j["A"]["sumber_tepat"], j["A"]["sumber_layak"], j["B"]["sumber_tepat"]) == (2, 3, 3)
    # RQ2: A notulen (1800+1200+900)/3, A jawab (120+150+300+90)/4
    assert w["notulen"]["a"] == 1300 and w["jawaban"]["a"] == 165
    assert w["notulen"]["b_koreksi"] == pytest.approx(600) and w["notulen"]["b_tunggu_batas"] == 0.1
    assert w["notulen"]["b_total"] == pytest.approx(w["notulen"]["b_proses"] + w["notulen"]["b_koreksi"], abs=0.02)
    assert w["jawaban"]["b_tunggu_batas"] == 0.05 and w["jawaban"]["n_b"] == 4
    assert w["jawaban"]["b_tanpa_tunggu"] >= 0 and w["notulen"]["b_proses"] >= w["notulen"]["b_tunggu_batas"]
    assert w["notulen"]["hemat_persen"] > 50 and w["jawaban"]["hemat_persen"] > 90
    # Rincian
    assert hasil["per_jenis_kunci"]["tenggat"]["A"]["tercatat"] == 0
    assert hasil["per_jenis_kunci"]["tenggat"]["B_final"]["tercatat"] == 1
    indo = hasil["per_bahasa_rapat"]["indonesia"]["rq1"]["poin"]
    assert indo["A"]["persen_tercatat"] == 80.0 and indo["B_final"]["persen_tercatat"] == 100.0
    assert hasil["per_jenis_rapat"]["organisasi"]["rq1"]["poin"]["A"]["persen_kategori_benar"] == 50.0
    assert hasil["per_jenis_rapat"]["lintas rapat (pertanyaan saja)"]["rq1"]["jawaban"]["B"]["benar"] == 1

    md = (folder_kerja / "hasil" / "hasil_metrik.md").read_text(encoding="utf-8")
    assert "| RQ | Metrik | A: manual | B: sistem |" in md and "Status data: **LENGKAP**" in md
    assert "DATA DUMMY — BUKAN HASIL UJI" in md and hasil["rapat_dummy"] == ["D01", "D02", "D03"]
    assert "| RQ1 | Poin kunci tercatat (apa pun kategorinya) | 85,7% (6/7) | 100,0% (7/7) |" in md
    assert "| RQ1 | Poin kunci tercatat dengan kategori benar | 71,4% (5/7) | 85,7% (6/7) |" in md
    assert "| RQ2 | Rata-rata waktu membuat notulen per rapat | 21 menit 40 detik |" in md
    assert "menunggu batas token per menit Groq" in md
    for nama in ("grafik_rq1.png", "grafik_rq2.png", "grafik_per_jenis_rapat.png", "grafik_per_bahasa_rapat.png"):
        assert (folder_kerja / "hasil" / nama).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(umum.baca_csv(folder_kerja / "hasil" / "per_rapat.csv")) == 3


class _ApiServerLain:
    """Aplikasi dengan DB lain (salah --url/DATA_DIR): rapat #1 milik rapat orang lain, rapat #2 tidak ada."""

    def __init__(self):
        self.terkirim = []

        class _Respons:
            status_code, text = 500, "dummy"

            def json(self):
                return {"detail": "dummy"}

        self.k = type("K", (), {"base_url": "http://server-lain",
                                "post": lambda _, url, **kw: self.terkirim.append(url) or _Respons()})()

    def rapat(self, id_app):
        return {"id": 1, "judul": "rapat orang lain", "status": "selesai"} if id_app == 1 else None

    def notulen(self, id_app):
        raise AssertionError("notulen server lain tidak boleh diambil")

    def unggah(self, *a):
        raise AssertionError("tidak boleh mengunggah ke server lain")


def test_salah_server_tidak_menimpa_atau_mencampur_data(kerja):
    folder_kerja, uji = kerja
    isi = isian_mod.muat(folder_kerja / "isian", "sistem", uji_dir=uji)
    sistem = umum.folder("sistem", folder_kerja)
    (sistem / "rapat_sistem.json").write_text(json.dumps({"D01": {"id_aplikasi": 1}, "D02": {"id_aplikasi": 2}}),
                                              encoding="utf-8")
    (sistem / "notulen").mkdir()
    for rid in ("D01", "D02"):
        (sistem / "notulen" / f"{rid}.json").write_text(json.dumps(
            {"rapat_id": rid, "id_aplikasi": 0, "rapat": {"judul": "dummy"},
             "notulen": {"status": "disetujui", "durasi_aktif_detik": 60}}), encoding="utf-8")
    simpanan = {f.name: f.read_bytes() for f in (sistem / "notulen").iterdir()}
    pesan, api = [], _ApiServerLain()

    belum = js.ambil(api, isi, sistem, cetak=pesan.append)
    assert {f.name: f.read_bytes() for f in (sistem / "notulen").iterdir()} == simpanan  # tidak tertimpa
    assert belum == ["D03"] and sum("PERINGATAN" in p for p in pesan) == 2
    assert "berjudul 'rapat orang lain'" in pesan[0] and "tidak ada" in pesan[1]

    with pytest.raises(js.GagalApi, match="berjudul 'rapat orang lain'"):  # id sama, rapat lain
        js.proses(api, isi, sistem, uji, cetak=lambda *a: None)
    (sistem / "rapat_sistem.json").write_text(json.dumps({"D01": {"id_aplikasi": 2}}), encoding="utf-8")
    with pytest.raises(js.GagalApi, match="sudah disetujui dan tersimpan"):  # hilang, padahal sudah disetujui
        js.proses(api, isi, sistem, uji, cetak=lambda *a: None)

    (sistem / "rapat_sistem.json").write_text(json.dumps({"D01": {"id_aplikasi": 1}, "D02": {"id_aplikasi": 2}}),
                                              encoding="utf-8")
    hasil = js.tanya(api, isi, sistem, jeda=0, cetak=lambda *a: None, tidur=lambda d: None)
    assert "berjudul" in hasil[1]["galat"] and "tidak ada" in hasil[2]["galat"] and "belum diproses" in hasil[3]["galat"]
    assert api.terkirim == ["/api/chat"]  # hanya pertanyaan lintas rapat (no 4) yang dikirim

    # --ulang yang gagal (server salah) tidak menghapus jawaban lama yang sudah benar
    lama = {"1": {"no": 1, "jawaban": "Tanggal 20 Maret (dummy)"}, "4": {"no": 4, "jawaban": "D02 (dummy)"}}
    (sistem / "jawaban_sistem.json").write_text(json.dumps(lama), encoding="utf-8")
    hasil = js.tanya(api, isi, sistem, jeda=0, ulang=True, cetak=pesan.append, tidur=lambda d: None)
    assert hasil[1] == lama["1"] and hasil[4] == lama["4"] and "galat" in hasil[2]
    assert json.loads((sistem / "jawaban_sistem.json").read_text(encoding="utf-8"))["1"] == lama["1"]
    assert sum("jawaban lama dipertahankan" in p for p in pesan) == 2


def test_saran_llm_hanya_mengisi_kolom_saran(kerja, llm_palsu):
    """--saran llm dengan LLM tiruan (dummy, 0 token): saran masuk kolom saran_llm, kolom keputusan tetap kosong;
    bila LLM gagal di tengah jalan, lembar tetap dibuat."""
    import re

    from app.llm import LLMError

    folder_kerja, uji = kerja
    isi = isian_mod.muat(folder_kerja / "isian", "lembar", uji_dir=uji)

    def jawab(prompt):
        if "POIN NOTULEN" in prompt:
            kode = re.findall(r"^- (D\d\d-P\d{3}) ", prompt, re.M)
            return {"saran": [{"poin_kode": k, "perkiraan": "cocok", "kunci_id": ["X-K01"], "alasan": "dummy"}
                              for k in kode]}
        return {"saran": [{"jawaban_kode": k, "perkiraan": "benar", "alasan": "dummy"}
                          for k in re.findall(r"^KODE (J\d\d[XYZ])", prompt, re.M)]}

    llm_palsu.jawaban = [jawab] * 10
    pesan = []
    info = lp.buat(isi, folder_kerja, saran="llm", provider=llm_palsu, cetak=pesan.append)
    assert len(llm_palsu.prompt) == 4  # 3 rapat + 1 kelompok jawaban (≤10 per permintaan)
    assert info["saran"] == "llm" and info["jumlah_poin"] == 7
    baris = umum.baca_xlsx(folder_kerja / "lembar" / "lembar_penilaian.xlsx", "Poin")
    assert all(b["saran_llm"].startswith("cocok X-K01") and not b["keputusan"] for b in baris)
    jwb = umum.baca_xlsx(folder_kerja / "lembar" / "lembar_penilaian.xlsx", "Jawaban")
    assert all(b["saran_llm"] == "benar — dummy" and not b["keputusan"] for b in jwb)

    gagal_kedua = iter([None, LLMError("kuota dummy habis")])

    def jawab_lalu_gagal(prompt):
        e = next(gagal_kedua)
        if e:
            raise e
        return jawab(prompt)

    llm_palsu.jawaban = [jawab_lalu_gagal] * 4
    pesan.clear()
    lp.buat(isi, folder_kerja, saran="llm", provider=llm_palsu, timpa=True, cetak=pesan.append)
    assert any("Saran LLM berhenti" in p for p in pesan)
    assert (folder_kerja / "lembar" / "lembar_penilaian.xlsx").exists()


def test_lembar_salah_isi_ditolak_dengan_pesan_jelas(kerja):
    folder_kerja, uji = kerja
    isi = isian_mod.muat(folder_kerja / "isian", "metrik", uji_dir=uji)
    sumber = {"D01-P001": ["A"], "J01X": ["B"]}
    with pytest.raises(umum.IsianError) as e:
        hm.periksa_lembar(isi, [{"poin_kode": "D01-P001", "rapat_id": "D01", "keputusan": "cocok", "kunci_id": ""},
                                {"poin_kode": "D01-P009", "rapat_id": "D01", "keputusan": "cocok", "kunci_id": "D01-K01"}],
                          [{"jawaban_kode": "J01X", "no": "1", "keputusan": "betul"}], sumber)
    pesan = str(e.value)
    assert "kunci_id kosong" in pesan and "kode tidak dikenal" in pesan and "harus benar, salah" in pesan
    with pytest.raises(umum.IsianError, match="milik rapat D02"):
        hm.periksa_lembar(isi, [{"poin_kode": "D01-P001", "rapat_id": "D01", "keputusan": "cocok",
                                 "kunci_id": "D02-K01"}], [], sumber)


def test_cap_waktu_hasil_metrik_dalam_wib():
    from datetime import timedelta

    from app import waktu

    assert umum.ZONA_WAKTU == waktu.NAMA_ZONA  # sama dengan aplikasi
    assert umum.sekarang_wib().utcoffset() == timedelta(hours=7)
