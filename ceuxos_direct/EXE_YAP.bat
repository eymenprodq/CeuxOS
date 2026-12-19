@echo off
pip install -q pyinstaller
pyinstaller --onefile --noconsole --icon=ceuxos.ico --name CeuxOS_Setup ceuxos_app.py
echo.
echo [HAZIR] dist\CeuxOS_Setup.exe olusturuldu!
pause
