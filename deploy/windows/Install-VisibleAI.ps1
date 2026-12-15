#requires -Version 5.1
<#
.SYNOPSIS
    Visible AI (Mateo) - idempotenter Windows-Installer fuer dauerhaften Serverbetrieb.

.DESCRIPTION
    Installiert bzw. aktualisiert Visible AI unter C:\Program Files\VisibleAI:
      - erfasst Hardware und protokolliert alles nach C:\ProgramData\VisibleAI\Logs\Install.log
      - stellt Python 3.11, venv und die Pakete aus requirements-windows.txt bereit
      - kopiert die Anwendung (ohne .venv, data, tmp, talkinghead-src) und erhaelt vorhandene data
      - stellt FFmpeg (ffmpeg.exe/ffprobe.exe in <InstallDir>\bin) sicher und prueft die Encoder
      - prueft Ollama, zieht bei Bedarf das Modell und legt eine Windows-Default-config.json an
      - richtet den Windows-Dienst "VisibleAI" per WinSW ein (Autostart, Recovery, Log-Rolling)
      - legt die Firewall-Regel "Visible AI (Mateo) HTTPS <Port>" nur fuer Private/Domain an
      - registriert die geplanten Aufgaben \VisibleAI\Watchdog (alle 5 Minuten) und \VisibleAI\Backup (taeglich 03:30)
      - erstellt die Desktop-Verknuepfung "Mateo Admin"
    Bestehende Dienste (Jellyfin, SMB/Seagate, Ollama, Home Assistant, Tailscale), fremde Firewall-Regeln,
    Energieeinstellungen und Windows Update werden NICHT veraendert.

.PARAMETER Source
    Quellordner mit app\, web\, assets\, requirements-windows.txt. Standard: Skriptordner\..\..

.PARAMETER SkipOllamaPull
    Ueberspringt 'ollama pull' (z.B. bei Offline-Installation).

.EXIT CODES
    0  Erfolg
    1  unerwarteter Fehler
    2  UAC/Elevation abgebrochen
    4  Quellordner unvollstaendig
    10 Python 3.11 konnte nicht bereitgestellt werden
    11 venv-Erstellung oder pip-Installation fehlgeschlagen
    12 Kopieren der Anwendung fehlgeschlagen
    13 FFmpeg fehlt / nicht installierbar
    14 WinSW konnte nicht geladen/verifiziert werden
    15 Dienst konnte nicht installiert/registriert werden
    16 Dienst gestartet, aber Health-Check fehlgeschlagen
    17 Geplante Aufgaben (Watchdog/Backup) konnten nicht registriert werden

.NOTES
    Dieses Skript ist absichtlich rein ASCII geschrieben (keine Umlaute), damit Windows PowerShell 5.1
    es unabhaengig von der Codepage korrekt liest.
#>
[CmdletBinding()]
param(
    [string]$Source = "",
    [string]$InstallDir = "C:\Program Files\VisibleAI",
    [string]$DataDir = "",
    [string]$LogDir = "C:\ProgramData\VisibleAI\Logs",
    [string]$BackupDir = "C:\ProgramData\VisibleAI\Backups",
    [int]$Port = 8443,
    [string]$Model = "qwen3.5:4b-q4_K_M",
    [string]$OllamaBaseUrl = "http://127.0.0.1:11434/v1",
    [switch]$SkipOllamaPull
)

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

# ---------------------------------------------------------------------------
# Self-elevation (UAC)
# ---------------------------------------------------------------------------
function Test-IsAdministrator {
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($identity)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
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

# ---------------------------------------------------------------------------
# Paths and globals
# ---------------------------------------------------------------------------
$InstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
if (-not $DataDir) {
    $DataDir = Join-Path $InstallDir "data"
} else {
    $DataDir = [IO.Path]::GetFullPath($DataDir).TrimEnd('\')
}
$LogDir = [IO.Path]::GetFullPath($LogDir).TrimEnd('\')
$BackupDir = [IO.Path]::GetFullPath($BackupDir).TrimEnd('\')
$StateDir = Split-Path -Parent $LogDir
if (-not $StateDir) { $StateDir = "C:\ProgramData\VisibleAI" }
$HfHome = Join-Path $StateDir "hf-cache"
$BinDir = Join-Path $InstallDir "bin"
$ScriptsDir = Join-Path $InstallDir "scripts"
$VenvDir = Join-Path $InstallDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$ServiceName = "VisibleAI"
$FirewallRuleName = "Visible AI (Mateo) HTTPS $Port"
$ExpectedWinSwSha256 = "224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a"
$WinSwUrl = "https://github.com/winsw/winsw/releases/download/v2.15.0/WinSW-x64.exe"
$Script:InstallLog = Join-Path $LogDir "Install.log"
$Script:TranscriptOk = $false
$Script:FailCode = 0
$Script:Warnings = New-Object System.Collections.Generic.List[string]
$Script:EffectiveModel = $Model
$Script:TempFiles = New-Object System.Collections.Generic.List[string]

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
    Write-Host $line
    if (-not $Script:TranscriptOk) {
        try { Add-Content -LiteralPath $Script:InstallLog -Value $line -Encoding UTF8 } catch { }
    }
}

function Add-Warning {
    param([string]$Message)
    $Script:Warnings.Add($Message)
    Write-Log $Message "WARN"
}

function Stop-WithError {
    param([int]$Code, [string]$Message)
    Write-Log $Message "ERROR"
    $Script:FailCode = $Code
    throw "VISIBLEAI_INSTALL_FAILED"
}

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
function Get-Sha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    $enc = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($Path, $Text, $enc)
}

function Get-CurlExe {
    $fixed = Join-Path $env:SystemRoot "System32\curl.exe"
    if (Test-Path -LiteralPath $fixed) { return $fixed }
    $cmd = Get-Command curl.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    return $null
}

function Test-HealthUrl {
    param([string]$Url)
    $curl = Get-CurlExe
    if (-not $curl) { return $false }
    try {
        $raw = & $curl -k -s -o NUL -w "%{http_code}" --max-time 6 $Url 2>$null
        $code = ""
        if ($raw) { $code = [string]($raw | Select-Object -First 1) }
        return ($code.Trim() -eq "200")
    } catch {
        return $false
    }
}

function Wait-Health {
    param([string]$Url, [int]$TimeoutSeconds = 180)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-HealthUrl -Url $Url) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Invoke-Winget {
    param([string[]]$WingetArgs)
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $winget) { return -1 }
    Write-Log ("winget " + ($WingetArgs -join " "))
    & $winget.Source @WingetArgs 2>&1 | ForEach-Object { Write-Host $_ }
    return $LASTEXITCODE
}

function Refresh-PathFromRegistry {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $extra = @()
    if ($env:LOCALAPPDATA) {
        $extra += (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links")
        $extra += (Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps")
    }
    $env:Path = ((@($machine, $user) + $extra) | Where-Object { $_ }) -join ";"
}

# ---------------------------------------------------------------------------
# Hardware detection
# ---------------------------------------------------------------------------
function Get-HardwareInfo {
    $info = [ordered]@{ CollectedAt = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss"); Error = "" }
    try {
        $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
        $info.OS = ("{0} (Version {1}, Build {2})" -f $os.Caption, $os.Version, $os.BuildNumber)
        $info.OSArchitecture = [string]$os.OSArchitecture
    } catch { $info.OS = "unbekannt (" + $_.Exception.Message + ")" }
    try {
        $cs = Get-CimInstance Win32_ComputerSystem -ErrorAction Stop
        $info.Hostname = $cs.Name
        $info.Manufacturer = $cs.Manufacturer
        $info.Model = $cs.Model
        $info.RamGB = [math]::Round([double]$cs.TotalPhysicalMemory / 1GB, 1)
        $info.LogicalProcessors = $cs.NumberOfLogicalProcessors
    } catch { $info.Hostname = $env:COMPUTERNAME }
    try {
        $cpus = @(Get-CimInstance Win32_Processor -ErrorAction Stop)
        $info.Cpu = ($cpus | ForEach-Object {
            "{0} ({1} Kerne / {2} Threads, max. {3} MHz)" -f $_.Name.Trim(), $_.NumberOfCores, $_.NumberOfLogicalProcessors, $_.MaxClockSpeed
        }) -join "; "
    } catch { $info.Cpu = "unbekannt" }
    try {
        $gpus = @(Get-CimInstance Win32_VideoController -ErrorAction Stop)
        $info.Gpu = ($gpus | ForEach-Object {
            $vram = ""
            if ($_.AdapterRAM) { $vram = " ca. " + [math]::Round([double]$_.AdapterRAM / 1GB, 1) + " GB VRAM" }
            "{0}{1} (Treiber {2})" -f $_.Name, $vram, $_.DriverVersion
        }) -join "; "
        $info.GpuNames = @($gpus | ForEach-Object { [string]$_.Name })
    } catch { $info.Gpu = "unbekannt" }
    try {
        $sysRoot = $env:SystemDrive + "\"
        $di = New-Object IO.DriveInfo($sysRoot)
        $info.SystemDrive = $sysRoot
        $info.FreeDiskGB = [math]::Round([double]$di.AvailableFreeSpace / 1GB, 1)
        $info.TotalDiskGB = [math]::Round([double]$di.TotalSize / 1GB, 1)
    } catch { $info.FreeDiskGB = -1 }
    try {
        $ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop | Where-Object { $_.IPAddress -ne "127.0.0.1" -and $_.IPAddress -notlike "169.254.*" } | ForEach-Object { [string]$_.IPAddress } | Select-Object -Unique)
        $info.IPv4 = $ips -join ", "
    } catch { $info.IPv4 = "" }
    return $info
}

# ---------------------------------------------------------------------------
# Python 3.11
# ---------------------------------------------------------------------------
function Test-Python311 {
    param([string]$Exe)
    if (-not $Exe) { return $false }
    if (-not (Test-Path -LiteralPath $Exe)) { return $false }
    try {
        $out = & $Exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -ne 0) { return $false }
        $ver = [string]($out | Select-Object -First 1)
        return ($ver.Trim() -eq "3.11")
    } catch { return $false }
}

function Find-Python311 {
    try {
        $py = Get-Command py.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($py) {
            $out = & $py.Source -3.11 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) {
                $candidate = ([string]($out | Select-Object -First 1)).Trim()
                if (Test-Python311 -Exe $candidate) { return $candidate }
            }
        }
    } catch { }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"),
        "C:\Program Files\Python311\python.exe",
        "C:\Python311\python.exe",
        "C:\Program Files (x86)\Python311\python.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Python311 -Exe $c) { return $c }
    }
    foreach ($name in @("python.exe", "python3.exe")) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd -and $cmd.Source -and ($cmd.Source -notlike "*\WindowsApps\*")) {
            if (Test-Python311 -Exe $cmd.Source) { return $cmd.Source }
        }
    }
    return $null
}

