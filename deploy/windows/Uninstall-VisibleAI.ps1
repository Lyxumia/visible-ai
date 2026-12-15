#requires -Version 5.1
<#
.SYNOPSIS
    Visible AI (Mateo) - Deinstallation (Dienst, geplante Aufgaben, eigene Firewall-Regel, Desktop-Verknuepfung).

.DESCRIPTION
    Entfernt ausschliesslich die von Visible AI angelegten Komponenten:
      - Windows-Dienst "VisibleAI" (WinSW)
      - geplante Aufgaben \VisibleAI\Watchdog und \VisibleAI\Backup
      - eigene Firewall-Regel "Visible AI (Mateo) HTTPS <Port>"
      - Desktop-Verknuepfung "Mateo Admin"
      - Programminstallation unter C:\Program Files\VisibleAI
    Daten (data\), Logs und Backups bleiben standardmaessig erhalten. Mit -PurgeData werden zusaetzlich
    data\, C:\ProgramData\VisibleAI (Logs, Backups, Hardwarebericht, HF-Cache) und der lokale Staging-Cache geloescht.

    Jellyfin, SMB/Seagate, Ollama, Home Assistant, Tailscale, Windows Update, Energieeinstellungen und
    fremde Firewall-Regeln werden NICHT angefasst.

.EXIT CODES
    0 Erfolg
    1 unerwarteter Fehler
    2 UAC/Elevation abgebrochen
    15 Dienst konnte nicht entfernt werden
