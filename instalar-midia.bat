@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PM_PYTHON=%LOCALAPPDATA%\4GamersPM\venv\Scripts\python.exe
if not exist "%PM_PYTHON%" (
 echo Execute instalar.bat primeiro.
 pause
 exit /b 1
)
"%PM_PYTHON%" -m pip install -r requirements-midia.txt
if errorlevel 1 goto erro
"%PM_PYTHON%" -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128 --no-deps
if errorlevel 1 goto erro
"%PM_PYTHON%" -c "import torch; assert torch.cuda.is_available(), 'CUDA indisponivel'; print(torch.cuda.get_device_name(0))"
if errorlevel 1 goto erro
echo Ambiente de midia instalado. Modelos exigem acesso do Hugging Face neste PC.
pause
exit /b 0
:erro
echo Instalacao de midia falhou. Confira o erro acima.
pause
exit /b 1
