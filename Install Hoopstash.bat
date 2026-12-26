@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 app\install.py) else (python app\install.py)
if errorlevel 1 (
  echo.
  echo If Python is missing, get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
)
pause
