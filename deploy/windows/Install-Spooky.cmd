@echo off
setlocal EnableExtensions
title Visible AI (Mateo) - Installation auf Spooky-PC
rem ---------------------------------------------------------------------------
rem  Install-Spooky.cmd
rem  Start vom Seagate-Share:  \\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows
rem
rem  Ablauf:
rem   1. Das Paket wird vom Share in den lokalen Ordner %LOCALAPPDATA%\VisibleAI\Staging
rem      kopiert (robocopy). Dadurch funktioniert die Installation auch dann, wenn der
rem      erhoehte Admin-Prozess keinen Zugriff auf den SMB-Share hat.
rem   2. Install-VisibleAI.ps1 wird aus dem lokalen Staging gestartet und fordert
rem      selbst Administratorrechte an (UAC-Dialog bestaetigen).
rem   3. Exitcode wird angezeigt; Fenster bleibt offen.
rem ---------------------------------------------------------------------------

set "PKG=%~dp0..\.."
for %%I in ("%PKG%") do set "PKG=%%~fI"
set "STAGE=%LOCALAPPDATA%\VisibleAI\Staging"
set "STAGE_PS1=%STAGE%\deploy\windows\Install-VisibleAI.ps1"

echo ======================================================================
echo  Visible AI (Mateo) - Installation auf dem Spooky-PC
echo ======================================================================
echo  Paketquelle: %PKG%
echo  Lokales Staging: %STAGE%
echo.
if not exist "%PKG%\app\main.py" (
    echo FEHLER: Im Paketordner fehlt app\main.py.
    echo Bitte den Ordner komplett vom Share kopieren oder neu stagen.
    echo.
    pause
    exit /b 4
)
if not exist "%STAGE%" mkdir "%STAGE%" >nul 2>&1

echo [1/2] Kopiere Paket lokal (ohne .venv, data, tmp, talkinghead-src) ...
robocopy "%PKG%" "%STAGE%" /MIR /R:2 /W:3 /NP /NFL /NDL /NJH /NJS /XD ".venv" "data" "tmp" "__pycache__" ".git" "talkinghead-src" /XF "*.pyc" ".DS_Store" "Thumbs.db" >nul
set "RC_COPY=%ERRORLEVEL%"
if %RC_COPY% GEQ 8 (
    echo FEHLER: Kopieren vom Share fehlgeschlagen ^(robocopy Exitcode %RC_COPY%^).
    echo Bitte den Ordner SpookyPC manuell z.B. nach C:\Temp\SpookyPC kopieren
    echo und dort deploy\windows\Install.cmd starten.
    echo.
    pause
    exit /b 4
)
if not exist "%STAGE_PS1%" (
    echo FEHLER: Install-VisibleAI.ps1 fehlt im lokalen Staging: %STAGE_PS1%
    echo.
    pause
    exit /b 4
)

echo [2/2] Starte Installer (Administratorrechte werden angefordert) ...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%STAGE_PS1%" -Source "%STAGE%"
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
    echo Installation erfolgreich abgeschlossen ^(Exitcode 0^).
    echo Admin-Konsole: https://127.0.0.1:8443/admin
    echo Log: C:\ProgramData\VisibleAI\Logs\Install.log
) else (
    echo Installation mit Fehler beendet ^(Exitcode %RC%^).
    echo Details stehen in C:\ProgramData\VisibleAI\Logs\Install.log
)
echo.
pause
exit /b %RC%
