@echo off
cd /d "%~dp0"
title SC50 Webcam 1080P (close window to stop)
python "%~dp0sc50_webcam.py" --res 1080p %*
echo.
echo SC50 webcam stopped.
pause
