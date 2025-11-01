@echo off
:: Eleva a Admin y ejecuta el instalador PowerShell.

net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Solicitando privilegios de administrador...
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-ffmpeg.ps1"
pause
