"""Periksa sintaks file Docker TANPA Docker terpasang (Docker Desktop sengaja tidak dipasang di laptop ini).

- docker-compose.yml dan docker-compose.gpu.yml (sendiri-sendiri dan sesudah digabung) divalidasi dengan
  skema JSON resmi compose-spec (skema yang sama dipakai Docker Compose). Skema diunduh dari GitHub.
- Dockerfile diperiksa dengan pemeriksa sederhana: instruksi valid, bentuk JSON (CMD/HEALTHCHECK/VOLUME),
  nama tahap di COPY --from, ARG yang dipakai sudah dideklarasikan, sumber COPY ada dan tidak
  terblokir .dockerignore.
Ini BUKAN pengganti `docker build`: instalasi paket di dalam image baru teruji saat build sungguhan.

    python -m tests.manual.cek_docker
"""
import fnmatch
import json
import re
import shlex
import sys
import urllib.request
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[3]
URL_SKEMA = "https://raw.githubusercontent.com/compose-spec/compose-spec/main/schema/compose-spec.json"
INSTRUKSI = {"FROM", "RUN", "CMD", "LABEL", "EXPOSE", "ENV", "ADD", "COPY", "ENTRYPOINT", "VOLUME", "USER",
             "WORKDIR", "ARG", "ONBUILD", "STOPSIGNAL", "HEALTHCHECK", "SHELL"}
BENTUK_JSON = {"CMD", "ENTRYPOINT", "VOLUME", "SHELL", "RUN"}


def gabung(a, b):
    """Gabung file compose seperti `-f a -f b` (map digabung rekursif, nilai lain ditimpa)."""
    if isinstance(a, dict) and isinstance(b, dict):
        hasil = dict(a)
        for k, v in b.items():
            hasil[k] = gabung(a[k], v) if k in a else v
        return hasil
    return b


def cek_compose(skema) -> list:
    error = []
    validator = jsonschema.validators.validator_for(skema)(skema)
    dok = {}
    for nama in ("docker-compose.yml", "docker-compose.gpu.yml"):
        dok[nama] = yaml.safe_load((ROOT / nama).read_text(encoding="utf-8"))
    dok["gabungan (cpu + gpu)"] = gabung(dok["docker-compose.yml"], dok["docker-compose.gpu.yml"])
    for nama, isi in dok.items():
        salah = sorted(validator.iter_errors(isi), key=lambda e: list(e.path))
        for e in salah:
            error.append(f"{nama}: {'/'.join(map(str, e.path))}: {e.message}")
        print(f"  compose {nama}: {'OK' if not salah else f'{len(salah)} error'}")
    gpu = dok["gabungan (cpu + gpu)"]["services"]["notulen"]
    if gpu["build"]["args"]["TORCH_INDEX"] != "cu128" or gpu["environment"]["WHISPER_DEVICE"] != "cuda":
        error.append("gabungan GPU tidak memakai torch cu128 / WHISPER_DEVICE=cuda")
    if gpu["build"]["context"] != ".":
        error.append("gabungan GPU kehilangan build.context")
    return error


def pola_dockerignore() -> list:
    baris = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    return [b.strip() for b in baris if b.strip() and not b.strip().startswith("#")]


def diabaikan(path: str, pola: list) -> bool:
    """Perkiraan aturan .dockerignore (pola terakhir yang cocok menang; '!' = pengecualian)."""
    hasil = False
    bagian = path.split("/")
    for p in pola:
        neg = p.startswith("!")
        p = p.lstrip("!").rstrip("/")
        p_glob = p.replace("**/", "*/") if p.startswith("**/") else p
        cocok = any(fnmatch.fnmatch("/".join(bagian[:i]), p) or fnmatch.fnmatch("/".join(bagian[:i]), p_glob)
                    or (p.startswith("**/") and fnmatch.fnmatch(bagian[i - 1], p[3:]))
                    for i in range(1, len(bagian) + 1))
        if cocok:
            hasil = not neg
    return hasil


def baris_dockerfile(teks: str):
    """Gabung baris lanjutan (\\) dan buang komentar; hasilkan (nomor_baris, instruksi, argumen)."""
    kumpul, mulai = "", 0
    for no, b in enumerate(teks.splitlines(), 1):
        s = b.strip()
        if s.startswith("#") or (not s and not kumpul):
            continue
        if not kumpul:
            mulai = no
        if s.endswith("\\"):
            kumpul += s[:-1] + " "
            continue
        kumpul += s
        instr, _, arg = kumpul.strip().partition(" ")
        yield mulai, instr.upper(), arg.strip()
        kumpul = ""
    if kumpul:
        yield mulai, "<BARIS LANJUTAN TIDAK SELESAI>", kumpul


