@echo off
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
  start "" pyw -3 "%~dp0app.py"
) else (
  start "" pythonw "%~dp0app.py"
)
