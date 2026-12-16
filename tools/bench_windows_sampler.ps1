param(
  [string]$CsvPath,
  [string]$StopPath
)
$ErrorActionPreference = 'Continue'
"ts,cpu_total,free_mb,proc_ws_mb,proc_cpu_s,proc_count" | Set-Content -Path $CsvPath -Encoding ASCII
$inv = [Globalization.CultureInfo]::InvariantCulture
while (-not (Test-Path $StopPath)) {
  try {
    $cpu = 0.0
    try {
      $pp = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction SilentlyContinue
      if ($pp) { $cpu = [double]$pp.PercentProcessorTime }
    } catch { $cpu = 0.0 }
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
    $free = if ($os) { [double]$os.FreePhysicalMemory / 1024.0 } else { 0.0 }
    $ws = 0.0
    $cpuSum = 0.0
    $count = 0
    $procs = Get-Process -ErrorAction SilentlyContinue | Where-Object {
      $_.ProcessName -match 'ollama|llama' -and $_.ProcessName -notmatch 'WinSW'
    }
    foreach ($p in $procs) {
      $ws += [double]$p.WorkingSet64 / 1MB
      $cpuSum += [double]$p.CPU
      $count += 1
    }
    $ts = [math]::Round(([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds, 2)
    $vals = @($cpu, $free, $ws, $cpuSum) | ForEach-Object { ([double]$_).ToString('F1', $inv) }
    ("{0},{1},{2}" -f $ts.ToString('F2', $inv), ($vals -join ','), $count) | Add-Content -Path $CsvPath -Encoding ASCII
  } catch {}
  Start-Sleep -Milliseconds 1000
}