function Install-Python311 {
    $wgCode = Invoke-Winget -WingetArgs @("install", "--id", "Python.Python.3.11", "--exact", "--silent", "--accept-package-agreements", "--accept-source-agreements", "--scope", "machine", "--disable-interactivity")
    $found = Find-Python311
    if ($found) { return $found }
    Write-Log "winget-Installation (Scope machine) nicht erfolgreich (Exitcode $wgCode) - versuche es ohne Scope ..." "WARN"
    $wgCode = Invoke-Winget -WingetArgs @("install", "--id", "Python.Python.3.11", "--exact", "--silent", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity")
    $found = Find-Python311
    if ($found) { return $found }
    Write-Log "winget-Installation nicht erfolgreich (Exitcode $wgCode) - lade offiziellen Python 3.11.9 Installer ..." "WARN"
    $url = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
    $dl = Join-Path $env:TEMP "python-3.11.9-amd64.exe"
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $url -OutFile $dl -UseBasicParsing -TimeoutSec 300 -ErrorAction Stop
        $proc = Start-Process -FilePath $dl -ArgumentList "/quiet InstallAllUsers=1 PrependPath=0 Include_launcher=1 Include_test=0 SimpleInstall=1" -Wait -PassThru
        Write-Log ("Python-3.11.9-Setup Exitcode: " + $proc.ExitCode)
        try { Remove-Item -LiteralPath $dl -Force -ErrorAction SilentlyContinue } catch { }
    } catch {
        Write-Log ("Direkter Python-Download fehlgeschlagen: " + $_.Exception.Message) "WARN"
    }
    return (Find-Python311)
}

