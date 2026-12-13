# Sistem Notulen Rapat Otomatis dan Chatbot Tanya Jawab

Aplikasi web yang mengubah rekaman rapat menjadi transkrip (Whisper lokal di GPU), notulen berbukti (LLM: Gemini, Groq, atau Ollama), dan chatbot tanya jawab yang selalu menyebut sumber (menit rekaman).

> Panduan lengkap akan dilengkapi di Fase 6. Status pengerjaan ada di `LAPORAN.md`.

## Instalasi singkat (PowerShell)

```powershell
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend; npm install; cd ..
copy .env.example .env   # lalu pilih LLM_PROVIDER dan isi key + model provider itu
```

Pilihan LLM (`LLM_PROVIDER` di `.env`):

| Nilai | Yang perlu diisi | Catatan |
|---|---|---|
| `gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL` | Kuota gratis kecil (mis. 20 permintaan/hari per model) |
| `groq` | `GROQ_API_KEY`, `GROQ_MODEL` (mis. `openai/gpt-oss-120b`) | Gratis: 1.000 permintaan/hari, 8.000 token/menit, 200.000 token/hari. Transkrip panjang otomatis dipecah agar muat batas per menit |
| `ollama` | `OLLAMA_MODEL` | Lokal, tanpa kuota; perlu server Ollama dan model yang sudah diunduh |

## Menjalankan

```powershell
powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
```

Buka http://localhost:5173.
