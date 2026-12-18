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
if not exist tests_library.py (
  echo [ERROR] tests_library.py not found next to build.bat
  echo         It contains the test registry and the default templates.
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

rem ---------- Python syntax check (fail early instead of shipping broken code) ----------
"%PY%" -m py_compile app.py lab_database.py lab_values.py lab_ocr.py tests_library.py lab_catalog.py lab_barcode.py lab_barcode_ui.py lab_names.py tests_catalog.py qc_module.py lab_crypto.py qc_extra.py
if errorlevel 1 (
  echo [ERROR] Python syntax check failed. Fix the file above and run build.bat again.
  pause & exit /b 1
)

rem ---------- keep user data from the previous build (dist is deleted below) ----------
rem Do NOT clear KEEP: if a previous build was interrupted after deleting dist,
rem KEEP still holds the last good database/config and must survive.
set "KEEP=%TEMP%\labsync_keep"
if not exist "%KEEP%" mkdir "%KEEP%"
if exist dist\LabSync\templates_config.json copy /y dist\LabSync\templates_config.json "%KEEP%\" >nul
if exist dist\LabSync\lab_results.db copy /y dist\LabSync\lab_results.db "%KEEP%\" >nul
if exist dist\LabSync\barcode_counter.json copy /y dist\LabSync\barcode_counter.json "%KEEP%\" >nul
if exist dist\LabSync\label_settings.json copy /y dist\LabSync\label_settings.json "%KEEP%\" >nul
if exist dist\LabSync\test_usage.json copy /y dist\LabSync\test_usage.json "%KEEP%\" >nul
if exist dist\LabSync\easyocr_models xcopy /e /i /y /q dist\LabSync\easyocr_models "%KEEP%\easyocr_models" >nul

for %%F in (qc.db labsync.key) do if exist dist\LabSync\%%F copy /y dist\LabSync\%%F "%KEEP%\" >nul
rmdir /s /q build dist 2>nul

rem ---------- build ----------
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name LabSync ^
  --icon icon.ico --add-data "icon.ico;." ^
  --collect-all torch --collect-all torchvision ^
  --collect-all customtkinter --collect-all easyocr ^
  --collect-all arabic_reshaper --collect-all bidi ^
  --collect-all cv2 --collect-all fitz --collect-all pymupdf ^
  --exclude-module onnxruntime --exclude-module onnx ^
  --exclude-module matplotlib --exclude-module pandas ^
  --exclude-module IPython --exclude-module notebook ^
  --exclude-module PyQt5 --exclude-module PyQt6 ^
  --exclude-module PySide2 --exclude-module PySide6 ^
  --exclude-module tensorboard --exclude-module tkinter.test ^
  --hidden-import win32timezone --hidden-import win32api --hidden-import win32print ^
  --hidden-import win32ui --hidden-import tests_library ^
  --hidden-import lab_catalog --hidden-import lab_barcode --hidden-import lab_barcode_ui ^
  --collect-all barcode ^
  app.py
if errorlevel 1 (
  echo [ERROR] Build failed.
  pause & exit /b 1
)

rem ---------- restore / copy the files the program reads next to LabSync.exe ----------
if exist "%KEEP%\templates_config.json" copy /y "%KEEP%\templates_config.json" dist\LabSync\ >nul
if exist "%KEEP%\lab_results.db" copy /y "%KEEP%\lab_results.db" dist\LabSync\ >nul
rem عدّاد الباركود وإعدادات الملصق: لا تُفقد عند إعادة البناء حتى لا تتكرر الأكواد
if exist "%KEEP%\barcode_counter.json" copy /y "%KEEP%\barcode_counter.json" dist\LabSync\ >nul
if exist "%KEEP%\label_settings.json" copy /y "%KEEP%\label_settings.json" dist\LabSync\ >nul
if exist "%KEEP%\test_usage.json" copy /y "%KEEP%\test_usage.json" dist\LabSync\ >nul
if not exist dist\LabSync\barcode_counter.json if exist barcode_counter.json copy /y barcode_counter.json dist\LabSync\ >nul
if not exist dist\LabSync\label_settings.json if exist label_settings.json copy /y label_settings.json dist\LabSync\ >nul
if not exist dist\LabSync\test_usage.json if exist test_usage.json copy /y test_usage.json dist\LabSync\ >nul
if exist "%KEEP%\easyocr_models" xcopy /e /i /y /q "%KEEP%\easyocr_models" dist\LabSync\easyocr_models >nul

rem EasyOCR models (offline use): project folder first, then the default EasyOCR cache
if not exist dist\LabSync\easyocr_models if exist easyocr_models xcopy /e /i /y /q easyocr_models dist\LabSync\easyocr_models >nul
if not exist dist\LabSync\easyocr_models if exist "%USERPROFILE%\.EasyOCR\model" xcopy /e /i /y /q "%USERPROFILE%\.EasyOCR\model" dist\LabSync\easyocr_models >nul

rem ---------- config: keep the newest file (project root vs previous build) ----------
rem xcopy /d copies only when the project config is newer, so an older config
rem restored from the previous build cannot roll back db_path or the new templates.
if exist templates_config.json xcopy /d /y /q templates_config.json dist\LabSync\ >nul

rem the packaged config must always keep the shared-db path (never ship it empty)
if exist build_sync_config.py (
  "%PY%" build_sync_config.py
  if errorlevel 1 echo [WARN] Could not sync db_path into the packaged config.
)

for %%F in (qc.db labsync.key) do if exist "%KEEP%\%%F" copy /y "%KEEP%\%%F" dist\LabSync\ >nul
rem optional files
if exist PORTABLE_README.txt copy /y PORTABLE_README.txt dist\LabSync\README-PORTABLE.txt >nul
if exist logo.png copy /y logo.png dist\LabSync\ >nul
if exist fonts xcopy /e /i /y /q fonts dist\LabSync\fonts >nul

if not exist dist\LabSync\easyocr_models echo [NOTE] OCR models not bundled: the first run needs internet to download them.

rem ---------- trim files used only for building, never at runtime (smaller package) ----------
for %%R in ("dist\LabSync\_internal" "dist\LabSync") do (
  if exist "%%~R\pymupdf\layout" rmdir /s /q "%%~R\pymupdf\layout" 2>nul
  if exist "%%~R\pymupdf\mupdf-devel" rmdir /s /q "%%~R\pymupdf\mupdf-devel" 2>nul
  if exist "%%~R\torch\include" rmdir /s /q "%%~R\torch\include" 2>nul
  if exist "%%~R\torch\bin" rmdir /s /q "%%~R\torch\bin" 2>nul
  if exist "%%~R\torch\onnx" rmdir /s /q "%%~R\torch\onnx" 2>nul
  if exist "%%~R\torch\share" rmdir /s /q "%%~R\torch\share" 2>nul
)
del /s /q "dist\LabSync\*.pdb" >nul 2>nul
del /s /q "dist\LabSync\*.lib" >nul 2>nul
del /s /q "dist\LabSync\*.exp" >nul 2>nul

rem ---------- portable ZIP package (ready to install/copy anywhere) ----------
set "ZIP=LabSync-Portable.zip"
if exist "%ZIP%" del /q "%ZIP%" >nul 2>nul

set "ZIP_OK="
where tar >nul 2>nul
if not errorlevel 1 (
  tar -a -c -f "%ZIP%" -C dist LabSync >nul 2>nul
  if exist "%ZIP%" set "ZIP_OK=1"
)
if not defined ZIP_OK (
  if exist "%ZIP%" del /q "%ZIP%" >nul 2>nul
  echo Creating the portable ZIP with PowerShell, please wait...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\LabSync' -DestinationPath '%ZIP%' -Force"
  if exist "%ZIP%" set "ZIP_OK=1"
)

echo.
if defined ZIP_OK (
  echo Portable package created:
  echo   %CD%\%ZIP%
  echo Extract it anywhere writable, then run LabSync.exe inside the LabSync folder.
) else (
  echo [WARN] Could not create the portable ZIP automatically.
  echo        You can ZIP the folder dist\LabSync manually.
)
echo EXE folder: dist\LabSync\LabSync.exe

rem ---------- Windows Setup (Inno Setup) ----------
call :build_setup
if errorlevel 1 (
  echo.
  echo [WARN] Windows Setup was not created.
  echo        You can still use the portable ZIP above.
) else (
  echo.
  echo Windows Setup created:
  echo   %CD%\installer\LabSync-Setup.exe
)

pause
exit /b 0

rem ============================================================
rem  Helpers
rem ============================================================

rem Find ISCC.exe (Inno Setup compiler): env override, common install
rem folders (7/6, current user/all users), then PATH.
:find_iscc
set "ISCC="
if defined INNO_SETUP_ISCC if exist "%INNO_SETUP_ISCC%" set "ISCC=%INNO_SETUP_ISCC%"
if defined ISCC exit /b 0
for %%D in (
  "%LOCALAPPDATA%\Programs\Inno Setup 7"
  "%LOCALAPPDATA%\Programs\Inno Setup 6"
  "%ProgramFiles%\Inno Setup 7"
  "%ProgramFiles%\Inno Setup 6"
  "%ProgramFiles(x86)%\Inno Setup 6"
) do (
  if not defined ISCC if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
)
if defined ISCC exit /b 0
for /f "delims=" %%I in ('where iscc 2^>nul') do (
  if not defined ISCC set "ISCC=%%I"
)
exit /b 0

:build_setup
if not exist installer.iss (
  echo [WARN] installer.iss not found next to build.bat.
  exit /b 1
)
if not exist dist\LabSync\LabSync.exe (
  echo [WARN] dist\LabSync\LabSync.exe not found - skipping the Setup file.
  exit /b 1
)

call :find_iscc
if not defined ISCC (
  echo.
  echo Inno Setup was not found. It is required to create the Windows Setup file.
  choice /c YN /n /m "Download and install Inno Setup 7 now for this user? [Y/N] "
  if errorlevel 2 exit /b 1

  set "INNO_DL=%TEMP%\innosetup-7.1.1-x64.exe"
  if not exist "%INNO_DL%" (
    echo Downloading Inno Setup 7...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe' -OutFile '%INNO_DL%' -UseBasicParsing } catch { exit 1 }"
  )
  if not exist "%INNO_DL%" (
    echo [WARN] Could not download Inno Setup.
    echo        Download it manually from https://jrsoftware.org/isdl.php
    exit /b 1
  )
  echo Installing Inno Setup for the current user...
  "%INNO_DL%" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /CURRENTUSER
  call :find_iscc
)
if not defined ISCC (
  echo [WARN] Inno Setup is still not available.
  echo        Install it from https://jrsoftware.org/isdl.php and run build.bat again.
  exit /b 1
)

if not exist installer mkdir installer
echo.
echo Building Windows Setup with Inno Setup...
"%ISCC%" /Qp installer.iss
if errorlevel 1 exit /b 1
exit /b 0
