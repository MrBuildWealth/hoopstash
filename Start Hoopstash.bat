@echo off
cd /d "%~dp0"
if not exist app\start.py (
  echo First unzip the download: right-click the ZIP, choose Extract All, then open the new folder.
  pause
  exit /b
)
where py >nul 2>nul
if %errorlevel%==0 (py -3 app\start.py) else (python app\start.py)
if errorlevel 1 (
  echo.
  echo Hoopstash needs Python 3. Get it from https://www.python.org/downloads/, install it, then run this again.
  pause
)
