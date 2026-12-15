#requires -Version 5.1
<#
.SYNOPSIS
    Visible AI (Mateo) - Watchdog fuer den Windows-Dienst "VisibleAI".

.DESCRIPTION
    Wird von der geplanten Aufgabe \VisibleAI\Watchdog alle 5 Minuten als SYSTEM ausgefuehrt.
      - prueft https://127.0.0.1:<Port>/api/health (Zertifikat selbstsigniert, daher curl.exe -k)
      - startet den Dienst, falls er nicht laeuft; installiert ihn via WinSW neu, falls er fehlt
      - startet den Dienst neu, wenn der Health-Check trotz laufendem Dienst fehlschlaegt
        (ausser der Dienst laeuft erst seit weniger als 120 Sekunden)
      - protokolliert RAM- und CPU-Werte der Python-Prozesse aus der Visible-AI-venv
      - schreibt nach <LogDir>\Watchdog.log und rotiert die Datei bei 5 MB (max. 3 alte Dateien)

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
    WinSW = (Join-Path $BaseInstallDir "WinSW.exe")
}
if (Test-Path -LiteralPath $CfgPath) {
    try {
        $loaded = Get-Content -LiteralPath $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($prop in $loaded.PSObject.Properties) {
            if ($null -ne $prop.Value -and ([string]$prop.Value) -ne "") { $Cfg[$prop.Name] = $prop.Value }
        }
    } catch { }
}

$LogDir = [string]$Cfg.LogDir
if (-not (Test-Path -LiteralPath $LogDir)) {
    try { New-Item -ItemType Directory -Force -Path $LogDir | Out-Null } catch { $LogDir = $env:TEMP }
}
$LogFile = Join-Path $LogDir "Watchdog.log"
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

function Write-WdLog {
    param([string]$Message, [string]$Level = "INFO")
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message
    Rotate-LogFile -Path $LogFile -MaxBytes $MaxLogBytes -Keep $KeepRotations
    try { [IO.File]::AppendAllText($LogFile, $line + "`r`n", $Utf8NoBom) } catch { }
    Write-Host $line
}

function Test-Health {
    param([string]$Url)
    $curl = Join-Path $env:SystemRoot "System32\curl.exe"
    if (-not (Test-Path -LiteralPath $curl)) {
        $cmd = Get-Command curl.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd) { $curl = $cmd.Source } else { return $false }
    }
    try {
        $raw = & $curl -k -s -o NUL -w "%{http_code}" --max-time 8 $Url 2>$null
        $code = ""
        if ($raw) { $code = [string]($raw | Select-Object -First 1) }
        return ($code.Trim() -eq "200")
    } catch {
        return $false
    }
}

$ServiceName = [string]$Cfg.ServiceName
$Port = [int]$Cfg.Port
$HealthUrl = "https://127.0.0.1:$Port/api/health"
$WinSwExe = [string]$Cfg.WinSW
if (-not (Test-Path -LiteralPath $WinSwExe)) { $WinSwExe = Join-Path ([string]$Cfg.InstallDir) "WinSW.exe" }
$VenvPython = [string]$Cfg.VenvPython
$exitCode = 0

