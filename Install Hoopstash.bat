@echo off
cd /d "%~dp0"
if not exist app\install.py (
  echo First unzip the download: right-click the ZIP, choose Extract All, then open the new folder.
  pause
  exit /b
)
where py >nul 2>nul
if %errorlevel%==0 (py -3 app\install.py) else (python app\install.py)
if errorlevel 1 (
  echo.
  echo If Python is missing, get it from https://www.python.org/downloads/, install it, then run this again.
)
pause
