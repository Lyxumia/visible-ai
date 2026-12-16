param(
  [Parameter(Mandatory=$true)][ValidateSet('ollama','llamacpp')][string]$Backend,
  [Parameter(Mandatory=$true)][string]$OutJson,
  [string]$Repo = 'C:\Temp\mateo_night_code',
  [string]$Model = ''
)
$ErrorActionPreference = 'Continue'
$py = 'C:\Program Files\VisibleAI\.venv\Scripts\python.exe'
$bench = Join-Path $Repo 'tools\bench_windows_llm.py'
$sampler = Join-Path $Repo 'tools\bench_windows_sampler.ps1'
$csv = [System.IO.Path]::ChangeExtension($OutJson, '.sampler.csv')
$stop = [System.IO.Path]::ChangeExtension($OutJson, '.sampler.stop')
$meta = [System.IO.Path]::ChangeExtension($OutJson, '.meta.txt')
if (Test-Path $stop) { Remove-Item $stop -Force }
if (Test-Path $csv) { Remove-Item $csv -Force }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:VISIBLE_DATA = 'C:\Temp\mateo_bench_data'
New-Item -ItemType Directory -Force -Path $env:VISIBLE_DATA | Out-Null

$server = $null
$job = $null
$baseUrl = ''
$model = $Model
try {
  if ($Backend -eq 'llamacpp') {
    # Never kill by process name: Ollama's production runner may also be named llama-server.
    # Refuse to start if our dedicated benchmark port is already occupied instead.
    $occupied = Get-NetTCPConnection -LocalPort 8081 -State Listen -ErrorAction SilentlyContinue
    if ($occupied) { throw 'port 8081 is already in use; refusing to interfere with another process' }
    $llamaArgs = @(
      '-m', 'C:\Temp\gguf\qwen15-q8.gguf',
      '--host', '127.0.0.1', '--port', '8081',
      '-c', '2048', '-t', '4', '-b', '512', '-ub', '512', '-np', '1',
      '--temp', '0.35', '--top-p', '0.85', '--top-k', '30', '--repeat-penalty', '1.12'
    )
    $logOut = 'C:\Temp\llama_server_bench.out'
    $logErr = 'C:\Temp\llama_server_bench.err'
    $server = Start-Process -FilePath 'C:\Temp\llama-cpp\llama-server.exe' -ArgumentList $llamaArgs -PassThru -WindowStyle Hidden -RedirectStandardOutput $logOut -RedirectStandardError $logErr
    $ok = $false
    for ($i = 0; $i -lt 120; $i++) {
      Start-Sleep -Seconds 1
      try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8081/health' -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $ok = $true; break }
      } catch {}
    }
    if (-not $ok) { throw 'llama-server did not become healthy' }
    $mods = @()
    try {
      $mods = (Get-Process -Id $server.Id -ErrorAction SilentlyContinue).Modules |
        Where-Object { $_.ModuleName -match 'ggml|llama|omp' } |
        ForEach-Object { $_.ModuleName }
    } catch {}
    @(
      "backend=llamacpp",
      "exe=C:\Temp\llama-cpp\llama-server.exe",
      "args=$($llamaArgs -join ' ')",
      "modules=$($mods -join ',')",
      "health_seconds=$i"
    ) | Set-Content -Path $meta -Encoding UTF8
    $baseUrl = 'http://127.0.0.1:8081'
    if (-not $model) { $model = 'qwen' }
  } else {
    @('backend=ollama', 'base_url=http://127.0.0.1:11434') | Set-Content -Path $meta -Encoding UTF8
    $baseUrl = 'http://127.0.0.1:11434'
    if (-not $model) { $model = 'qwen2.5:1.5b-instruct-q8_0' }
  }

  $job = Start-Job -ScriptBlock {
    param($s, $c, $st)
    & powershell -NoProfile -ExecutionPolicy Bypass -File $s -CsvPath $c -StopPath $st
  } -ArgumentList $sampler, $csv, $stop
  Start-Sleep -Milliseconds 800

  $label = if ($Backend -eq 'llamacpp') { 'llama.cpp direct (ggml-cpu, qwen15-q8.gguf)' } else { "Ollama native ($model)" }
  & $py $bench --backend $Backend --base-url $baseUrl --model $model --label $label --repo $Repo --out $OutJson --sampler-csv $csv 2>&1 | ForEach-Object { Write-Output $_ }
  $rc = $LASTEXITCODE
  Write-Output ("BENCH_EXIT=" + $rc)
  Write-Output ("OUT=" + $OutJson)
} catch {
  Write-Output ("BENCH_FAILED: " + $_.Exception.Message)
} finally {
  New-Item -ItemType File -Force -Path $stop | Out-Null
  if ($job) { Wait-Job $job -Timeout 5 | Out-Null; Remove-Job $job -Force -ErrorAction SilentlyContinue }
  if ($Backend -eq 'llamacpp' -and $server) {
    try { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue } catch {}
  }
  if (Test-Path $meta) { Get-Content $meta | ForEach-Object { Write-Output ("META " + $_) } }
}
