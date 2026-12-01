@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Najpierw uruchom Przygotuj.cmd.
    exit /b 1
)
".venv\Scripts\python.exe" -B -m backend.main.run %*
exit /b %errorlevel%
