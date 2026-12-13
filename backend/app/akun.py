"""Kelola akun login dari terminal (tidak ada pendaftaran lewat web).

    python -m app.akun tambah <username>        # sandi ditanyakan 2x, tidak tampil di layar
    python -m app.akun ganti-sandi <username>   # semua sesi akun itu ikut berakhir
    python -m app.akun hapus <username>
    python -m app.akun daftar

Tanpa terminal interaktif (mis. skrip), sandi bisa dikirim lewat stdin:
    echo sandi-rahasia | python -m app.akun tambah hanif --sandi-stdin
Di Docker:  docker compose exec notulen python -m app.akun tambah hanif
"""
import argparse
import getpass
import sys

from sqlmodel import Session, select

from .auth import cek_sandi_baru, cek_username, hapus_sesi_pengguna, hash_sandi
from .db import Pengguna, engine, init_db


class AkunError(ValueError):
    pass


def _cari(s: Session, username: str):
    return s.exec(select(Pengguna).where(Pengguna.username == username)).first()


def tambah(username: str, sandi: str) -> Pengguna:
    username = cek_username(username)
    cek_sandi_baru(sandi)
    with Session(engine) as s:
        if _cari(s, username):
            raise AkunError(f"Akun '{username}' sudah ada.")
        p = Pengguna(username=username, hash_sandi=hash_sandi(sandi))
        s.add(p)
        s.commit()
        s.refresh(p)
        return p


def ganti_sandi(username: str, sandi: str) -> None:
    username = cek_username(username)
    cek_sandi_baru(sandi)
    with Session(engine) as s:
        p = _cari(s, username)
        if p is None:
            raise AkunError(f"Akun '{username}' tidak ditemukan.")
        p.hash_sandi = hash_sandi(sandi)
        s.add(p)
        s.commit()
        hapus_sesi_pengguna(s, p.id)


def hapus(username: str) -> None:
    username = cek_username(username)
    with Session(engine) as s:
        p = _cari(s, username)
        if p is None:
            raise AkunError(f"Akun '{username}' tidak ditemukan.")
        hapus_sesi_pengguna(s, p.id)
        s.delete(p)
        s.commit()


def daftar() -> list:
    with Session(engine) as s:
        return [(p.username, p.aktif, p.dibuat_pada) for p in s.exec(select(Pengguna).order_by(Pengguna.username))]


def _baca_sandi(dari_stdin: bool) -> str:
    if dari_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    sandi = getpass.getpass("Sandi baru: ")
    if getpass.getpass("Ulangi sandi: ") != sandi:
        raise AkunError("Kedua sandi tidak sama.")
    return sandi


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.akun", description="Kelola akun login aplikasi notulen.")
    sub = ap.add_subparsers(dest="perintah", required=True)
    for nama in ("tambah", "ganti-sandi"):
        p = sub.add_parser(nama)
        p.add_argument("username")
        p.add_argument("--sandi-stdin", action="store_true", help="baca sandi dari stdin (satu baris)")
    sub.add_parser("hapus").add_argument("username")
    sub.add_parser("daftar")
    a = ap.parse_args(argv)

    init_db()
    try:
        if a.perintah == "tambah":
            p = tambah(a.username, _baca_sandi(a.sandi_stdin))
            print(f"Akun '{p.username}' dibuat.")
        elif a.perintah == "ganti-sandi":
            ganti_sandi(a.username, _baca_sandi(a.sandi_stdin))
            print(f"Sandi '{a.username.strip().lower()}' diganti; semua sesinya berakhir.")
        elif a.perintah == "hapus":
            hapus(a.username)
            print(f"Akun '{a.username.strip().lower()}' dihapus.")
        else:
            baris = daftar()
            print("\n".join(f"{u}\t{'aktif' if aktif else 'nonaktif'}\t{t:%Y-%m-%d}" for u, aktif, t in baris)
                  or "Belum ada akun.")
    except ValueError as e:
        print(f"Gagal: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