# ---------------------------------------------------------------------------
# FFmpeg
# ---------------------------------------------------------------------------
function Find-Ffmpeg {
    $cmd = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd -and $cmd.Source -and (Test-Path -LiteralPath $cmd.Source) -and ($cmd.Source -notlike "*\WindowsApps\*")) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\ffmpeg.exe"),
        "C:\ProgramData\chocolatey\bin\ffmpeg.exe",
        "C:\ffmpeg\bin\ffmpeg.exe",
        (Join-Path $InstallDir "bin\ffmpeg.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c) { return $c }
    }
    $roots = @((Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"), "C:\Program Files\WinGet\Packages")
    foreach ($root in $roots) {
        if (Test-Path -LiteralPath $root) {
            $hit = Get-ChildItem -LiteralPath $root -Recurse -Filter "ffmpeg.exe" -File -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($hit) { return $hit.FullName }
        }
    }
    return $null
}

function Find-ToolExe {
    param([string]$Name, [string]$HintPath)
    if ($HintPath) {
        $sibling = Join-Path (Split-Path -Parent $HintPath) $Name
        if (Test-Path -LiteralPath $sibling) { return $sibling }
    }
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd -and $cmd.Source -and (Test-Path -LiteralPath $cmd.Source)) { return $cmd.Source }
    $roots = @((Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"), "C:\Program Files\WinGet\Packages")
    foreach ($root in $roots) {
        if (Test-Path -LiteralPath $root) {
            $hit = Get-ChildItem -LiteralPath $root -Recurse -Filter $Name -File -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($hit) { return $hit.FullName }
        }
    }
    return $null
}

# ---------------------------------------------------------------------------
# Ollama
# ---------------------------------------------------------------------------
function Get-OllamaExe {
    $cmd = Get-Command ollama.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd -and $cmd.Source -and (Test-Path -LiteralPath $cmd.Source)) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"),
        "C:\Program Files\Ollama\ollama.exe",
        (Join-Path $env:ProgramFiles "Ollama\ollama.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c) { return $c }
    }
    return $null
}

function Get-OllamaModels {
    # Returns $null when Ollama is not reachable, otherwise an object with Ok=$true and Models=@(...)
    param([string]$TagsUrl)
    try {
        $resp = Invoke-RestMethod -Uri $TagsUrl -TimeoutSec 4 -ErrorAction Stop
        $names = @()
        if ($resp -and $resp.models) {
            foreach ($m in $resp.models) {
                if ($m.name) { $names += [string]$m.name }
                elseif ($m.model) { $names += [string]$m.model }
            }
        }
        return [pscustomobject]@{ Ok = $true; Models = $names }
    } catch {
        return $null
    }
}

function Test-ModelInList {
    param($Names, [string]$Wanted)
    if ($null -eq $Names) { return $false }
    foreach ($n in @($Names)) {
        if ([string]$n -eq $Wanted) { return $true }
        if ([string]$n -like ($Wanted + "*")) { return $true }
    }
    return $false
}

# ---------------------------------------------------------------------------
# Service / tasks helpers
# ---------------------------------------------------------------------------
function Remove-VisibleAIService {
    $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if (-not $svc) { return }
    Write-Log "Vorhandener Dienst $ServiceName wird fuer das Upgrade gestoppt und neu registriert ..."
    try {
        if ($svc.Status -ne "Stopped") {
            Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
            $svc.WaitForStatus("Stopped", [TimeSpan]::FromSeconds(30))
        }
    } catch {
        Write-Log ("Dienst konnte nicht sauber gestoppt werden: " + $_.Exception.Message) "WARN"
    }
    $oldWinSw = Join-Path $InstallDir "WinSW.exe"
    if (Test-Path -LiteralPath $oldWinSw) {
        try { & $oldWinSw uninstall 2>&1 | ForEach-Object { Write-Host $_ } } catch { }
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
            Get-CimInstance Win32_Process -Filter "Name='WinSW.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -ieq $oldWinSw) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        } catch { }
        Start-Sleep -Seconds 2
    }
    if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
        Stop-WithError 15 "Alter Dienst $ServiceName konnte nicht entfernt werden (evtl. offene Dateihandles). Bitte 'sc.exe delete $ServiceName' ausfuehren bzw. neu starten und den Installer erneut laufen lassen."
    }
}

function Ensure-TaskFolder {
    param([string]$Name = "VisibleAI")
    try {
        $sched = New-Object -ComObject Schedule.Service
        $sched.Connect()
        $root = $sched.GetFolder("\")
        try { $null = $root.GetFolder($Name) } catch { $null = $root.CreateFolder($Name) }
    } catch {
        Write-Log ("Aufgabenordner konnte nicht explizit angelegt werden: " + $_.Exception.Message) "WARN"
    }
}

function Register-WatchdogTask {
    param([string]$ScriptsDirectory, [string]$TargetLogDir, [int]$TargetPort)
    Ensure-TaskFolder -Name "VisibleAI"
    $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
    $scriptPath = Join-Path $ScriptsDirectory "Watchdog.ps1"
    $argString = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $scriptPath + '"'
    $action = New-ScheduledTaskAction -Execute $psExe -Argument $argString
    $trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1)) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 4)
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName "Watchdog" -TaskPath "\VisibleAI\" -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description "Visible AI (Mateo) Watchdog: prueft https://127.0.0.1:$TargetPort/api/health alle 5 Minuten, startet den Dienst VisibleAI bei Bedarf neu, protokolliert RAM/CPU nach $TargetLogDir\Watchdog.log" -Force | Out-Null
}

function Register-BackupTask {
    param([string]$ScriptsDirectory, [string]$TargetBackupDir)
    Ensure-TaskFolder -Name "VisibleAI"
    $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
    $scriptPath = Join-Path $ScriptsDirectory "Backup.ps1"
    $argString = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $scriptPath + '"'
    $action = New-ScheduledTaskAction -Execute $psExe -Argument $argString
    $trigger = New-ScheduledTaskTrigger -Daily -At ((Get-Date -Hour 3 -Minute 30 -Second 0))
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName "Backup" -TaskPath "\VisibleAI\" -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description "Visible AI (Mateo) Backup: taeglich 03:30, zip aus data (config.json, secrets.json, visible.db inkl. WAL, certs, optionaler Memory-Export) nach $TargetBackupDir, Aufbewahrung 14 Tage" -Force | Out-Null
}

