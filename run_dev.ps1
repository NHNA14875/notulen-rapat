# Menjalankan backend (FastAPI, port 8000) dan frontend (Vite, port 5173) sekaligus.
# Pemakaian:  powershell -ExecutionPolicy Bypass -File .\run_dev.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
    Write-Host 'backend\.venv belum ada. Jalankan dulu langkah instalasi di README.md' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
    Write-Host 'Memasang dependensi frontend (npm install)...'
    Push-Location (Join-Path $root 'frontend'); npm install; Pop-Location
}

$backend = Start-Process -FilePath $python -WorkingDirectory (Join-Path $root 'backend') `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000' `
    -PassThru -NoNewWindow
$frontend = Start-Process -FilePath 'cmd.exe' -WorkingDirectory (Join-Path $root 'frontend') `
    -ArgumentList '/c', 'npm', 'run', 'dev' -PassThru -NoNewWindow

Write-Host ''
Write-Host 'Backend : http://127.0.0.1:8000/docs' -ForegroundColor Green
Write-Host 'Aplikasi: http://localhost:5173' -ForegroundColor Green
Write-Host 'Tekan Ctrl+C untuk menghentikan keduanya.'

try {
    while (-not $backend.HasExited -and -not $frontend.HasExited) { Start-Sleep -Seconds 1 }
}
finally {
    foreach ($p in @($backend, $frontend)) {
        if ($p -and -not $p.HasExited) { & taskkill /PID $p.Id /T /F | Out-Null }
    }
}
