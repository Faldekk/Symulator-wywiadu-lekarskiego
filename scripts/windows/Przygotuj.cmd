@echo off
setlocal
cd /d "%~dp0..\.."
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
if not exist ".env" copy ".env.example" ".env" >nul
echo Przygotowano srodowisko. Uruchom Ollame i plik scripts\windows\Uruchom czat.cmd.
exit /b 0
:error
echo Nie udalo sie przygotowac srodowiska. Sprawdz instalacje Python 3.12 i komunikat powyzej.
exit /b 1
