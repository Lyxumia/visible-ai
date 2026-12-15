#requires -Version 5.1
<#
.SYNOPSIS
    Visible AI (Mateo) - Backup zurueckspielen.

.DESCRIPTION
    Spielt ein mit Backup.ps1 erzeugtes ZIP-Backup zurueck:
      - erstellt optional vorher eine Sicherung des aktuellen Stands (Backup.ps1)
      - stoppt den Dienst VisibleAI
      - ersetzt data\config.json, data\secrets.json, data\certs\ und data\visible.db
        (entfernt dabei alte visible.db-wal / visible.db-shm Dateien)
      - startet den Dienst und wartet auf https://127.0.0.1:<Port>/api/health
    Andere Daten (z.B. data\media, data\logs, data\tmp) bleiben unangetastet.

.PARAMETER BackupPath
    Pfad zur Backup-Datei visible-ai-YYYYMMDD-HHMMSS.zip (z.B. aus C:\ProgramData\VisibleAI\Backups).

.PARAMETER Force
    Keine Rueckfrage; sicher fuer Skriptaufrufe.

.PARAMETER SkipSafetyBackup
    Ueberspringt die zusaetzliche Sicherung des aktuellen Stands vor dem Zurueckspielen.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Restore-Backup.ps1" -BackupPath "C:\ProgramData\VisibleAI\Backups\visible-ai-20261214-033000.zip" -Force

.EXIT CODES
    0 Erfolg / abgebrochen
    1 Fehler
    2 UAC abgebrochen
    16 Wiederherstellung kopiert, aber Health-Check nach Neustart fehlgeschlagen
#>
[CmdletBinding()]
param(
    [string]$BackupPath = "",
    [switch]$Force,
    [switch]$SkipSafetyBackup,
    [string]$InstallDir = "C:\Program Files\VisibleAI"
)

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

function Test-IsAdministrator {
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($identity)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch { return $false }
}

if (-not (Test-IsAdministrator)) {
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ('"' + $PSCommandPath + '"'))
    foreach ($key in $PSBoundParameters.Keys) {
        $value = $PSBoundParameters[$key]
        if ($value -is [switch]) {
            if ($value.IsPresent) { $argList += ("-" + $key) }
        } else {
            $argList += ("-" + $key)
            $argList += ('"' + ([string]$value -replace '"', '\"') + '"')
        }
    }
    Write-Host "Administratorrechte erforderlich - bitte den UAC-Dialog bestaetigen ..."
    try {
        $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
        $elevated = Start-Process -FilePath $psExe -Verb RunAs -ArgumentList ($argList -join " ") -Wait -PassThru
        $childCode = [int]$elevated.ExitCode
        exit $childCode
    } catch {
        Write-Host ("Elevation abgebrochen oder nicht moeglich: " + $_.Exception.Message)
        exit 2
    }
}

$InstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
$Cfg = @{
    ServiceName = "VisibleAI"
    InstallDir = $InstallDir
    DataDir = (Join-Path $InstallDir "data")
    LogDir = "C:\ProgramData\VisibleAI\Logs"
    Port = 8443
    VenvPython = (Join-Path $InstallDir ".venv\Scripts\python.exe")
}
$cfgPath = Join-Path $InstallDir "deploy-config.json"
if (Test-Path -LiteralPath $cfgPath) {
    try {
        $loaded = Get-Content -LiteralPath $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($prop in $loaded.PSObject.Properties) {
            if ($null -ne $prop.Value -and ([string]$prop.Value) -ne "") { $Cfg[$prop.Name] = $prop.Value }
        }
    } catch { }
}

$ServiceName = [string]$Cfg.ServiceName
$DataDir = [string]$Cfg.DataDir
$LogDir = [string]$Cfg.LogDir
$Port = [int]$Cfg.Port
if (-not (Test-Path -LiteralPath $LogDir)) { try { New-Item -ItemType Directory -Force -Path $LogDir | Out-Null } catch { } }
$RestoreLog = Join-Path $LogDir "Restore.log"

function Write-RLog {
    param([string]$Message, [string]$Level = "INFO")
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
    Write-Host $line
    try { Add-Content -LiteralPath $RestoreLog -Value $line -Encoding UTF8 } catch { }
}

