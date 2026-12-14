@echo off
setlocal
cd /d "%~dp0"

rem Keep packages from other environments (PyTorch etc.) out of the build
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"

set "VENV=.venv_build"
set "PY=%VENV%\Scripts\python.exe"

if exist "%VENV%" rmdir /s /q "%VENV%"

rem Use the project .venv python first, then the py launcher, then PATH
if exist ".venv\Scripts\python.exe" ".venv\Scripts\python.exe" -m venv "%VENV%"
if not exist "%PY%" py -3.12 -m venv "%VENV%" 2>nul
if not exist "%PY%" python -m venv "%VENV%"
if not exist "%PY%" goto :error

"%PY%" -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,12) else 1)"
if errorlevel 1 (
    echo Python 3.12 is required.
    goto :error
)

"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto :error
"%PY%" -m pip install customtkinter python-barcode pillow arabic-reshaper python-bidi pywin32 pyinstaller
if errorlevel 1 goto :error

"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name PatientBarcode ^
    --collect-all customtkinter ^
    --collect-data arabic_reshaper ^
    --collect-data barcode ^
    --hidden-import PIL._tkinter_finder ^
    --exclude-module torch ^
    --exclude-module torchvision ^
    --exclude-module torchaudio ^
    --exclude-module numpy ^
    barcode_2.py
if errorlevel 1 goto :error

echo.
echo Done: dist\PatientBarcode.exe
pause
exit /b 0

:error
echo.
echo Build failed.
pause
exit /b 1