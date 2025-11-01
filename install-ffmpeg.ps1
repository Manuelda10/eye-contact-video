# Instala FFmpeg/FFprobe en Windows: winget -> choco; verifica PATH

function Test-Command { param($Name) try { Get-Command $Name -ErrorAction Stop | Out-Null; $true } catch { $false } }
function Ensure-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $p  = New-Object Security.Principal.WindowsPrincipal($id)
  if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Este script debe ejecutarse como Administrador." -ForegroundColor Yellow
    exit 1
  }
}
function Append-PathIfMissing {
  param([string]$Dir)
  if (-not (Test-Path $Dir)) { return }
  $cur = [Environment]::GetEnvironmentVariable("Path","Machine")
  if ($cur -notlike "*$Dir*") {
    [Environment]::SetEnvironmentVariable("Path", "$cur;$Dir", "Machine")
    Write-Host "Agregado a PATH del sistema: $Dir"
  }
}
function Verify-FFmpeg {
  if (Test-Command ffmpeg -and Test-Command ffprobe) {
    Write-Host "`nFFmpeg y FFprobe están instalados correctamente:" -ForegroundColor Green
    ffmpeg -version | Select-Object -First 1
    ffprobe -version | Select-Object -First 1
    Write-Host "`nCierra y reabre terminal/PyCharm si no los reconoce de inmediato." -ForegroundColor Cyan
    return $true
  }
  return $false
}

Ensure-Admin

Write-Host "Comprobando si FFmpeg ya está instalado..."
if (Verify-FFmpeg) { exit 0 }

# ---- Opción A: winget (prioridad) ----
if (Test-Command winget) {
  Write-Host "`nIntentando instalar con winget (ffmpeg)..." -ForegroundColor Cyan
  try {
    winget install ffmpeg --accept-source-agreements --accept-package-agreements --silent
  } catch { }

  if (-not (Verify-FFmpeg)) {
    Write-Host "Intentando identificadores explícitos (FFmpeg.FFmpeg)..." -ForegroundColor Cyan
    try {
      winget install --id FFmpeg.FFmpeg -e --accept-source-agreements --accept-package-agreements --silent
    } catch { }
  }

  if (-not (Verify-FFmpeg)) {
    Write-Host "Intentando build alternativo (Gyan.FFmpeg)..." -ForegroundColor Cyan
    try {
      winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements --silent
    } catch { }
  }

  if (Verify-FFmpeg) { exit 0 }
} else {
  Write-Host "winget no disponible." -ForegroundColor Yellow
}

# ---- Opción B: Chocolatey ----
if (-not (Test-Command choco)) {
  Write-Host "`nInstalando Chocolatey..." -ForegroundColor Cyan
  Set-ExecutionPolicy Bypass -Scope Process -Force
  [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072
  Invoke-Expression ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))
  refreshenv 2>$null
}
if (Test-Command choco) {
  Write-Host "Instalando FFmpeg con Chocolatey..." -ForegroundColor Cyan
  choco install ffmpeg -y
  Append-PathIfMissing "C:\ProgramData\chocolatey\bin"
  Append-PathIfMissing "C:\Program Files\FFmpeg\bin"
  if (Verify-FFmpeg) { exit 0 }
}

# ---- Fallback manual ----
Write-Host "`nNo se pudo instalar automáticamente." -ForegroundColor Red
Write-Host "Instala un build estático de FFmpeg para Windows y añade \bin al PATH." -ForegroundColor Yellow
exit 1
