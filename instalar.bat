@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar.ps1" -Instalar
if errorlevel 1 (
  echo.
  echo A instalacao falhou. Confira a mensagem acima.
  pause
  exit /b 1
)
echo.
echo Instalacao concluida. Abra Iniciar.bat para usar a janela propria (WebView2).
pause
