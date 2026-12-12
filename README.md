# Sistem Notulen Rapat Otomatis dan Chatbot Tanya Jawab

Aplikasi web yang mengubah rekaman rapat menjadi transkrip (Whisper lokal di GPU), notulen berbukti (Gemini), dan chatbot tanya jawab yang selalu menyebut sumber (menit rekaman).

> Panduan lengkap akan dilengkapi di Fase 6. Status pengerjaan ada di `LAPORAN.md`.

## Instalasi singkat (PowerShell)

```powershell
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend; npm install; cd ..
copy .env.example .env   # lalu isi GEMINI_API_KEY dan GEMINI_MODEL
```

## Menjalankan

```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
```

Buka http://localhost:5173.
