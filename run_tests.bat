@echo off
chcp 65001 > nul
echo ========================================================
echo       EBells26 - Suite di Test Automatici
echo ========================================================
echo.

where py >nul 2>nul
if %ERRORLEVEL% equ 0 (
    py -m pytest
    goto fine
)

where python >nul 2>nul
if %ERRORLEVEL% equ 0 (
    python -m pytest
    goto fine
)

echo [ERRORE] Python non trovato nel PATH di sistema.
echo Percorso consigliato: %LOCALAPPDATA%\Programs\Python\Python313\python.exe
"%LOCALAPPDATA%\Programs\Python\Python313\python.exe" -m pytest

:fine
echo.
pause
