@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 app\start.py) else (python app\start.py)
if errorlevel 1 (
  echo.
  echo Hoopstash needs Python 3. Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
)
