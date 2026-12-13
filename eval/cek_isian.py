r"""Siapkan folder isian dan periksa isian tim sebelum menjalankan skrip lain.

    backend\.venv\Scripts\python.exe eval\cek_isian.py              # periksa semua isian (tahap metrik)
    backend\.venv\Scripts\python.exe eval\cek_isian.py --tahap sistem   # cukup rapat + pertanyaan

Bila data/eval/isian/ belum ada, template kosong disalin ke sana dulu.
"""
import argparse
import shutil
import sys
from pathlib import Path

from isian import TAHAP, muat
from umum import EVAL_DIR, TEMPLATE_DIR, UJI_DIR, IsianError


def siapkan(folder_isian: Path) -> list[str]:
    folder_isian.mkdir(parents=True, exist_ok=True)
    disalin = []
    for t in sorted(TEMPLATE_DIR.glob("*.csv")):
        tujuan = folder_isian / t.name
        if not tujuan.exists() and not tujuan.with_suffix(".xlsx").exists():
            shutil.copy(t, tujuan)
            disalin.append(t.name)
    return disalin


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", type=Path, default=EVAL_DIR, help="folder kerja (bawaan data/eval)")
    ap.add_argument("--tahap", choices=list(TAHAP), default="metrik")
    ap.add_argument("--uji", type=Path, default=UJI_DIR, help="folder rekaman uji (bawaan data/uji)")
    a = ap.parse_args(argv)
    folder_isian = a.folder / "isian"
    disalin = siapkan(folder_isian)
    if disalin:
        print(f"Template disalin ke {folder_isian}: {', '.join(disalin)}. Isi dulu, lalu jalankan lagi.")
        return 1
    try:
        isi = muat(folder_isian, a.tahap, uji_dir=a.uji)
    except IsianError as e:
        print(f"ISIAN BELUM BENAR ({folder_isian}):\n{e}")
        return 1
    print(f"Isian OK untuk tahap '{a.tahap}': {len(isi.rapat)} rapat, {len(isi.pertanyaan)} pertanyaan"
          + (f", {len(isi.kunci)} poin kunci, {len(isi.notulen_manual)} poin notulen manual" if a.tahap != "sistem" else ""))
    for p in isi.peringatan:
        print("  peringatan:", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