function Set-Shortcut {
    param([int]$TargetPort)
    $desktop = [Environment]::GetFolderPath("CommonDesktopDirectory")
    if (-not $desktop) { $desktop = "C:\Users\Public\Desktop" }
    if (-not (Test-Path -LiteralPath $desktop)) { New-Item -ItemType Directory -Force -Path $desktop | Out-Null }
    $urlPath = Join-Path $desktop "Mateo Admin.url"
    $content = "[InternetShortcut]`r`nURL=https://127.0.0.1:$TargetPort/admin`r`nIconFile=C:\Windows\System32\shell32.dll`r`nIconIndex=13`r`n"
    [IO.File]::WriteAllText($urlPath, $content, (New-Object System.Text.ASCIIEncoding))
    return $urlPath
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
$exitCode = 0
try {
    # Rotate installer log if it grew beyond 20 MB
    try {
        if ((Test-Path -LiteralPath $Script:InstallLog) -and ((Get-Item -LiteralPath $Script:InstallLog).Length -gt 20MB)) {
            $older = $Script:InstallLog + ".1"
            if (Test-Path -LiteralPath $older) { Remove-Item -LiteralPath $older -Force }
            Move-Item -LiteralPath $Script:InstallLog -Destination $older -Force
        }
    } catch { }

    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    try {
        Start-Transcript -Path $Script:InstallLog -Append | Out-Null
        $Script:TranscriptOk = $true
    } catch { $Script:TranscriptOk = $false }

    Write-Log "======================================================================"
    Write-Log " Visible AI (Mateo) - Windows Installation / Upgrade"
    Write-Log " Skript: $PSCommandPath"
    Write-Log " Benutzer: $env:USERNAME  Rechner: $env:COMPUTERNAME  Datum: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    Write-Log "======================================================================"

    # --- Resolve source folder ------------------------------------------------
    if (-not $Source) {
        $candidate = Join-Path $PSScriptRoot "..\.."
        if (Test-Path -LiteralPath $candidate) {
            $Source = (Get-Item -LiteralPath $candidate).FullName
        }
    }
    if (-not $Source -or -not (Test-Path -LiteralPath $Source)) {
        Stop-WithError 4 "Quellordner nicht gefunden: '$Source'. Bitte -Source <Pfad> angeben (oder das Paket vollstaendig auf den PC kopieren)."
    }
    $Source = (Get-Item -LiteralPath $Source).FullName.TrimEnd('\')
    Write-Log "Quellordner: $Source"

    if (-not (Test-Path -LiteralPath (Join-Path $Source "app\main.py"))) {
        Stop-WithError 4 "Quellordner unvollstaendig: '$Source\app\main.py' fehlt. Bitte das vollstaendige Paket (app, web, assets, tools, requirements-windows.txt, deploy) bereitstellen."
    }
    $reqFile = Join-Path $Source "requirements-windows.txt"
    if (-not (Test-Path -LiteralPath $reqFile)) {
        Stop-WithError 4 "Quellordner unvollstaendig: '$reqFile' fehlt."
    }

    # --- Hardware -------------------------------------------------------------
    Write-Log "--- Hardware-Ermittlung ---"
    $hw = Get-HardwareInfo
    Write-Log ("Betriebssystem: " + $hw.OS)
    Write-Log ("Hostname: " + $hw.Hostname + "  Hersteller/Modell: " + $hw.Manufacturer + " / " + $hw.Model)
    Write-Log ("CPU: " + $hw.Cpu)
    Write-Log ("RAM: " + $hw.RamGB + " GB")
    Write-Log ("GPU: " + $hw.Gpu)
    Write-Log ("Systemlaufwerk " + $hw.SystemDrive + ": frei " + $hw.FreeDiskGB + " GB von " + $hw.TotalDiskGB + " GB")
    if ($hw.IPv4) { Write-Log ("IPv4-Adressen: " + $hw.IPv4) }
    try {
        $hwJson = $hw | ConvertTo-Json -Depth 5
        Write-Utf8NoBom -Path (Join-Path $StateDir "hardware.json") -Text $hwJson
    } catch { Write-Log ("hardware.json konnte nicht geschrieben werden: " + $_.Exception.Message) "WARN" }
    if (($hw.FreeDiskGB -as [double]) -ge 0 -and ([double]$hw.FreeDiskGB -lt 5)) {
        Add-Warning ("Wenig freier Speicher auf " + $hw.SystemDrive + ": " + $hw.FreeDiskGB + " GB. FFmpeg, Python-Pakete und Modelle benoetigen mehrere GB.")
    }

    # --- Directories ----------------------------------------------------------
    foreach ($dir in @($InstallDir, $DataDir, $LogDir, $BackupDir, $BinDir, $ScriptsDir, $HfHome)) {
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    }

    # --- Python 3.11 ----------------------------------------------------------
    Write-Log "--- Python 3.11 ---"
    $pythonBase = Find-Python311
    if ($pythonBase) {
        Write-Log "Vorhandenes Python 3.11 gefunden: $pythonBase"
    } else {
        Write-Log "Python 3.11 nicht gefunden - Installation via winget (Python.Python.3.11) bzw. python.org ..."
        $pythonBase = Install-Python311
    }
    if (-not $pythonBase) {
        Stop-WithError 10 "Python 3.11 konnte nicht installiert werden. Bitte manuell Python 3.11 (64-bit) installieren (winget install --id Python.Python.3.11 -e) und den Installer erneut ausfuehren."
    }
    if (-not (Test-Python311 -Exe $pythonBase)) {
        Stop-WithError 10 "Gefundene Python-Installation ist nicht Version 3.11: $pythonBase"
    }
    Write-Log "Verwende Python 3.11: $pythonBase"

    # --- Stop/remove old service before replacing files -----------------------
    Remove-VisibleAIService

    # --- venv -----------------------------------------------------------------
    Write-Log "--- Virtuelle Umgebung ---"
    $venvOk = $false
    if (Test-Path -LiteralPath $VenvPython) {
        try {
            $probe = & $VenvPython -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($LASTEXITCODE -eq 0 -and ([string]($probe | Select-Object -First 1)).Trim() -eq "3.11") { $venvOk = $true }
        } catch { $venvOk = $false }
    }
    if (-not $venvOk) {
        if (Test-Path -LiteralPath $VenvDir) {
            Write-Log "Vorhandene venv ist unbrauchbar - wird neu erstellt."
            Remove-Item -LiteralPath $VenvDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        Write-Log "Erstelle venv: $VenvDir"
        & $pythonBase -m venv $VenvDir 2>&1 | ForEach-Object { Write-Host $_ }
        if (-not (Test-Path -LiteralPath $VenvPython)) {
            Stop-WithError 11 "venv-Erstellung fehlgeschlagen: $VenvPython fehlt."
        }
    } else {
        Write-Log "Vorhandene venv wird wiederverwendet: $VenvDir"
    }

    Write-Log "Installiere/aktualisiere Pakete aus $reqFile ..."
    & $VenvPython -m pip install --disable-pip-version-check --no-input --progress-bar off --upgrade pip 2>&1 | ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) { Write-Log "pip-Upgrade fehlgeschlagen (nicht kritisch, vorhandenes pip wird verwendet)." "WARN" }
    & $VenvPython -m pip install --disable-pip-version-check --no-input --progress-bar off -r $reqFile 2>&1 | ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError 11 "Paketinstallation aus requirements-windows.txt fehlgeschlagen (Exitcode $LASTEXITCODE). Netzwerk/Proxy pruefen und Installer erneut ausfuehren."
    }
    $importTest = "import fastapi, uvicorn, cryptography, multipart, httpx, PIL, numpy, qrcode, psutil, soundfile, faster_whisper, piper, vosk; print('imports-ok')"
    $importOut = & $VenvPython -c $importTest 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError 11 ("Importtest der Pflichtpakete fehlgeschlagen: " + $importOut.Trim())
    }
    Write-Log "Pakete installiert und Importtest erfolgreich."

    # --- Copy application -----------------------------------------------------
    Write-Log "--- Anwendung kopieren ---"
    if ($Source.TrimEnd('\') -ieq $InstallDir.TrimEnd('\')) {
        Write-Log "Quelle und Ziel sind identisch - Kopieren uebersprungen."
    } else {
        $excludeDirs = @(".venv", "data", "tmp", "__pycache__", ".git", "talkinghead-src", ".pytest_cache", ".mypy_cache")
        $robocopyArgs = @($Source, $InstallDir, "/E", "/R:2", "/W:2", "/NP", "/NFL", "/NDL", "/NJH", "/NJS", "/XD") + $excludeDirs + @("/XF", "*.pyc", ".DS_Store", "Thumbs.db")
        & robocopy.exe @robocopyArgs 2>&1 | ForEach-Object { Write-Host $_ }
        $rc = $LASTEXITCODE
        if ($rc -ge 8) {
            Stop-WithError 12 "robocopy ist fehlgeschlagen (Exitcode $rc) beim Kopieren von '$Source' nach '$InstallDir'."
        }
        Write-Log "robocopy abgeschlossen (Exitcode $rc; 0-7 = erfolgreich)."
    }
    if (-not (Test-Path -LiteralPath (Join-Path $InstallDir "app\main.py"))) {
        Stop-WithError 12 "app\main.py fehlt nach dem Kopieren in '$InstallDir\app'. Installation unvollstaendig."
    }
    if (-not (Test-Path -LiteralPath (Join-Path $InstallDir "web\static"))) {
        Add-Warning "web\static fehlt in '$InstallDir' - Web-Oberflaeche / Avatar-Assets sind eventuell unvollstaendig."
    }
    if (-not (Test-Path -LiteralPath (Join-Path $InstallDir "assets\rig\atlas\atlas.json"))) {
        Add-Warning "assets\rig\atlas\atlas.json fehlt in '$InstallDir' - Avatar-Rig arbeitet eventuell nicht."
    }

    # --- FFmpeg ---------------------------------------------------------------
    Write-Log "--- FFmpeg ---"
    Refresh-PathFromRegistry
    $ffmpegSrc = Find-Ffmpeg
    if (-not $ffmpegSrc) {
        Write-Log "FFmpeg nicht gefunden - installiere Gyan.FFmpeg via winget ..."
        $wgCode = Invoke-Winget -WingetArgs @("install", "--id", "Gyan.FFmpeg", "--exact", "--silent", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity")
        Start-Sleep -Seconds 2
        Refresh-PathFromRegistry
        $ffmpegSrc = Find-Ffmpeg
        if (-not $ffmpegSrc) { Write-Log "winget Gyan.FFmpeg Exitcode: $wgCode" "WARN" }
    }
    if (-not $ffmpegSrc) {
        Stop-WithError 13 "FFmpeg nicht gefunden und konnte nicht via winget installiert werden. Bitte manuell installieren ('winget install --id Gyan.FFmpeg -e') oder ffmpeg.exe und ffprobe.exe nach '$BinDir' kopieren und den Installer erneut ausfuehren."
    }
    $ffmpegDst = Join-Path $BinDir "ffmpeg.exe"
    $ffprobeDst = Join-Path $BinDir "ffprobe.exe"
    try {
        if ($ffmpegSrc -ine $ffmpegDst) {
            Copy-Item -LiteralPath $ffmpegSrc -Destination $ffmpegDst -Force -ErrorAction Stop
        }
        $ffprobeSrc = Find-ToolExe -Name "ffprobe.exe" -HintPath $ffmpegSrc
        if ($ffprobeSrc) {
            if ($ffprobeSrc -ine $ffprobeDst) { Copy-Item -LiteralPath $ffprobeSrc -Destination $ffprobeDst -Force -ErrorAction Stop }
        } else {
            Add-Warning "ffprobe.exe nicht gefunden - ffmpeg.exe wurde nach '$BinDir' kopiert."
        }
    } catch {
        Stop-WithError 13 ("FFmpeg konnte nicht nach '$BinDir' kopiert werden: " + $_.Exception.Message)
    }
    $encRaw = & $ffmpegDst -hide_banner -encoders 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or -not $encRaw) {
        Stop-WithError 13 "ffmpeg.exe in '$BinDir' ist nicht ausfuehrbar (Exitcode $LASTEXITCODE)."
    }
    $hasNvenc = ($encRaw -match "h264_nvenc")
    $hasQsv = ($encRaw -match "h264_qsv")
    $hasAmf = ($encRaw -match "h264_amf")
    $hasX264 = ($encRaw -match "libx264")
    Write-Log ("FFmpeg bereit: $ffmpegDst (Quelle: $ffmpegSrc)")
    Write-Log ("Encoder: h264_nvenc=$hasNvenc h264_qsv=$hasQsv h264_amf=$hasAmf libx264=$hasX264")
    if (-not ($hasNvenc -or $hasQsv -or $hasAmf -or $hasX264)) {
        Add-Warning "FFmpeg meldet keinen bekannten H.264-Encoder (nvenc/qsv/amf/libx264) - Video-Encoding pruefen."
    }

    # --- Ollama ---------------------------------------------------------------
    Write-Log "--- Ollama / LLM ---"
    $tagsUrl = ([Uri]$OllamaBaseUrl).GetLeftPart([UriPartial]::Authority) + "/api/tags"
    $ollamaExe = Get-OllamaExe
    $ollamaInfo = Get-OllamaModels -TagsUrl $tagsUrl
    if ($null -eq $ollamaInfo) {
        $ollamaSvc = Get-Service -Name "Ollama" -ErrorAction SilentlyContinue
        if ($ollamaSvc -and $ollamaSvc.Status -ne "Running") {
            Write-Log "Ollama-Dienst gefunden, aber Status '$($ollamaSvc.Status)' - Startversuch ..."
            try {
                Start-Service -Name $ollamaSvc.Name -ErrorAction Stop
                for ($i = 0; $i -lt 10; $i++) {
                    Start-Sleep -Seconds 2
                    $ollamaInfo = Get-OllamaModels -TagsUrl $tagsUrl
                    if ($null -ne $ollamaInfo) { break }
                }
            } catch {
                Write-Log ("Ollama-Dienst konnte nicht gestartet werden: " + $_.Exception.Message) "WARN"
            }
        }
    }
    if ($null -eq $ollamaInfo) {
        Add-Warning "Ollama ist unter $tagsUrl nicht erreichbar. Visible AI startet trotzdem, LLM-Antworten funktionieren aber erst, wenn Ollama laeuft. Bitte Ollama starten und 'ollama pull $Model' ausfuehren (oder Installer erneut starten)."
    } else {
        $ollamaNames = @($ollamaInfo.Models)
        if ($ollamaNames.Count -gt 0) {
            Write-Log ("Ollama erreichbar unter $tagsUrl. Modelle: " + ($ollamaNames -join ", "))
        } else {
            Write-Log ("Ollama erreichbar unter $tagsUrl - noch keine Modelle geladen.")
        }
        if (Test-ModelInList -Names $ollamaNames -Wanted $Model) {
            Write-Log "Ollama-Modell '$Model' ist vorhanden."
        } elseif ($SkipOllamaPull) {
            Add-Warning "Ollama-Modell '$Model' fehlt (Pull wegen -SkipOllamaPull uebersprungen). Bitte 'ollama pull $Model' ausfuehren."
        } elseif (-not $ollamaExe) {
            Add-Warning "Ollama ist erreichbar, aber ollama.exe wurde nicht gefunden. Bitte 'ollama pull $Model' manuell ausfuehren."
        } else {
            Write-Log "Ollama-Modell '$Model' fehlt - starte 'ollama pull $Model' (kann je nach Verbindung einige Minuten dauern) ..."
            & $ollamaExe pull $Model 2>&1 | ForEach-Object { Write-Host $_ }
            $pullCode = $LASTEXITCODE
            $ollamaAfter = Get-OllamaModels -TagsUrl $tagsUrl
            $namesAfter = @()
            if ($null -ne $ollamaAfter) { $namesAfter = @($ollamaAfter.Models) }
            if ($pullCode -eq 0 -and (Test-ModelInList -Names $namesAfter -Wanted $Model)) {
                Write-Log "Ollama-Modell '$Model' erfolgreich geladen."
            } else {
                Add-Warning "ollama pull $Model war nicht erfolgreich (Exitcode $pullCode). Bitte manuell ausfuehren: ollama pull $Model"
            }
        }
    }

    # --- Default config -------------------------------------------------------
    Write-Log "--- Konfiguration ($DataDir) ---"
    $configPath = Join-Path $DataDir "config.json"
    $effectivePort = $Port
    if (Test-Path -LiteralPath $configPath) {
        Write-Log "Vorhandene Konfiguration wird beibehalten: $configPath"
        try {
            $existingCfg = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if (-not $PSBoundParameters.ContainsKey("Port")) {
                if ($existingCfg.server -and $existingCfg.server.port) { $effectivePort = [int]$existingCfg.server.port }
            }
            if ($existingCfg.llm -and $existingCfg.llm.model) { $Script:EffectiveModel = [string]$existingCfg.llm.model }
            Write-Log "Verwendeter Port laut config.json: $effectivePort, Modell: $($Script:EffectiveModel)"
        } catch {
            Write-Log ("Vorhandene config.json konnte nicht gelesen werden (wird nicht veraendert): " + $_.Exception.Message) "WARN"
        }
    } else {
        $cfgObject = [ordered]@{
            server = [ordered]@{
                host = "0.0.0.0"
                port = $Port
                public_base = ""
            }
            llm = [ordered]@{
                provider = "ollama"
                base_url = $OllamaBaseUrl
                model = $Model
                api_key = ""
                auto_start_lmstudio = $false
                external_consent = $false
                temperature = 0.7
                max_tokens = 260
                timeout = 120
            }
            personality = [ordered]@{
                voice = "piper:de_DE-thorsten-medium"
                voice_es = "piper:es_ES-davefx-medium"
            }
        }
        $cfgJson = $cfgObject | ConvertTo-Json -Depth 6
        Write-Utf8NoBom -Path $configPath -Text $cfgJson
        Write-Log "Windows-Standardkonfiguration geschrieben: $configPath (provider=ollama, base_url=$OllamaBaseUrl, model=$Model, port=$Port, auto_start_lmstudio=false, external_consent=false)"
    }
    if ($effectivePort -ne $Port) {
        $FirewallRuleName = "Visible AI (Mateo) HTTPS $effectivePort"
    }

    # --- WinSW ----------------------------------------------------------------
    Write-Log "--- WinSW ---"
    $winswExe = Join-Path $InstallDir "WinSW.exe"
    $localWinSw = Join-Path $PSScriptRoot "bin\WinSW-x64.exe"
    $winswSource = $null
    if (Test-Path -LiteralPath $localWinSw) {
        try {
            if ((Get-Sha256 -Path $localWinSw) -eq $ExpectedWinSwSha256) {
                $winswSource = $localWinSw
                Write-Log " Verwende mitgeliefertes WinSW 2.15.0: $localWinSw (SHA256 verifiziert)"
            } else {
                Write-Log "Mitgelieferte WinSW-x64.exe hat eine unerwartete SHA256-Pruefsumme - versuche Download ..." "WARN"
            }
        } catch {
            Write-Log ("Mitgelieferte WinSW-x64.exe nicht lesbar: " + $_.Exception.Message) "WARN"
        }
    }
    if (-not $winswSource) {
        $tmpWinSw = Join-Path $env:TEMP ("WinSW-x64-" + [Guid]::NewGuid().ToString("N") + ".exe")
        $Script:TempFiles.Add($tmpWinSw)
        $downloaded = $false
        try {
            $curl = Get-CurlExe
            if ($curl) {
                Write-Log "Lade WinSW 2.15.0 von $WinSwUrl ..."
                & $curl -f -s -S -L --retry 2 --max-time 240 -o $tmpWinSw $WinSwUrl 2>&1 | ForEach-Object { Write-Host $_ }
                if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $tmpWinSw)) { $downloaded = $true }
            } else {
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                Invoke-WebRequest -Uri $WinSwUrl -OutFile $tmpWinSw -UseBasicParsing -TimeoutSec 240 -ErrorAction Stop
                if (Test-Path -LiteralPath $tmpWinSw) { $downloaded = $true }
            }
        } catch {
            Write-Log ("WinSW-Download fehlgeschlagen: " + $_.Exception.Message) "WARN"
        }
        if ($downloaded -and (Test-Path -LiteralPath $tmpWinSw)) {
            $dlHash = Get-Sha256 -Path $tmpWinSw
            if ($dlHash -eq $ExpectedWinSwSha256) {
                $winswSource = $tmpWinSw
                Write-Log "WinSW 2.15.0 heruntergeladen und SHA256 verifiziert."
            } else {
                Write-Log "Heruntergeladene WinSW-x64.exe hat falsche SHA256 ($dlHash)." "WARN"
            }
        }
    }
    if (-not $winswSource) {
        Stop-WithError 14 "WinSW (WinSW-x64.exe, v2.15.0) konnte weder lokal verifiziert noch heruntergeladen werden. Bitte manuell von $WinSwUrl herunterladen und als '$localWinSw' ablegen, dann Installer erneut ausfuehren."
    }
    Copy-Item -LiteralPath $winswSource -Destination $winswExe -Force

    # --- Service XML ----------------------------------------------------------
    Write-Log "--- Dienstkonfiguration ---"
    $templatePath = Join-Path $PSScriptRoot "visible-ai-service.xml"
    if (-not (Test-Path -LiteralPath $templatePath)) {
        Stop-WithError 15 "Service-Template fehlt: $templatePath (muss im selben Ordner wie dieser Installer liegen)."
    }
    $machinePathForSvc = [Environment]::GetEnvironmentVariable("Path", "Machine")
    if (-not $machinePathForSvc) { $machinePathForSvc = "C:\Windows\System32;C:\Windows" }
    $servicePathValue = $BinDir + ";" + $machinePathForSvc
    $xmlText = [IO.File]::ReadAllText($templatePath, [Text.Encoding]::UTF8)
    $xmlText = $xmlText.Replace("{{VENV_PYTHON}}", [System.Security.SecurityElement]::Escape($VenvPython))
    $xmlText = $xmlText.Replace("{{INSTALL_DIR}}", [System.Security.SecurityElement]::Escape($InstallDir))
    $xmlText = $xmlText.Replace("{{DATA_DIR}}", [System.Security.SecurityElement]::Escape($DataDir))
    $xmlText = $xmlText.Replace("{{LOG_DIR}}", [System.Security.SecurityElement]::Escape($LogDir))
    $xmlText = $xmlText.Replace("{{HF_HOME}}", [System.Security.SecurityElement]::Escape($HfHome))
    $xmlText = $xmlText.Replace("{{PATH_WITH_BIN}}", [System.Security.SecurityElement]::Escape($servicePathValue))
    if ($xmlText -match "\{\{[A-Z_]+\}\}") {
        Stop-WithError 15 "Service-Template enthaelt noch nicht ersetzte Platzhalter."
    }
    $svcXmlPath = Join-Path $InstallDir "visible-ai-service.xml"
    Write-Utf8NoBom -Path $svcXmlPath -Text $xmlText
    try {
        [xml]$xmlCheck = $xmlText
        if (-not $xmlCheck.service.id) { throw "id fehlt" }
    } catch {
        Stop-WithError 15 ("Generierte visible-ai-service.xml ist ungueltig: " + $_.Exception.Message)
    }
    $winswXmlPath = Join-Path $InstallDir "WinSW.xml"
    if (Test-Path -LiteralPath $winswXmlPath) { Remove-Item -LiteralPath $winswXmlPath -Force }
    try {
        New-Item -ItemType HardLink -Path $winswXmlPath -Target $svcXmlPath -Force -ErrorAction Stop | Out-Null
    } catch {
        Copy-Item -LiteralPath $svcXmlPath -Destination $winswXmlPath -Force
    }
    Write-Log "Service-Konfiguration geschrieben: $svcXmlPath (WinSW.xml verweist darauf)"

    # --- Install service ------------------------------------------------------
    Push-Location $InstallDir
    try {
        & $winswExe install 2>&1 | ForEach-Object { Write-Host $_ }
        $svcInstallCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    if ($svcInstallCode -ne 0) {
        Stop-WithError 15 "WinSW 'install' fehlgeschlagen (Exitcode $svcInstallCode)."
    }
    & sc.exe config $ServiceName "start=" "auto" 2>&1 | ForEach-Object { Write-Host $_ }
    & sc.exe failure $ServiceName "reset=" "86400" "actions=" "restart/5000/restart/10000/restart/30000" 2>&1 | ForEach-Object { Write-Host $_ }
    & sc.exe failureflag $ServiceName "1" 2>&1 | Out-Null
    Write-Log "Dienst $ServiceName installiert (Starttyp Automatic, Recovery restart 5s/10s/30s)."

    # --- Watchdog + Backup scripts and config --------------------------------
    Write-Log "--- Watchdog / Backup ---"
    foreach ($scriptName in @("Watchdog.ps1", "Backup.ps1", "Restore-Backup.ps1")) {
        $srcScript = Join-Path $PSScriptRoot $scriptName
        if (Test-Path -LiteralPath $srcScript) {
            Copy-Item -LiteralPath $srcScript -Destination (Join-Path $ScriptsDir $scriptName) -Force
        } else {
            if ($scriptName -eq "Watchdog.ps1" -or $scriptName -eq "Backup.ps1") {
                Stop-WithError 17 "Skript fehlt im Paket: $srcScript"
            }
        }
    }
    $deployConfig = [ordered]@{
        ServiceName = $ServiceName
        InstallDir = $InstallDir
        DataDir = $DataDir
        LogDir = $LogDir
        BackupDir = $BackupDir
        StateDir = $StateDir
        Port = $effectivePort
        VenvPython = $VenvPython
        WinSW = $winswExe
        Model = $Script:EffectiveModel
        UpdatedAt = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    }
    Write-Utf8NoBom -Path (Join-Path $InstallDir "deploy-config.json") -Text ($deployConfig | ConvertTo-Json -Depth 5)

    try {
        Register-WatchdogTask -ScriptsDirectory $ScriptsDir -TargetLogDir $LogDir -TargetPort $effectivePort
        Register-BackupTask -ScriptsDirectory $ScriptsDir -TargetBackupDir $BackupDir
    } catch {
        Stop-WithError 17 ("Geplante Aufgaben konnten nicht registriert werden: " + $_.Exception.Message)
    }
    Write-Log "Geplante Aufgaben registriert: \VisibleAI\Watchdog (alle 5 Minuten, SYSTEM) und \VisibleAI\Backup (taeglich 03:30, SYSTEM)."

    # --- Firewall -------------------------------------------------------------
    Write-Log "--- Windows-Firewall ---"
    try {
        $existingRule = Get-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction SilentlyContinue
        if ($existingRule) { Remove-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction Stop }
        New-NetFirewallRule -DisplayName $FirewallRuleName -Description "Visible AI (Mateo) Companion-Server: eingehendes HTTPS nur in privaten und Domaenen-Netzwerken" -Direction Inbound -Action Allow -Protocol TCP -LocalPort $effectivePort -Profile Private,Domain -Enabled True -ErrorAction Stop | Out-Null
        Write-Log "Eigene eingehende Regel '$FirewallRuleName' erstellt (TCP $effectivePort, Profile Privat+Domaene, oeffentlich NICHT freigegeben). Andere Regeln wurden nicht veraendert."
    } catch {
        Add-Warning ("Firewall-Regel '$FirewallRuleName' konnte nicht erstellt werden: " + $_.Exception.Message + " - bitte manuell anlegen (TCP $effectivePort eingehend, Profile Privat + Domaene).")
    }

    # --- Energy settings (read-only) -----------------------------------------
    try {
        $scheme = (& powercfg.exe /getactivescheme 2>&1 | Out-String).Trim()
        Write-Log "Energieeinstellungen bleiben unveraendert (nichts geaendert). Aktives Schema: $scheme"
    } catch {
        Write-Log "Energieeinstellungen bleiben unveraendert (powercfg nicht lesbar)."
    }

    # --- Desktop shortcut -----------------------------------------------------
    $shortcutPath = $null
    try {
        $shortcutPath = Set-Shortcut -TargetPort $effectivePort
        Write-Log "Desktop-Verknuepfung erstellt: $shortcutPath"
    } catch {
        Add-Warning ("Desktop-Verknuepfung konnte nicht erstellt werden: " + $_.Exception.Message)
    }

    # --- Start service + health check ----------------------------------------
    Write-Log "--- Dienststart ---"
    try {
        Start-Service -Name $ServiceName -ErrorAction Stop
    } catch {
        Write-Log ("Start-Service meldete: " + $_.Exception.Message + " - pruefe Dienststatus ...") "WARN"
    }
    $healthUrl = "https://127.0.0.1:$effectivePort/api/health"
    Write-Log "Warte auf Health-Check: $healthUrl (max. 180 s) ..."
    $healthy = Wait-Health -Url $healthUrl -TimeoutSeconds 180
    if (-not $healthy) {
        $svcNow = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        $statusText = "unbekannt"
        if ($svcNow) { $statusText = [string]$svcNow.Status }
        Write-Log "Dienststatus: $statusText" "ERROR"
        foreach ($logName in @("WinSW.out.log", "WinSW.err.log")) {
            $lp = Join-Path $LogDir $logName
            if (Test-Path -LiteralPath $lp) {
                Write-Log ("Letzte Zeilen aus " + $lp + ":") "ERROR"
                try {
                    $tail = Get-Content -LiteralPath $lp -Tail 25 -ErrorAction SilentlyContinue
                    foreach ($tl in @($tail)) { Write-Log ("  | " + $tl) "ERROR" }
                } catch { }
            } else {
                Write-Log ("Logdatei nicht vorhanden: " + $lp) "WARN"
            }
        }
        Stop-WithError 16 "Dienst laeuft/startet, aber der Health-Check unter $healthUrl war nach 180 s nicht erfolgreich. Bitte Logs unter $LogDir pruefen und Installer ggf. erneut starten."
    }
    Write-Log "Health-Check erfolgreich: $healthUrl"

    # --- Voice check ----------------------------------------------------------
    Write-Log "--- Stimmen (Piper) ---"
    $deDir = Join-Path $InstallDir "assets\voices\de"
    $esDir = Join-Path $InstallDir "assets\voices\es"
    $deValid = @()
    $deInvalid = @()
    if (Test-Path -LiteralPath $deDir) {
        foreach ($f in @(Get-ChildItem -LiteralPath $deDir -Filter "*.onnx" -File -ErrorAction SilentlyContinue)) {
            $jsonPath = $f.FullName + ".json"
            if ($f.Length -ge 1000000 -and (Test-Path -LiteralPath $jsonPath)) {
                $deValid += $f.Name
            } else {
                $deInvalid += ("{0} ({1} Bytes)" -f $f.Name, $f.Length)
            }
        }
    }
    if ($deValid.Count -gt 0) {
        Write-Log ("Deutsche Piper-Stimme(n) gefunden: " + ($deValid -join ", "))
    } else {
        $extra = ""
        if ($deInvalid.Count -gt 0) { $extra = " Unbrauchbare/Platzhalter-Dateien: " + ($deInvalid -join ", ") + "." }
        $scriptDePath = Join-Path $Source "assets\voices\de"
        Add-Warning ("KEINE gueltige deutsche Piper-Stimme in '$deDir' gefunden (erwartet: echte .onnx-Modelldatei > 1 MB + gleichnamige .onnx.json, z.B. de_DE-thorsten-medium.onnx und de_DE-thorsten-medium.onnx.json)." + $extra + " Bitte die Modelldateien in '$scriptDePath' (Quellordner) bzw. direkt in '$deDir' ablegen und den Installer erneut ausfuehren. Bis dahin ist die deutsche Sprachausgabe nicht verfuegbar.")
    }
    $esValid = @()
    if (Test-Path -LiteralPath $esDir) {
        foreach ($f in @(Get-ChildItem -LiteralPath $esDir -Filter "*.onnx" -File -ErrorAction SilentlyContinue)) {
            if ($f.Length -ge 1000000 -and (Test-Path -LiteralPath ($f.FullName + ".json"))) { $esValid += $f.Name }
        }
    }
    if ($esValid.Count -gt 0) {
        Write-Log ("Spanische Piper-Stimme(n) gefunden: " + ($esValid -join ", "))
    } else {
        Add-Warning ("Keine gueltige spanische Piper-Stimme in '$esDir' gefunden (erwartet: echte .onnx-Datei > 1 MB + .onnx.json).")
    }
    $voskDir = Join-Path $InstallDir "assets\voices\vosk"
    $voskModels = @()
    if (Test-Path -LiteralPath $voskDir) {
        $voskModels = @(Get-ChildItem -LiteralPath $voskDir -Directory -Filter "vosk-model-*" -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
    }
    if ($voskModels.Count -gt 0) {
        Write-Log ("Vosk-Wake-Word-Modell(e) gefunden: " + ($voskModels -join ", "))
    } else {
        Add-Warning ("Keine Vosk-Wake-Word-Modelle unter '$voskDir' gefunden (erwartet: vosk-model-small-de-0.15 und vosk-model-small-es-0.42). Die Sprachsteuerung per Wake Word ist dann nicht verfuegbar; der Rest von Visible AI funktioniert.")
    }

    # --- Final summary --------------------------------------------------------
    $lanIps = @()
    try {
        $lanIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop | Where-Object { $_.IPAddress -ne "127.0.0.1" -and $_.IPAddress -notlike "169.254.*" -and $_.IPAddress -notlike "100.*" } | ForEach-Object { [string]$_.IPAddress } | Select-Object -Unique)
    } catch { }
    $tailscaleIps = @()
    try {
        $ts = Get-Command tailscale.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($ts) {
            $tsOut = & $ts.Source ip -4 2>$null
            if ($LASTEXITCODE -eq 0 -and $tsOut) { $tailscaleIps += ([string]($tsOut | Select-Object -First 1)).Trim() }
        }
    } catch { }
    try {
        $cgnat = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop | Where-Object { $_.IPAddress -match "^100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\." } | ForEach-Object { [string]$_.IPAddress })
        foreach ($ip in $cgnat) { if ($tailscaleIps -notcontains $ip) { $tailscaleIps += $ip } }
    } catch { }

    Write-Host ""
    Write-Host "======================================================================"
    Write-Host " Visible AI (Mateo) - Installation abgeschlossen"
    Write-Host "======================================================================"
    Write-Host (" Admin-Konsole (lokal):  https://127.0.0.1:{0}/admin" -f $effectivePort)
    Write-Host (" App (lokal):            https://127.0.0.1:{0}/" -f $effectivePort)
    foreach ($ip in $lanIps) {
        Write-Host (" LAN:                    https://{0}:{1}/" -f $ip, $effectivePort)
    }
    foreach ($ip in $tailscaleIps) {
        Write-Host (" Tailscale:              https://{0}:{1}/  (CA-Zertifikat enthaelt diese IP ggf. erst nach Neustart des Dienstes/erneutem Installer-Lauf)" -f $ip, $effectivePort)
    }
    Write-Host (" Pairing:                In der Admin-Konsole anmelden (Token in {0}) und dort ein Geraet koppeln (Pairing-Code/QR). Der Token ist geheim - nicht weitergeben." -f $configPath.Replace("config.json", "secrets.json"))
    Write-Host (" CA-Zertifikat (iPhone): {0}  (wird beim ersten Start erzeugt; auf dem iPhone installieren und unter Einstellungen -> Allgemein -> Info -> Zertifikatsvertrauen aktivieren)" -f (Join-Path $DataDir "certs\ca.crt"))
    Write-Host (" Dienst:                 Windows-Dienst '{0}' (Autostart, WinSW + sc.exe recovery)" -f $ServiceName)
    Write-Host (" Modell:                 {0} (Ollama: {1})" -f $Script:EffectiveModel, $OllamaBaseUrl)
    Write-Host (" Watchdog:               Aufgabe \VisibleAI\Watchdog alle 5 Minuten -> {0}" -f (Join-Path $LogDir "Watchdog.log"))
    Write-Host (" Backup:                 Aufgabe \VisibleAI\Backup taeglich 03:30 -> {0}\visible-ai-YYYYMMDD-HHMMSS.zip (Aufbewahrung 14 Tage)" -f $BackupDir)
    Write-Host (" Logs:                   {0}" -f $LogDir)
    Write-Host ("                         Install.log, WinSW.out.log, WinSW.err.log, Watchdog.log, Backup.log, data\logs\...")
    Write-Host (" Konfiguration:          {0} (vorhandene Datei wird nie ueberschrieben)" -f $configPath)
    if ($shortcutPath) { Write-Host (" Desktop:                'Mateo Admin' ({0})" -f $shortcutPath) }
    Write-Host (" Deinstallation:         powershell -ExecutionPolicy Bypass -File `"{0}`" (Daten bleiben erhalten; -PurgeData loescht zusaetzlich data, Backups und Logs)" -f (Join-Path $InstallDir "deploy\windows\Uninstall-VisibleAI.ps1"))
    if ($Script:Warnings.Count -gt 0) {
        Write-Host ""
        Write-Host " HINWEISE / WARNUNGEN:"
        foreach ($w in $Script:Warnings) { Write-Host ("  - " + $w) }
    }
    Write-Host "======================================================================"
    Write-Host " Exitcode: 0"
    Write-Log "Installation erfolgreich abgeschlossen."
    $exitCode = 0
} catch {
    if ($Script:FailCode -ne 0) {
        $exitCode = $Script:FailCode
    } else {
        $lineInfo = ""
        try { $lineInfo = " (Zeile " + $_.InvocationInfo.ScriptLineNumber + ")" } catch { }
        Write-Log ("Unerwarteter Fehler: " + $_.Exception.Message + $lineInfo) "ERROR"
        $exitCode = 1
    }
    Write-Host ""
    Write-Host ("Installation fehlgeschlagen - Exitcode {0}. Details: {1}" -f $exitCode, $Script:InstallLog)
} finally {
    foreach ($tmp in $Script:TempFiles) {
        try { if ($tmp -and (Test-Path -LiteralPath $tmp)) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue } } catch { }
    }
    if ($Script:TranscriptOk) {
        try { Stop-Transcript | Out-Null } catch { }
    }
}
exit $exitCode
