@echo off
call .venv\Scripts\activate
rmdir /s /q build dist 2>nul
pyinstaller --noconfirm --clean --onedir --windowed --name LabReport ^
  --icon icon.ico --add-data "icon.ico;." ^
  --collect-all torch --collect-all torchvision ^
  --collect-all customtkinter --collect-all easyocr ^
  --collect-all arabic_reshaper --collect-all bidi ^
  --collect-all cv2 --collect-all fitz ^
  --hidden-import win32timezone ^
  app.py
pause
