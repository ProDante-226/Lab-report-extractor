@echo off
setlocal
cd /d "%~dp0"

rem ---------- checks ----------
if not exist app.py (
  echo [ERROR] app.py not found next to build.bat
  pause & exit /b 1
)
if not exist icon.ico (
  echo [ERROR] icon.ico not found next to build.bat
  pause & exit /b 1
)

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo [ERROR] .venv\Scripts\python.exe not found. Create the venv and install the requirements first.
  pause & exit /b 1
)

rem ---------- PyInstaller must live INSIDE .venv (so the build uses the venv packages) ----------
"%PY%" -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
  echo PyInstaller is missing in .venv - installing it now...
  "%PY%" -m pip install pyinstaller
  "%PY%" -m PyInstaller --version >nul 2>nul
  if errorlevel 1 (
    echo [ERROR] Could not install PyInstaller into .venv. Run manually:
    echo         .venv\Scripts\python.exe -m pip install pyinstaller
    pause & exit /b 1
  )
)

rem ---------- keep user data from the previous build (dist is deleted below) ----------
set "KEEP=%TEMP%\labreport_keep"
rmdir /s /q "%KEEP%" 2>nul
mkdir "%KEEP%"
if exist dist\LabReport\templates_config.json copy /y dist\LabReport\templates_config.json "%KEEP%\" >nul
if exist dist\LabReport\lab_results.db copy /y dist\LabReport\lab_results.db "%KEEP%\" >nul
if exist dist\LabReport\easyocr_models xcopy /e /i /y /q dist\LabReport\easyocr_models "%KEEP%\easyocr_models" >nul

rmdir /s /q build dist 2>nul

rem ---------- build ----------
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name LabReport ^
  --icon icon.ico --add-data "icon.ico;." ^
  --collect-all torch --collect-all torchvision ^
  --collect-all customtkinter --collect-all easyocr ^
  --collect-all arabic_reshaper --collect-all bidi ^
  --collect-all cv2 --collect-all fitz ^
  --hidden-import win32timezone --hidden-import win32api --hidden-import win32print ^
  app.py
if errorlevel 1 (
  echo [ERROR] Build failed.
  pause & exit /b 1
)

rem ---------- restore / copy the files the program reads next to LabReport.exe ----------
if exist "%KEEP%\templates_config.json" copy /y "%KEEP%\templates_config.json" dist\LabReport\ >nul
if exist "%KEEP%\lab_results.db" copy /y "%KEEP%\lab_results.db" dist\LabReport\ >nul
if exist "%KEEP%\easyocr_models" xcopy /e /i /y /q "%KEEP%\easyocr_models" dist\LabReport\easyocr_models >nul

rem EasyOCR models (offline use): project folder first, then the default EasyOCR cache
if not exist dist\LabReport\easyocr_models if exist easyocr_models xcopy /e /i /y /q easyocr_models dist\LabReport\easyocr_models >nul
if not exist dist\LabReport\easyocr_models if exist "%USERPROFILE%\.EasyOCR\model" xcopy /e /i /y /q "%USERPROFILE%\.EasyOCR\model" dist\LabReport\easyocr_models >nul

rem optional files
if exist templates_config.json if not exist dist\LabReport\templates_config.json copy /y templates_config.json dist\LabReport\ >nul
if exist PORTABLE_README.txt copy /y PORTABLE_README.txt dist\LabReport\README-PORTABLE.txt >nul
if exist logo.png copy /y logo.png dist\LabReport\ >nul
if exist fonts xcopy /e /i /y /q fonts dist\LabReport\fonts >nul

if not exist dist\LabReport\easyocr_models echo [NOTE] OCR models not bundled: the first run needs internet to download them.

rem ---------- portable ZIP package (ready to install/copy anywhere) ----------
set "ZIP=LabReport-Portable.zip"
if exist "%ZIP%" del /q "%ZIP%" >nul 2>nul

set "ZIP_OK="
where tar >nul 2>nul
if not errorlevel 1 (
  tar -a -c -f "%ZIP%" -C dist LabReport >nul 2>nul
  if exist "%ZIP%" set "ZIP_OK=1"
)
if not defined ZIP_OK (
  if exist "%ZIP%" del /q "%ZIP%" >nul 2>nul
  echo Creating the portable ZIP with PowerShell, please wait...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\LabReport' -DestinationPath '%ZIP%' -Force"
  if exist "%ZIP%" set "ZIP_OK=1"
)

echo.
if defined ZIP_OK (
  echo Portable package created:
  echo   %CD%\%ZIP%
  echo Extract it anywhere writable, then run LabReport.exe inside the LabReport folder.
) else (
  echo [WARN] Could not create the portable ZIP automatically.
  echo        You can ZIP the folder dist\LabReport manually.
)
echo EXE folder: dist\LabReport\LabReport.exe
pause
