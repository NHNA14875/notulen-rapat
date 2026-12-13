# syntax=docker/dockerfile:1
# Aplikasi notulen rapat: frontend React (hasil build) + backend FastAPI di satu port (8000).
#   CPU (bawaan):  docker compose up -d --build
#   GPU (NVIDIA):  docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
# Data (database, audio, transkrip, Chroma, cache model) ada di volume /data, tidak di dalam image.
# Panduan lengkap: DEPLOY.md

# ---------- Tahap 1: build frontend ----------
FROM node:24-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- Tahap 2: aplikasi ----------
FROM python:3.11-slim

# cpu = image lebih kecil untuk VPS tanpa GPU; cu128 = GPU NVIDIA (termasuk Blackwell / RTX 50xx)
ARG TORCH_INDEX=cpu
ARG TORCH_VERSION=2.11.0

# LD_LIBRARY_PATH: faster-whisper (CTranslate2) memakai cuBLAS/cuDNN dari paket pip nvidia-* yang ikut
# terpasang bersama torch cu128. Di image CPU folder itu tidak ada dan tidak berpengaruh.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_MODE=produksi \
    DATA_DIR=/data \
    HF_HOME=/data/cache/huggingface \
    FFMPEG_PATH=/usr/bin/ffmpeg \
    LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# torch dipasang lebih dulu dari index PyTorch agar pip tidak menarik versi CUDA besar dari PyPI
RUN pip install "torch==${TORCH_VERSION}" --index-url "https://download.pytorch.org/whl/${TORCH_INDEX}" \
    && pip install -r backend/requirements.txt

COPY backend/app backend/app
COPY --from=frontend /src/frontend/dist frontend/dist

# Jalan sebagai pengguna biasa, bukan root
RUN useradd --create-home --uid 10001 notulen \
    && mkdir -p /data \
    && chown notulen:notulen /data
USER notulen
WORKDIR /app/backend
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