try {
    $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue

    # 1. Service missing -> try to re-install with WinSW
    if (-not $svc) {
        Write-WdLog "Dienst $ServiceName nicht gefunden - versuche Neuinstallation ueber WinSW ..." "WARN"
        $winswCfg = Join-Path ([string]$Cfg.InstallDir) "WinSW.xml"
        if ((Test-Path -LiteralPath $WinSwExe) -and (Test-Path -LiteralPath $winswCfg)) {
            $out = (& $WinSwExe install 2>&1 | Out-String).Trim()
            Write-WdLog ("WinSW install: " + $out)
            & sc.exe config $ServiceName "start=" "auto" | Out-Null
            & sc.exe failure $ServiceName "reset=" "86400" "actions=" "restart/5000/restart/10000/restart/30000" | Out-Null
            Start-Sleep -Seconds 2
            $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        } else {
            Write-WdLog ("WinSW.exe oder WinSW.xml fehlt in '" + [string]$Cfg.InstallDir + "' - bitte Install-VisibleAI.ps1 erneut ausfuehren.") "ERROR"
        }
        if (-not $svc) {
            throw "Dienst $ServiceName ist nicht vorhanden und konnte nicht neu installiert werden."
        }
    }

    # 2. Service not running -> start
    if ($svc.Status -ne "Running") {
        Write-WdLog "Dienst $ServiceName ist nicht aktiv (Status: $($svc.Status)) - Startversuch ..." "WARN"
        try {
            Start-Service -Name $ServiceName -ErrorAction Stop
        } catch {
            Write-WdLog ("Start-Service fehlgeschlagen: " + $_.Exception.Message) "ERROR"
        }
        Start-Sleep -Seconds 8
    }

    # 3. Health check
    $healthy = Test-Health -Url $HealthUrl
    if ($healthy) {
        Write-WdLog "OK: Health-Check erfolgreich ($HealthUrl)"
    } else {
        Write-WdLog "Health-Check fehlgeschlagen ($HealthUrl) - pruefe Dienststatus ..." "WARN"
        $svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if (-not $svc) {
            Write-WdLog "Dienst $ServiceName ist verschwunden." "ERROR"
            $exitCode = 1
        } elseif ($svc.Status -ne "Running") {
            Write-WdLog "Dienststatus ist '$($svc.Status)' - erneuter Startversuch ..." "WARN"
            try {
                Start-Service -Name $ServiceName -ErrorAction Stop
                Start-Sleep -Seconds 12
            } catch {
                Write-WdLog ("Start fehlgeschlagen: " + $_.Exception.Message) "ERROR"
                $exitCode = 1
            }
            if (Test-Health -Url $HealthUrl) {
                Write-WdLog "OK: Health-Check nach Start erfolgreich."
            } else {
                Write-WdLog "Health-Check nach Start weiterhin fehlgeschlagen." "ERROR"
                $exitCode = 1
            }
        } else {
            # Running but unhealthy: check uptime to avoid restart loops during slow startup
            $uptimeSec = 99999.0
            try {
                $wmiSvc = Get-CimInstance Win32_Service -Filter "Name='$ServiceName'" -ErrorAction Stop
                if ($wmiSvc -and $wmiSvc.ProcessId -gt 0) {
                    $wrapperProc = Get-Process -Id $wmiSvc.ProcessId -ErrorAction Stop
                    $uptimeSec = ((Get-Date) - $wrapperProc.StartTime).TotalSeconds
                }
            } catch { }
            if ($uptimeSec -lt 120) {
                Write-WdLog ("Dienst laeuft erst seit " + [int]$uptimeSec + " s - noch kein Neustart, gebe dem Start Zeit.") "WARN"
            } else {
                Write-WdLog ("Dienst laeuft seit " + [int]$uptimeSec + " s, aber Health-Check schlaegt fehl - Neustart ...") "WARN"
                try {
                    Restart-Service -Name $ServiceName -Force -ErrorAction Stop
                    Start-Sleep -Seconds 12
                } catch {
                    Write-WdLog ("Neustart fehlgeschlagen: " + $_.Exception.Message) "ERROR"
                    $exitCode = 1
                }
                if (Test-Health -Url $HealthUrl) {
                    Write-WdLog "OK: Health-Check nach Neustart erfolgreich."
                } else {
                    Write-WdLog "Health-Check nach Neustart weiterhin fehlgeschlagen." "ERROR"
                    $exitCode = 1
                }
            }
        }
    }

    # 4. Process metrics (RAM / CPU) of Visible AI python processes
    try {
        $cimProcs = @()
        if (Test-Path -LiteralPath $VenvPython) {
            $cimProcs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -ieq $VenvPython) })
        }
        if ($cimProcs.Count -eq 0) {
            Write-WdLog "Prozessmetrik: kein laufender python.exe-Prozess aus '$VenvPython' gefunden." "WARN"
        } else {
            foreach ($cp in $cimProcs) {
                try {
                    $p = Get-Process -Id $cp.ProcessId -ErrorAction Stop
                    $wsMb = [math]::Round($p.WorkingSet64 / 1MB, 1)
                    $privMb = [math]::Round($p.PrivateMemorySize64 / 1MB, 1)
                    $cpuSec = 0.0
                    try { $cpuSec = [math]::Round([double]$p.CPU, 1) } catch { }
                    Write-WdLog ("Prozessmetrik: PID=" + $p.Id + " RAM_WorkingSet=" + $wsMb + " MB RAM_Private=" + $privMb + " MB CPU_Zeit=" + $cpuSec + " s")
                } catch {
                    Write-WdLog ("Prozessmetrik: PID=" + $cp.ProcessId + " nicht mehr lesbar.") "WARN"
                }
            }
        }
    } catch {
        Write-WdLog ("Prozessmetrik fehlgeschlagen: " + $_.Exception.Message) "WARN"
    }
} catch {
    Write-WdLog ("Watchdog-Fehler: " + $_.Exception.Message) "ERROR"
    $exitCode = 1
}

exit $exitCode
