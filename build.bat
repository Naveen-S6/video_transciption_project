@echo off
echo Building Video to English SRT Transcriber...
pyinstaller --onefile --windowed --name "VideoToSRT" --icon=NONE app.py
echo.
echo Done! Your exe is at: dist\VideoToSRT.exe
pause
