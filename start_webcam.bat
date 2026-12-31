@echo off
cd /d "%~dp0"
title SC50 Webcam 3K (close window to stop)
python "%~dp0sc50_webcam.py" --res 3k %*
echo.
echo SC50 webcam stopped.
pause
