# Mode produksi di laptop: frontend hasil build + API di SATU port (bawaan http://127.0.0.1:8000).
# Dipakai untuk akses dari internet lewat Cloudflare Tunnel (lihat DEPLOY.md bagian a).
# Pemakaian:
#   powershell -ExecutionPolicy Bypass -File .\run_prod.ps1            # build frontend bila belum ada
#   powershell -ExecutionPolicy Bypass -File .\run_prod.ps1 -Build     # paksa build ulang frontend
#   powershell -ExecutionPolicy Bypass -File .\run_prod.ps1 -Port 8080
param(
    [switch]$Build,
    [int]$Port = 8000,
    [string]$Alamat = '127.0.0.1'  # 127.0.0.1 = hanya dari laptop ini / Cloudflare Tunnel
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$dist = Join-Path $root 'frontend\dist\index.html'
$envFile = Join-Path $root '.env'

if (-not (Test-Path $python)) {
    Write-Host 'backend\.venv belum ada. Jalankan dulu langkah instalasi di README.md' -ForegroundColor Red
    exit 1
}
# AUTH_AKTIF=true/1/ya/yes di .env = login wajib (bawaan false). Variabel lingkungan yang sudah ada menang, sama seperti aplikasi.
if ($env:AUTH_AKTIF) { $nilaiAuth = $env:AUTH_AKTIF }
elseif (Test-Path $envFile) {
    $baris = Select-String -Path $envFile -Pattern '^\s*AUTH_AKTIF\s*=\s*(\S*)' | Select-Object -Last 1
    $nilaiAuth = if ($baris) { $baris.Matches[0].Groups[1].Value } else { '' }
} else { $nilaiAuth = '' }
$authAktif = @('1', 'true', 'ya', 'yes') -contains $nilaiAuth.Trim().ToLower()

# Nilai SECRET_KEY tidak pernah dicetak; hanya dicek ada atau tidak. Hanya wajib bila login aktif.
if ($authAktif -and (-not (Test-Path $envFile) -or -not (Select-String -Path $envFile -Pattern '^\s*SECRET_KEY\s*=\s*\S{32,}' -Quiet))) {
    Write-Host 'SECRET_KEY (minimal 32 karakter) belum diisi di .env. Buat dengan:' -ForegroundColor Red
    Write-Host '  backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"'
    Write-Host 'lalu tambahkan baris SECRET_KEY=<hasilnya> ke .env'
    exit 1
}
if ($Build -or -not (Test-Path $dist)) {
    Push-Location (Join-Path $root 'frontend')
    try {
        if (-not (Test-Path 'node_modules')) { npm install }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'npm run build gagal' }
    }
    finally { Pop-Location }
}

$env:APP_MODE = 'produksi'
Push-Location (Join-Path $root 'backend')
try {
    if ($authAktif) {
        $akun = & $python -m app.akun daftar
        if ($akun -match 'Belum ada akun') {
            Write-Host 'Belum ada akun login. Buat dulu (sandi ditanyakan, tidak tampil):' -ForegroundColor Yellow
            Write-Host '  cd backend; .\.venv\Scripts\python.exe -m app.akun tambah <username>'
        }
    } else {
        Write-Host 'PERINGATAN: login tidak aktif (AUTH_AKTIF=false). Aplikasi hanya bisa dibuka dari laptop ini' -ForegroundColor Yellow
        Write-Host '(http://127.0.0.1). Akses lewat Cloudflare Tunnel/jaringan ditolak (403).' -ForegroundColor Yellow
        Write-Host 'Untuk dibuka dari luar: isi AUTH_AKTIF=true dan SECRET_KEY di .env, lalu buat akun (DEPLOY.md).' -ForegroundColor Yellow
    }
    Write-Host ''
    Write-Host "Aplikasi (mode produksi): http://${Alamat}:${Port}" -ForegroundColor Green
    Write-Host 'Tekan Ctrl+C untuk berhenti.'
    & $python -m uvicorn app.main:app --host $Alamat --port $Port
}
finally { Pop-Location }