def cek_dockerfile() -> list:
    error = []
    teks = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    if not teks.startswith("# syntax=docker/dockerfile:1"):
        error.append("baris pertama sebaiknya '# syntax=docker/dockerfile:1'")
    pola = pola_dockerignore()
    tahap, arg_global, arg_tahap, env_tahap, ada_from = [], set(), set(), set(), False
    for no, instr, arg in baris_dockerfile(teks):
        lokasi = f"Dockerfile:{no} {instr}"
        if instr not in INSTRUKSI:
            error.append(f"{lokasi}: instruksi tidak dikenal")
            continue
        if not ada_from and instr not in ("FROM", "ARG"):
            error.append(f"{lokasi}: instruksi sebelum FROM")
        if instr == "ARG":
            nama = arg.split("=")[0]
            (arg_tahap if ada_from else arg_global).add(nama)
            continue
        dipakai = set(re.findall(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)", arg))
        if instr == "FROM":
            ada_from, arg_tahap, env_tahap = True, set(), set()
            m = re.match(r"^(\S+)(?:\s+AS\s+(\S+))?$", arg, re.I)
            if not m:
                error.append(f"{lokasi}: format FROM salah")
            elif m.group(2):
                tahap.append(m.group(2))
            for v in dipakai - arg_global:
                error.append(f"{lokasi}: ARG {v} belum dideklarasikan sebelum FROM")
            continue
        if instr in ("RUN", "COPY", "ADD", "WORKDIR", "USER", "EXPOSE"):
            for v in dipakai - arg_tahap - env_tahap - {"PATH", "HOME"}:
                error.append(f"{lokasi}: variabel ${v} tidak dideklarasikan (ARG/ENV)")
        if instr in BENTUK_JSON and arg.startswith("["):
            try:
                isi = json.loads(arg)
                assert isinstance(isi, list) and all(isinstance(x, str) for x in isi)
            except (ValueError, AssertionError):
                error.append(f"{lokasi}: bentuk JSON tidak valid")
        if instr == "HEALTHCHECK":
            m = re.match(r"^((?:--(?:interval|timeout|start-period|start-interval|retries)=\S+\s+)*)(CMD|NONE)\b(.*)$",
                         arg)
            if not m:
                error.append(f"{lokasi}: format HEALTHCHECK salah")
            elif m.group(3).strip().startswith("["):
                try:
                    json.loads(m.group(3).strip())
                except ValueError:
                    error.append(f"{lokasi}: CMD JSON HEALTHCHECK tidak valid")
        if instr == "ENV":
            try:
                pasangan = shlex.split(arg)
                assert pasangan and all("=" in p for p in pasangan)
                env_tahap |= {p.split("=", 1)[0] for p in pasangan}
            except (ValueError, AssertionError):
                error.append(f"{lokasi}: format ENV harus KUNCI=nilai")
        if instr == "EXPOSE" and not all(re.fullmatch(r"\d+(/(tcp|udp))?", p) for p in arg.split()):
            error.append(f"{lokasi}: port tidak valid")
        if instr in ("COPY", "ADD"):
            bagian = shlex.split(arg)
            opsi = [b for b in bagian if b.startswith("--")]
            sumber = [b for b in bagian if not b.startswith("--")][:-1]
            dari = next((o.split("=", 1)[1] for o in opsi if o.startswith("--from=")), None)
            if dari is not None:
                if dari not in tahap:
                    error.append(f"{lokasi}: tahap '{dari}' tidak ada (tahap: {tahap})")
                continue
            for s in sumber:
                path = s.rstrip("/") or "."
                if not (ROOT / path).exists():
                    error.append(f"{lokasi}: sumber '{s}' tidak ada di konteks build")
                elif path != "." and diabaikan(path, pola):
                    error.append(f"{lokasi}: sumber '{s}' terblokir .dockerignore")
    print(f"  Dockerfile: {len(tahap) + 1} tahap ({', '.join(tahap)} + akhir)")
    return error


def cek_dockerignore() -> list:
    pola = pola_dockerignore()
    error = []
    for wajib in (".env", "data/x.db", "data/audio/1_asli.mp3", "backend/.venv/x", "frontend/node_modules/x",
                  "rekaman.wav"):
        if not diabaikan(wajib, pola):
            error.append(f".dockerignore tidak mengecualikan {wajib}")
    for perlu in ("backend/app/main.py", "backend/requirements.txt", "frontend/package.json",
                  "frontend/src/App.jsx", ".env.example"):
        if diabaikan(perlu, pola):
            error.append(f".dockerignore mengecualikan file yang dibutuhkan: {perlu}")
    print(f"  .dockerignore: {len(pola)} pola")
    return error


def main() -> int:
    print("Mengunduh skema compose-spec ...")
    with urllib.request.urlopen(URL_SKEMA, timeout=30) as r:
        skema = json.load(r)
    error = cek_compose(skema) + cek_dockerfile() + cek_dockerignore()
    for e in error:
        print("  ERROR", e)
    print("HASIL:", "LULUS" if not error else f"{len(error)} masalah")
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
