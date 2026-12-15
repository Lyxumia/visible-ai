#requires -Version 5.1
<#
.SYNOPSIS
    Visible AI (Mateo) - taegliches Backup (geplante Aufgabe \VisibleAI\Backup, 03:30, SYSTEM).

.DESCRIPTION
    Erstellt ein ZIP-Backup mit:
      - config.json
      - secrets.json
      - certs\ (CA + Serverzertifikat/-schluessel)
      - visible.db (konsistent ueber die SQLite-Backup-API inkl. WAL-Inhalt; Fallback: Dateikopie inkl. -wal/-shm)
      - memory-export.json (optional; Fehler werden toleriert)
    Ziel:  <BackupDir>\visible-ai-YYYYMMDD-HHMMSS.zip   (Standard: C:\ProgramData\VisibleAI\Backups)
           Die lokale Datei wird ueber den langpfad-sicheren Pfad \\?\C:\... geschrieben.
    Zusaetzlich: Kopie nach <Seagate-Laufwerk>:\VISIBLE_AI\Backups, falls ein Laufwerk mit Volume-Label "Seagate"
    (oder ein anderes festes Laufwerk mit vorhandenem VISIBLE_AI-Ordner) existiert. Fehler dort sind nicht kritisch.
    Aufbewahrung: 14 Tage (lokal und auf dem Seagate-Laufwerk).

    Liest die Pfade aus <InstallDir>\deploy-config.json (Fallback: Standardpfade).
#>
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BaseInstallDir = Split-Path -Parent $ScriptDir
$CfgPath = Join-Path $BaseInstallDir "deploy-config.json"

$Cfg = @{
    ServiceName = "VisibleAI"
    InstallDir = $BaseInstallDir
    DataDir = (Join-Path $BaseInstallDir "data")
    LogDir = "C:\ProgramData\VisibleAI\Logs"
    BackupDir = "C:\ProgramData\VisibleAI\Backups"
    Port = 8443
    VenvPython = (Join-Path $BaseInstallDir ".venv\Scripts\python.exe")
}
if (Test-Path -LiteralPath $CfgPath) {
    try {
        $loaded = Get-Content -LiteralPath $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($prop in $loaded.PSObject.Properties) {
            if ($null -ne $prop.Value -and ([string]$prop.Value) -ne "") { $Cfg[$prop.Name] = $prop.Value }
        }
    } catch { }
}

$InstallDir = [string]$Cfg.InstallDir
$DataDir = [string]$Cfg.DataDir
$LogDir = [string]$Cfg.LogDir
$BackupDir = [string]$Cfg.BackupDir
$VenvPython = [string]$Cfg.VenvPython
$RetentionDays = 14

if (-not (Test-Path -LiteralPath $LogDir)) {
    try { New-Item -ItemType Directory -Force -Path $LogDir | Out-Null } catch { }
}
if (-not (Test-Path -LiteralPath $BackupDir)) {
    try { New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null } catch { }
}
$LogFile = Join-Path $LogDir "Backup.log"
$MaxLogBytes = 5MB
$KeepRotations = 3
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Rotate-LogFile {
    param([string]$Path, [int64]$MaxBytes, [int]$Keep)
    try {
        if (-not (Test-Path -LiteralPath $Path)) { return }
        $len = (Get-Item -LiteralPath $Path -ErrorAction Stop).Length
        if ($len -lt $MaxBytes) { return }
        for ($i = $Keep; $i -ge 2; $i--) {
            $older = "$Path.$($i - 1)"
            $newer = "$Path.$i"
            if (Test-Path -LiteralPath $older) {
                if (Test-Path -LiteralPath $newer) { Remove-Item -LiteralPath $newer -Force -ErrorAction SilentlyContinue }
                Move-Item -LiteralPath $older -Destination $newer -Force -ErrorAction SilentlyContinue
            }
        }
        $first = "$Path.1"
        if (Test-Path -LiteralPath $first) { Remove-Item -LiteralPath $first -Force -ErrorAction SilentlyContinue }
        Move-Item -LiteralPath $Path -Destination $first -Force -ErrorAction SilentlyContinue
    } catch { }
}

