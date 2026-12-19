@echo off
title CeuxOS EXE Olusturucu
echo PyInstaller kuruluyor ve CeuxOS_Flasher.exe derleniyor...
pip install pyinstaller
pyinstaller --onefile --noconsole --name CeuxOS_Flasher ceuxos_gui.py
echo.
echo [TAMAMLANDI] dist klasoru icinde CeuxOS_Flasher.exe hazir!
pause
