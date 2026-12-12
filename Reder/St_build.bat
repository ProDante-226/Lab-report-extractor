@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"
set "SCRIPT_FILE=ST200_Reader.py"
set "EXE_NAME=ST200_Reader"

echo ==================================================
echo   بناء برنامج Sensa Core ST-200 Reader
echo ==================================================

if not exist "%VENV_PY%" (
    echo [X] لم يتم العثور على البيئة الافتراضية في: %VENV_PY%
    echo     تأكد من وجود مجلد .venv بجانب هذا الملف.
    pause
    exit /b 1
)

if not exist "%SCRIPT_FILE%" (
    echo [X] لم يتم العثور على ملف الكود: %SCRIPT_FILE%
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
echo [*] جاري بناء %EXE_NAME%.exe من %SCRIPT_FILE% ...
"%VENV_PY%" -m PyInstaller --onefile --console --clean --name "%EXE_NAME%" "%SCRIPT_FILE%"
if errorlevel 1 (
    echo [X] حدث خطأ أثناء بناء %EXE_NAME%.exe.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo [+] تم بناء البرنامج بنجاح!
echo [+] مسار الملف: %~dp0dist\%EXE_NAME%.exe
echo ==================================================
pause