function Write-BLog {
    param([string]$Message, [string]$Level = "INFO")
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
    Rotate-LogFile -Path $LogFile -MaxBytes $MaxLogBytes -Keep $KeepRotations
    try { [IO.File]::AppendAllText($LogFile, $line + "`r`n", $Utf8NoBom) } catch { }
    Write-Host $line
}

$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$ZipName = "visible-ai-$Stamp.zip"
$LocalZip = Join-Path $BackupDir $ZipName
$Stage = Join-Path $BackupDir ("_staging-" + $Stamp + "-" + $PID)
# Compress-Archive in Windows PowerShell 5.1 only accepts a .zip destination extension, so the atomic
# temp file must end in .part.zip (a plain .part destination fails with "not a supported archive file format").
$TmpZip = Join-Path $BackupDir ("visible-ai-" + $Stamp + ".part.zip")
$exitCode = 0

Write-BLog "Backup gestartet (Daten: $DataDir, Ziel: $LocalZip)"

try {
    if (-not (Test-Path -LiteralPath $DataDir)) { throw "Datenordner nicht gefunden: $DataDir" }
    if (-not (Test-Path -LiteralPath $BackupDir)) { New-Item -ItemType Directory -Force -Path $BackupDir -ErrorAction Stop | Out-Null }
    if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
    New-Item -ItemType Directory -Force -Path $Stage -ErrorAction Stop | Out-Null

    # --- config.json / secrets.json ------------------------------------------
    foreach ($fileName in @("config.json", "secrets.json")) {
        $src = Join-Path $DataDir $fileName
        if (Test-Path -LiteralPath $src) {
            Copy-Item -LiteralPath $src -Destination (Join-Path $Stage $fileName) -Force -ErrorAction Stop
        } else {
            Write-BLog "Hinweis: $fileName nicht gefunden - uebersprungen." "WARN"
        }
    }

    # --- certs\ ---------------------------------------------------------------
    $certDir = Join-Path $DataDir "certs"
    if (Test-Path -LiteralPath $certDir) {
        Copy-Item -LiteralPath $certDir -Destination (Join-Path $Stage "certs") -Recurse -Force -ErrorAction Stop
    } else {
        Write-BLog "Hinweis: certs-Ordner nicht gefunden - uebersprungen." "WARN"
    }

    # --- visible.db (SQLite Backup-API inkl. WAL) -----------------------------
    $dbSrc = Join-Path $DataDir "visible.db"
    $dbDst = Join-Path $Stage "visible.db"
    $dbDone = $false
    if (Test-Path -LiteralPath $dbSrc) {
        if (Test-Path -LiteralPath $VenvPython) {
            $pyCode = "import sqlite3,sys; s=sqlite3.connect(sys.argv[1], timeout=30); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.execute('PRAGMA journal_mode=DELETE'); print('quick_check=' + str(d.execute('PRAGMA quick_check').fetchone()[0])); d.close(); s.close()"
            Push-Location $DataDir
            try {
                $dbOut = (& $VenvPython -c $pyCode "visible.db" $dbDst 2>&1 | Out-String).Trim()
                $dbCode = $LASTEXITCODE
            } finally {
                Pop-Location
            }
            if ($dbCode -eq 0 -and (Test-Path -LiteralPath $dbDst)) {
                $dbDone = $true
                # Journalreste der Backup-API nicht mit ins ZIP nehmen (die Sicherung ist bereits konsistent)
                foreach ($suffix in @("-wal", "-shm")) {
                    $junk = $dbDst + $suffix
                    if (Test-Path -LiteralPath $junk) { Remove-Item -LiteralPath $junk -Force -ErrorAction SilentlyContinue }
                }
                Write-BLog "SQLite-Backup ueber Backup-API erstellt (inkl. WAL-Inhalt). $dbOut"
            } else {
                Write-BLog ("SQLite-Backup-API fehlgeschlagen (Exitcode $dbCode): " + $dbOut) "WARN"
            }
        }
        if (-not $dbDone) {
            Write-BLog "Fallback: kopiere visible.db inklusive -wal/-shm Dateien ..." "WARN"
            Copy-Item -LiteralPath $dbSrc -Destination $dbDst -Force -ErrorAction Stop
            foreach ($suffix in @("-wal", "-shm")) {
                $extra = $dbSrc + $suffix
                if (Test-Path -LiteralPath $extra) { Copy-Item -LiteralPath $extra -Destination ($dbDst + $suffix) -Force -ErrorAction Stop }
            }
        }
    } else {
        Write-BLog "Hinweis: visible.db nicht gefunden - uebersprungen." "WARN"
    }

    # --- optionaler Memory-Export --------------------------------------------
    try {
        if ((Test-Path -LiteralPath $VenvPython) -and (Test-Path -LiteralPath $dbSrc)) {
            $memOut = Join-Path $Stage "memory-export.json"
            $memCode = "import json,os,sys; sys.path.insert(0, sys.argv[1]); os.environ['VISIBLE_DATA']=sys.argv[2]; from app import db; data=db.export_memories(); open(sys.argv[3],'w',encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=2)); print(len(data.get('memories', [])))"
            $memRaw = (& $VenvPython -c $memCode $InstallDir $DataDir $memOut 2>&1 | Out-String).Trim()
            if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $memOut)) {
                Write-BLog ("Memory-Export erstellt (" + $memRaw + " Eintraege).")
            } else {
                Write-BLog ("Memory-Export uebersprungen (nicht kritisch): " + $memRaw) "WARN"
                if (Test-Path -LiteralPath $memOut) { Remove-Item -LiteralPath $memOut -Force -ErrorAction SilentlyContinue }
            }
        }
    } catch {
        Write-BLog ("Memory-Export uebersprungen (nicht kritisch): " + $_.Exception.Message) "WARN"
    }

    # --- ZIP erstellen --------------------------------------------------------
    $stageItems = @(Get-ChildItem -LiteralPath $Stage -Force -ErrorAction Stop)
    if ($stageItems.Count -eq 0) { throw "Staging-Ordner ist leer - nichts zu sichern." }
    if (Test-Path -LiteralPath $TmpZip) { Remove-Item -LiteralPath $TmpZip -Force -ErrorAction SilentlyContinue }
    Compress-Archive -Path (Join-Path $Stage "*") -DestinationPath $TmpZip -CompressionLevel Optimal -Force -ErrorAction Stop

    # Lokale Ablage ueber den langpfad-sicheren Pfad \\?\C:\... (vermeidet MAX_PATH-Probleme)
    $extLocalZip = "\\?\" + $LocalZip
    $storedViaExtPath = $false
    try {
        if ([IO.File]::Exists($extLocalZip)) { [IO.File]::Delete($extLocalZip) }
        [IO.File]::Move($TmpZip, $extLocalZip)
        $storedViaExtPath = $true
    } catch {
        Write-BLog ("Hinweis: \\?\-Pfad nicht nutzbar (" + $_.Exception.Message + ") - verwende normalen Pfad.") "WARN"
        if (Test-Path -LiteralPath $TmpZip) { Move-Item -LiteralPath $TmpZip -Destination $LocalZip -Force -ErrorAction Stop }
    }
    if (-not (Test-Path -LiteralPath $LocalZip)) { throw "Backup-ZIP wurde nicht erstellt: $LocalZip" }
    $sizeMb = [math]::Round(((Get-Item -LiteralPath $LocalZip).Length / 1MB), 2)
    if ($storedViaExtPath) {
        Write-BLog "Lokales Backup erstellt: $LocalZip ($sizeMb MB, langpfadsicher ueber \\?\ abgelegt)"
    } else {
        Write-BLog "Lokales Backup erstellt: $LocalZip ($sizeMb MB)"
    }

    # --- zusaetzliche Kopie auf Seagate-Laufwerk ------------------------------
    $seagateTargets = New-Object System.Collections.Generic.List[string]
    try {
        $sysDrive = $env:SystemDrive.TrimEnd(':').ToUpperInvariant()
        $disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" -ErrorAction SilentlyContinue)
        foreach ($disk in $disks) {
            if ($null -eq $disk) { continue }
            $dev = [string]$disk.DeviceID
            if (-not $dev) { continue }
            $label = [string]$disk.VolumeLabel
            $isSystem = ($dev.TrimEnd(':').ToUpperInvariant() -eq $sysDrive)
            if ($label -match "seagate") {
                $seagateTargets.Add("$dev\VISIBLE_AI\Backups")
            } elseif ((-not $isSystem) -and (Test-Path -LiteralPath "$dev\VISIBLE_AI")) {
                $seagateTargets.Add("$dev\VISIBLE_AI\Backups")
            }
        }
    } catch {
        Write-BLog ("Seagate-Laufwerkserkennung fehlgeschlagen: " + $_.Exception.Message) "WARN"
    }
    $targets = @($seagateTargets | Select-Object -Unique)
    if ($targets.Count -eq 0) {
        Write-BLog "Kein Seagate-Laufwerk gefunden - zusaetzliche Kopie uebersprungen (nicht kritisch)."
    } else {
        foreach ($targetDir in $targets) {
            try {
                if (-not (Test-Path -LiteralPath $targetDir)) { New-Item -ItemType Directory -Force -Path $targetDir -ErrorAction Stop | Out-Null }
                $targetZip = Join-Path $targetDir $ZipName
                Copy-Item -LiteralPath $LocalZip -Destination $targetZip -Force -ErrorAction Stop
                Write-BLog "Zusaetzliche Kopie auf Seagate erstellt: $targetZip"
                $cutoffTarget = (Get-Date).AddDays(-$RetentionDays)
                Get-ChildItem -LiteralPath $targetDir -Filter "visible-ai-*.zip" -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -ne $targetZip -and $_.LastWriteTime -lt $cutoffTarget } | ForEach-Object {
                    try { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction Stop; Write-BLog ("Alte Seagate-Sicherung entfernt: " + $_.FullName) } catch { Write-BLog ("Alte Seagate-Sicherung konnte nicht entfernt werden: " + $_.FullName) "WARN" }
                }
            } catch {
                Write-BLog ("Seagate-Kopie nach '$targetDir' fehlgeschlagen (nicht kritisch): " + $_.Exception.Message) "WARN"
            }
        }
    }

    # --- Aufbewahrung lokal: 14 Tage ------------------------------------------
    $cutoff = (Get-Date).AddDays(-$RetentionDays)
    $oldLocal = @(Get-ChildItem -LiteralPath $BackupDir -Filter "visible-ai-*.zip" -File -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $cutoff })
    foreach ($old in $oldLocal) {
        try {
            Remove-Item -LiteralPath $old.FullName -Force -ErrorAction Stop
            Write-BLog ("Altes lokales Backup entfernt (> " + $RetentionDays + " Tage): " + $old.Name)
        } catch {
            Write-BLog ("Altes Backup konnte nicht entfernt werden: " + $old.FullName + " (" + $_.Exception.Message + ")") "WARN"
        }
    }

    Write-BLog "Backup abgeschlossen: $LocalZip"
    $exitCode = 0
} catch {
    Write-BLog ("Backup FEHLGESCHLAGEN: " + $_.Exception.Message) "ERROR"
    $exitCode = 1
} finally {
    # Staging aufraeumen (aktuell + alte Reste aelter als 1 Tag)
    try {
        if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $TmpZip) { Remove-Item -LiteralPath $TmpZip -Force -ErrorAction SilentlyContinue }
    } catch { }
    try {
        Get-ChildItem -LiteralPath $BackupDir -Directory -Filter "_staging-*" -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-1) } | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    } catch { }
}

exit $exitCode
