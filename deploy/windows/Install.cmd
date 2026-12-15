@echo off
setlocal
title Visible AI (Mateo) - Installation
set "PS1=%~dp0Install-VisibleAI.ps1"
if not exist "%PS1%" (
    echo FEHLER: Install-VisibleAI.ps1 wurde nicht im Skriptordner gefunden.
    echo Bitte den Ordner deploy\windows vollstaendig kopieren.
    pause
    exit /b 4
)
echo ======================================================================
echo  Visible AI (Mateo) - Windows-Installation
echo  Das Skript fordert Administratorrechte an (UAC-Dialog bestaetigen).
echo  Protokoll: C:\ProgramData\VisibleAI\Logs\Install.log
echo ======================================================================
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %*
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
    echo Installation erfolgreich abgeschlossen ^(Exitcode 0^).
) else (
    echo Installation mit Fehler beendet ^(Exitcode %RC%^).
    echo Details stehen in C:\ProgramData\VisibleAI\Logs\Install.log
)
echo.
pause
exit /b %RC%
