@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"
set "READER_SCRIPT=xn_350.py"
set "READER_EXE=XN350_Reader"

echo ==================================================
echo   بناء برنامج Sysmex XN-350 Reader فقط
echo ==================================================

if not exist "%VENV_PY%" (
    echo [X] لم يتم العثور على البيئة الافتراضية في: %VENV_PY%
    echo     تأكد من وجود مجلد .venv بجانب هذا الملف.
    pause
    exit /b 1
)

if not exist "%READER_SCRIPT%" (
    echo [X] لم يتم العثور على ملف القارئ: %READER_SCRIPT%
    pause
    exit /b 1
)

echo [*] التحقق من تثبيت pyserial و pyinstaller...
"%VENV_PY%" -m pip install --quiet pyserial pyinstaller
if errorlevel 1 (
    echo [X] فشل تثبيت المكتبات المطلوبة.
    pause
    exit /b 1
)

echo.
echo [*] جاري بناء %READER_EXE%.exe من %READER_SCRIPT% ...
"%VENV_PY%" -m PyInstaller --onefile --console --clean --name "%READER_EXE%" "%READER_SCRIPT%"
if errorlevel 1 (
    echo [X] حدث خطأ أثناء بناء %READER_EXE%.exe.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo [+] تم بناء البرنامج بنجاح!
echo [+] مسار الملف: %~dp0dist\%READER_EXE%.exe
echo ==================================================
pause