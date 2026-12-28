$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ModelDir = Join-Path $env:USERPROFILE ".akal-models"
if (-not (Test-Path $ModelDir)) {
    New-Item -ItemType Directory -Path $ModelDir | Out-Null
}

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "   Akal Starter - Installer Ollama Lokal" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Pilih model yang ingin dijalankan:"
Write-Host "  1) Akal-1B          (~768 MB) [Direkomendasikan untuk Laptop/PC]"
Write-Host "  2) Akal-Nano-270M   (~240 MB) [Super ringan untuk RAM 2-4 GB]"
Write-Host "  3) Akal-Islamic-1B  (~768 MB) [Tanya-jawab dasar keislaman]"
Write-Host ""

$Choice = Read-Host "Masukkan pilihan [1/2/3] (default 1)"
if ([string]::IsNullOrWhiteSpace($Choice)) { $Choice = "1" }

switch ($Choice) {
    "1" {
        $ModelName = "akal-1b"
        $FileName = "akal-1b-v3-q4_k_m.gguf"
        $HfUrl = "https://huggingface.co/akal-lm/Akal-1B-GGUF/resolve/main/$FileName"
        $ModelfileSrc = Join-Path $ScriptDir "ollama\Modelfile.akal-1b"
    }
    "2" {
        $ModelName = "akal-nano"
        $FileName = "akal-nano-270m-q4_k_m.gguf"
        $HfUrl = "https://huggingface.co/akal-lm/Akal-Nano-270M-GGUF/resolve/main/$FileName"
        $ModelfileSrc = Join-Path $ScriptDir "ollama\Modelfile.akal-nano"
    }
    "3" {
        $ModelName = "akal-islamic"
        $FileName = "akal-islamic-1b-q4_k_m.gguf"
        $HfUrl = "https://huggingface.co/akal-lm/Akal-Islamic-1B/resolve/main/$FileName"
        $ModelfileSrc = Join-Path $ScriptDir "ollama\Modelfile.akal-islamic"
    }
    default {
        Write-Host "[ERROR] Pilihan tidak valid." -ForegroundColor Red
        exit 1
    }
}

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "[INFO] Ollama belum terpasang di Windows Anda." -ForegroundColor Yellow
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $Confirm = Read-Host "Pasang Ollama otomatis via winget? [Y/n]"
        if ([string]::IsNullOrWhiteSpace($Confirm) -or $Confirm -match "^[Yy]$") {
            winget install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements
            $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
        } else {
            Write-Host "Silakan unduh Ollama di https://ollama.com/download lalu jalankan ulang skrip ini."
            exit 1
        }
    } else {
        Write-Host "Silakan unduh & pasang Ollama di https://ollama.com/download lalu jalankan ulang skrip ini."
        exit 1
    }
}

$TargetGguf = Join-Path $ModelDir $FileName
if (-not (Test-Path $TargetGguf)) {
    Write-Host ""
    Write-Host "[1/3] Mengunduh model $ModelName ($FileName)..." -ForegroundColor Green
    Write-Host "      Sumber: $HfUrl"
    Invoke-WebRequest -Uri $HfUrl -OutFile $TargetGguf
} else {
    Write-Host "[1/3] File model sudah ada di $TargetGguf, melewati unduhan." -ForegroundColor Green
}

$TmpModelfile = [System.IO.Path]::GetTempFileName()
try {
    $Content = Get-Content $ModelfileSrc -Raw
    $Updated = $Content -replace "(?m)^FROM .*$", "FROM $TargetGguf"
    Set-Content -Path $TmpModelfile -Value $Updated -Encoding UTF8

    Write-Host ""
    Write-Host "[2/3] Mendaftarkan model '$ModelName' ke Ollama..." -ForegroundColor Green
    ollama create $ModelName -f $TmpModelfile
} finally {
    if (Test-Path $TmpModelfile) { Remove-Item $TmpModelfile -Force }
}

Write-Host ""
Write-Host "[3/3] Selesai! Kapan saja ingin chat lagi, ketik: ollama run $ModelName" -ForegroundColor Cyan
Write-Host "      Ketik '/bye' untuk keluar dari chat."
Write-Host ""
ollama run $ModelName