#>
[CmdletBinding()]
param(
    [switch]$PurgeData,
    [string]$InstallDir = "C:\Program Files\VisibleAI",
    [string]$StateDir = "C:\ProgramData\VisibleAI",
    [int]$Port = 8443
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
$StateDir = [IO.Path]::GetFullPath($StateDir).TrimEnd('\')
$ServiceName = "VisibleAI"
$LogDir = Join-Path $StateDir "Logs"
$DataDir = Join-Path $InstallDir "data"
$Script:TranscriptOk = $false
$Script:LogFile = Join-Path $LogDir "Uninstall.log"
$Script:ExitCode = 0
$Script:ServiceRemoveFailed = $false
$Script:PurgeStateDir = $false

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
    Write-Host $line
    if (-not $Script:TranscriptOk) {
        try { Add-Content -LiteralPath $Script:LogFile -Value $line -Encoding UTF8 } catch { }
    }
}

try {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    try { Start-Transcript -Path $Script:LogFile -Append | Out-Null; $Script:TranscriptOk = $true } catch { $Script:TranscriptOk = $false }

    Write-Log "======================================================================"
    Write-Log " Visible AI (Mateo) - Deinstallation"
    Write-Log " InstallDir: $InstallDir  StateDir: $StateDir  PurgeData: $PurgeData"
    Write-Log "======================================================================"

    # Read deploy-config.json if present (keeps custom paths consistent)
    $deployCfgPath = Join-Path $InstallDir "deploy-config.json"
    if (Test-Path -LiteralPath $deployCfgPath) {
        try {
            $dc = Get-Content -LiteralPath $deployCfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($dc.DataDir) { $DataDir = [string]$dc.DataDir }
            if ($dc.LogDir) { $LogDir = [string]$dc.LogDir }
            if ($dc.Port) { $Port = [int]$dc.Port }
            if ($dc.ServiceName) { $ServiceName = [string]$dc.ServiceName }
        } catch {
            Write-Log ("deploy-config.json nicht lesbar (Standardwerte werden verwendet): " + $_.Exception.Message) "WARN"
        }
    }
    $firewallPattern = "Visible AI (Mateo) HTTPS *"

    # --- 1. Service -----------------------------------------------------------
    Write-Log "--- Dienst $ServiceName ---"
    $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($svc) {
        try {
            if ($svc.Status -ne "Stopped") {
                Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
                $svc.WaitForStatus("Stopped", [TimeSpan]::FromSeconds(30))
            }
        } catch {
            Write-Log ("Dienst konnte nicht sauber gestoppt werden: " + $_.Exception.Message) "WARN"
        }
        $winswExe = Join-Path $InstallDir "WinSW.exe"
        if (Test-Path -LiteralPath $winswExe) {
            try { & $winswExe uninstall 2>&1 | ForEach-Object { Write-Host $_ } } catch { }
        }
        Start-Sleep -Seconds 1
        if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
            & sc.exe delete $ServiceName 2>&1 | ForEach-Object { Write-Host $_ }
        }
        $deadline = (Get-Date).AddSeconds(30)
        while ((Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) -and ((Get-Date) -lt $deadline)) {
            Start-Sleep -Milliseconds 500
        }
        if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
            try {
                Get-CimInstance Win32_Process -Filter "Name='WinSW.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -ieq $winswExe) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
            } catch { }
            Start-Sleep -Seconds 2
            if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
                $Script:ServiceRemoveFailed = $true
                Write-Log "Dienst $ServiceName konnte nicht entfernt werden. Bitte 'sc.exe delete $ServiceName' manuell ausfuehren oder neu starten und Uninstall erneut ausfuehren." "ERROR"
            }
        }
        if (-not $Script:ServiceRemoveFailed) { Write-Log "Dienst $ServiceName entfernt." }
    } else {
        Write-Log "Dienst $ServiceName war nicht vorhanden."
    }

    # --- 2. Scheduled tasks ---------------------------------------------------
    Write-Log "--- Geplante Aufgaben ---"
    foreach ($taskName in @("Watchdog", "Backup")) {
        $removed = $false
        try {
            $task = Get-ScheduledTask -TaskName $taskName -TaskPath "\VisibleAI\" -ErrorAction SilentlyContinue
            if ($task) {
                Unregister-ScheduledTask -TaskName $taskName -TaskPath "\VisibleAI\" -Confirm:$false -ErrorAction Stop
                $removed = $true
                Write-Log "Aufgabe \VisibleAI\$taskName entfernt."
            }
        } catch {
            Write-Log ("Unregister-ScheduledTask fuer \VisibleAI\$taskName fehlgeschlagen: " + $_.Exception.Message + " - versuche schtasks ...") "WARN"
        }
        try {
            $check = Get-ScheduledTask -TaskName $taskName -TaskPath "\VisibleAI\" -ErrorAction SilentlyContinue
            if ($check) {
                & schtasks.exe /Delete /TN "\VisibleAI\$taskName" /F 2>&1 | ForEach-Object { Write-Host $_ }
                if ($LASTEXITCODE -eq 0) { $removed = $true; Write-Log "Aufgabe \VisibleAI\$taskName via schtasks entfernt." }
            }
        } catch { }
        if (-not $removed) {
            $still = Get-ScheduledTask -TaskName $taskName -TaskPath "\VisibleAI\" -ErrorAction SilentlyContinue
            if (-not $still) { Write-Log "Aufgabe \VisibleAI\$taskName war nicht vorhanden." }
            else { Write-Log "Aufgabe \VisibleAI\$taskName konnte nicht entfernt werden - bitte in der Aufgabenplanung loeschen." "WARN" }
        }
    }
    try {
        $sched = New-Object -ComObject Schedule.Service
        $sched.Connect()
        $root = $sched.GetFolder("\")
        $folder = $root.GetFolder("VisibleAI")
        $folder.Tasks | Out-Null
        $root.DeleteFolder("VisibleAI", 0)
    } catch { }

    # --- 3. Firewall (own rule only) -----------------------------------------
    Write-Log "--- Windows-Firewall (nur eigene Regel) ---"
    try {
        $rules = @(Get-NetFirewallRule -DisplayName $firewallPattern -ErrorAction SilentlyContinue)
        if ($rules.Count -gt 0) {
            foreach ($r in $rules) {
                Remove-NetFirewallRule -DisplayName $r.DisplayName -ErrorAction Stop
                Write-Log ("Eigene Firewall-Regel entfernt: " + $r.DisplayName)
            }
        } else {
            Write-Log "Keine eigene Firewall-Regel gefunden (bereits entfernt)."
        }
    } catch {
        Write-Log ("Eigene Firewall-Regel konnte nicht entfernt werden: " + $_.Exception.Message) "WARN"
    }

    # --- 4. Desktop shortcut --------------------------------------------------
    try {
        $desktop = [Environment]::GetFolderPath("CommonDesktopDirectory")
        if (-not $desktop) { $desktop = "C:\Users\Public\Desktop" }
        $shortcut = Join-Path $desktop "Mateo Admin.url"
        if (Test-Path -LiteralPath $shortcut) {
            Remove-Item -LiteralPath $shortcut -Force -ErrorAction Stop
            Write-Log "Desktop-Verknuepfung 'Mateo Admin' entfernt."
        }
    } catch {
        Write-Log ("Desktop-Verknuepfung konnte nicht entfernt werden: " + $_.Exception.Message) "WARN"
    }

    # --- 5. Files -------------------------------------------------------------
    Write-Log "--- Dateien ---"
    if (-not $Script:ServiceRemoveFailed) {
        if ($PurgeData) {
            if (Test-Path -LiteralPath $InstallDir) {
                Remove-Item -LiteralPath $InstallDir -Recurse -Force -ErrorAction SilentlyContinue
                if (Test-Path -LiteralPath $InstallDir) { Write-Log "Hinweis: '$InstallDir' konnte nicht vollstaendig geloescht werden (evtl. gesperrte Dateien)." "WARN" }
                else { Write-Log "Programmordner inkl. Daten entfernt: $InstallDir" }
            }
            $Script:PurgeStateDir = $true
            Write-Log "Logs, Backups und Cache unter '$StateDir' sowie der Staging-Cache werden am Ende geloescht (-PurgeData)."
        } else {
            if (Test-Path -LiteralPath $InstallDir) {
                $keepData = ($DataDir -ieq (Join-Path $InstallDir "data"))
                foreach ($item in @(Get-ChildItem -LiteralPath $InstallDir -Force -ErrorAction SilentlyContinue)) {
                    if ($keepData -and $item.PSIsContainer -and ($item.Name -ieq "data")) { continue }
                    try { Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop } catch { Write-Log ("Konnte nicht entfernt werden: " + $item.FullName + " (" + $_.Exception.Message + ")") "WARN" }
                }
                Write-Log "Programmdateien entfernt. Daten bleiben erhalten: $DataDir"
            } else {
                Write-Log "Installationsordner '$InstallDir' war nicht vorhanden."
            }
            Write-Log "Logs und Backups bleiben erhalten: $StateDir"
        }
        try {
            $staging = Join-Path $env:LOCALAPPDATA "VisibleAI\Staging"
            if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue }
        } catch { }
    } else {
        Write-Log "Dateien werden nicht geloescht, solange der Dienst noch existiert." "WARN"
    }

    Write-Log "Deinstallation abgeschlossen. Jellyfin, SMB/Seagate, Ollama, Home Assistant, Tailscale und Windows Update wurden nicht veraendert."
} catch {
    Write-Log ("Unerwarteter Fehler bei der Deinstallation: " + $_.Exception.Message) "ERROR"
    $Script:ExitCode = 1
} finally {
    if ($Script:TranscriptOk) {
        try { Stop-Transcript | Out-Null } catch { }
        $Script:TranscriptOk = $false
    }
    if ($Script:ServiceRemoveFailed) { $Script:ExitCode = 15 }
    if ($Script:PurgeStateDir) {
        try { Remove-Item -LiteralPath $StateDir -Recurse -Force -ErrorAction SilentlyContinue } catch { }
    }
}

Write-Host ""
if ($Script:ExitCode -eq 0) {
    Write-Host "Visible AI (Mateo) wurde deinstalliert. Exitcode: 0"
} else {
    Write-Host ("Deinstallation unvollstaendig - Exitcode: " + $Script:ExitCode)
}
exit $Script:ExitCode