function Test-HealthUrl {
    param([string]$Url)
    $curl = Join-Path $env:SystemRoot "System32\curl.exe"
    if (-not (Test-Path -LiteralPath $curl)) { return $false }
    try {
        $raw = & $curl -k -s -o NUL -w "%{http_code}" --max-time 6 $Url 2>$null
        $code = ""
        if ($raw) { $code = [string]($raw | Select-Object -First 1) }
        return ($code.Trim() -eq "200")
    } catch { return $false }
}

$extractDir = $null
$exitCode = 0

try {
    if (-not $BackupPath) {
        Write-RLog "Kein -BackupPath angegeben. Beispiel: -BackupPath `"C:\ProgramData\VisibleAI\Backups\visible-ai-YYYYMMDD-HHMMSS.zip`"" "ERROR"
        exit 1
    }
    if (-not (Test-Path -LiteralPath $BackupPath)) {
        Write-RLog "Backup-Datei nicht gefunden: $BackupPath" "ERROR"
        exit 1
    }
    $BackupPath = (Get-Item -LiteralPath $BackupPath).FullName

    if (-not $Force) {
        Write-Host "ACHTUNG: Beim Zurueckspielen werden config.json, secrets.json, certs und visible.db"
        Write-Host "in '$DataDir' durch den Stand aus '$BackupPath' ersetzt. Der Dienst wird kurz gestoppt."
        $answer = Read-Host "Wirklich fortfahren? (ja/nein)"
        if ($answer -notmatch "^(j|ja|y|yes)$") {
            Write-Host "Abgebrochen - nichts geaendert."
            exit 0
        }
    }

    Write-RLog "======================================================================"
    Write-RLog "Restore gestartet: $BackupPath -> $DataDir"

    # 1. Sicherung des aktuellen Stands (vor dem Stoppen, SQLite-Backup-API ist online sicher)
    if (-not $SkipSafetyBackup) {
        $backupScript = Join-Path $PSScriptRoot "Backup.ps1"
        if (Test-Path -LiteralPath $backupScript) {
            Write-RLog "Erstelle Sicherheitsbackup des aktuellen Stands ..."
            $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
            & $psExe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $backupScript 2>&1 | ForEach-Object { Write-Host $_ }
            if ($LASTEXITCODE -ne 0) { Write-RLog "Sicherheitsbackup meldete Exitcode $LASTEXITCODE - fahre trotzdem fort." "WARN" }
        } else {
            Write-RLog "Backup.ps1 nicht gefunden - Sicherheitsbackup uebersprungen." "WARN"
        }
    }

    # 2. ZIP entpacken
    $extractDir = Join-Path $env:TEMP ("visible-ai-restore-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $extractDir -ErrorAction Stop | Out-Null
    try {
        Expand-Archive -LiteralPath $BackupPath -DestinationPath $extractDir -Force -ErrorAction Stop
    } catch {
        throw "Backup-Datei konnte nicht entpackt werden: " + $_.Exception.Message
    }
    $hasKnown = $false
    foreach ($probe in @("config.json", "secrets.json", "visible.db", "certs")) {
        if (Test-Path -LiteralPath (Join-Path $extractDir $probe)) { $hasKnown = $true; break }
    }
    if (-not $hasKnown) { throw "Die Datei enthaelt keine bekannten Visible-AI-Backup-Dateien (config.json, secrets.json, visible.db, certs)." }

    # 3. Dienst stoppen
    $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($svc) {
        Write-RLog "Stoppe Dienst $ServiceName ..."
        try {
            if ($svc.Status -ne "Stopped") {
                Stop-Service -Name $ServiceName -Force -ErrorAction Stop
                $svc.WaitForStatus("Stopped", [TimeSpan]::FromSeconds(30))
            }
            Write-RLog "Dienst gestoppt."
        } catch {
            throw "Dienst $ServiceName konnte nicht gestoppt werden: " + $_.Exception.Message
        }
    } else {
        Write-RLog "Dienst $ServiceName nicht gefunden - Dateien werden trotzdem wiederhergestellt." "WARN"
    }

    # 4. Dateien wiederherstellen
    if (-not (Test-Path -LiteralPath $DataDir)) { New-Item -ItemType Directory -Force -Path $DataDir -ErrorAction Stop | Out-Null }
    foreach ($fileName in @("config.json", "secrets.json")) {
        $srcFile = Join-Path $extractDir $fileName
        if (Test-Path -LiteralPath $srcFile) {
            Copy-Item -LiteralPath $srcFile -Destination (Join-Path $DataDir $fileName) -Force -ErrorAction Stop
            Write-RLog "Wiederhergestellt: $fileName"
        } else {
            Write-RLog "Im Backup nicht enthalten (unveraendert): $fileName" "WARN"
        }
    }
    $srcCerts = Join-Path $extractDir "certs"
    if (Test-Path -LiteralPath $srcCerts) {
        $dstCerts = Join-Path $DataDir "certs"
        if (Test-Path -LiteralPath $dstCerts) { Remove-Item -LiteralPath $dstCerts -Recurse -Force -ErrorAction Stop }
        Copy-Item -LiteralPath $srcCerts -Destination $dstCerts -Recurse -Force -ErrorAction Stop
        Write-RLog "Wiederhergestellt: certs\ (CA + Serverzertifikat)"
    } else {
        Write-RLog "Im Backup nicht enthalten (unveraendert): certs\" "WARN"
    }
    $srcDb = Join-Path $extractDir "visible.db"
    if (Test-Path -LiteralPath $srcDb) {
        $dstDb = Join-Path $DataDir "visible.db"
        foreach ($suffix in @("-wal", "-shm")) {
            $stale = $dstDb + $suffix
            if (Test-Path -LiteralPath $stale) { Remove-Item -LiteralPath $stale -Force -ErrorAction Stop; Write-RLog "Alte Journaldatei entfernt: visible.db$suffix" }
        }
        Copy-Item -LiteralPath $srcDb -Destination $dstDb -Force -ErrorAction Stop
        # Fallback-Backups enthalten zusaetzlich -wal/-shm; diese mit uebernehmen, falls vorhanden
        foreach ($suffix in @("-wal", "-shm")) {
            $srcExtra = $srcDb + $suffix
            if (Test-Path -LiteralPath $srcExtra) {
                Copy-Item -LiteralPath $srcExtra -Destination ($dstDb + $suffix) -Force -ErrorAction Stop
                Write-RLog "Wiederhergestellt: visible.db$suffix"
            }
        }
        Write-RLog "Wiederhergestellt: visible.db (alte -wal/-shm Dateien entfernt)"
    } else {
        Write-RLog "Im Backup nicht enthalten (unveraendert): visible.db" "WARN"
    }

    # 5. Dienst starten und Health pruefen
    if ($svc) {
        Write-RLog "Starte Dienst $ServiceName ..."
        try { Start-Service -Name $ServiceName -ErrorAction Stop } catch { Write-RLog ("Start-Service: " + $_.Exception.Message) "WARN" }
        $healthUrl = "https://127.0.0.1:$Port/api/health"
        $healthy = $false
        $deadline = (Get-Date).AddSeconds(150)
        while ((Get-Date) -lt $deadline) {
            if (Test-HealthUrl -Url $healthUrl) { $healthy = $true; break }
            Start-Sleep -Seconds 3
        }
        if ($healthy) {
            Write-RLog "Restore erfolgreich - Health-Check OK ($healthUrl)."
            $exitCode = 0
        } else {
            Write-RLog "Dateien wiederhergestellt, aber Health-Check unter $healthUrl war nicht erfolgreich. Bitte Logs unter $LogDir pruefen." "ERROR"
            $exitCode = 16
        }
    } else {
        Write-RLog "Dateien wiederhergestellt. Dienst war nicht installiert - bitte Install-VisibleAI.ps1 ausfuehren." "WARN"
        $exitCode = 0
    }
} catch {
    Write-RLog ("Restore FEHLGESCHLAGEN: " + $_.Exception.Message) "ERROR"
    $exitCode = 1
} finally {
    if ($extractDir -and (Test-Path -LiteralPath $extractDir)) {
        try { Remove-Item -LiteralPath $extractDir -Recurse -Force -ErrorAction SilentlyContinue } catch { }
    }
}

exit $exitCode
