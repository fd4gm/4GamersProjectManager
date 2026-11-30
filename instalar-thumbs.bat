@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"%LOCALAPPDATA%\4GamersPM\venv\Scripts\python.exe" -m pip install -r requirements-fase0.txt
if errorlevel 1 goto erro
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/modelo-pose.ps1
if errorlevel 1 goto erro
echo Dependencias de thumbnails instaladas.
pause
exit /b 0
:erro
echo Falha na instalacao. Confira a mensagem acima.
pause
exit /b 1
