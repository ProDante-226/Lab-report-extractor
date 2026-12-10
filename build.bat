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
"%PY%" -m py_compile app.py lab_database.py lab_values.py lab_ocr.py tests_library.py
if errorlevel 1 (
  echo [ERROR] Python syntax check failed. Fix the file above and run build.bat again.
  pause & exit /b 1
)

rem ---------- keep user data from the previous build (dist is deleted below) ----------
rem Do NOT clear KEEP: if a previous build was interrupted after deleting dist,
rem KEEP still holds the last good database/config and must survive.
set "KEEP=%TEMP%\labreport_keep"
if not exist "%KEEP%" mkdir "%KEEP%"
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
  --hidden-import tests_library ^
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

rem ---------- config: keep the newest file (project root vs previous build) ----------
rem xcopy /d copies only when the project config is newer, so an older config
rem restored from the previous build cannot roll back db_path or the new templates.
if exist templates_config.json xcopy /d /y /q templates_config.json dist\LabReport\ >nul

rem the packaged config must always keep the shared-db path (never ship it empty)
if exist build_sync_config.py (
  "%PY%" build_sync_config.py
  if errorlevel 1 echo [WARN] Could not sync db_path into the packaged config.
)

rem optional files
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

rem ---------- Windows Setup (Inno Setup) ----------
call :build_setup
if errorlevel 1 (
  echo.
  echo [WARN] Windows Setup was not created.
  echo        You can still use the portable ZIP above.
) else (
  echo.
  echo Windows Setup created:
  echo   %CD%\installer\LabReport-Setup.exe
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
if not exist dist\LabReport\LabReport.exe (
  echo [WARN] dist\LabReport\LabReport.exe not found - skipping the Setup file.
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
