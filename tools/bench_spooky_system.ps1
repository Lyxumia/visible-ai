param(
  [int]$StressSeconds = 60,
  [string]$OutFile = '',
  [switch]$Fast
)
if(-not $OutFile){ $OutFile = Join-Path $env:TEMP 'spooky_system_bench_result.json' }
$ErrorActionPreference = 'Stop'
$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8
$utf8 = New-Object Text.UTF8Encoding($false)

$csharp = @'
using System;
using System.Diagnostics;
using System.Threading;

public static class SpookyCpuBench {
    static volatile bool running;
    static int threadsDone;
    static int threadCount;
    static long totalOps;
    public static void StartLoad(int threads) {
        running = true; threadsDone = 0; threadCount = threads; totalOps = 0;
        for (int i = 0; i < threads; i++) {
            int idx = i;
            Thread t = new Thread(delegate() {
                ulong x = (ulong)(idx + 1) * 0x9E3779B97F4A7C15UL + 0x1234567UL;
                long ops = 0;
                while (running) {
                    for (int k = 0; k < 20000; k++) {
                        x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
                        ulong v = x * 2685821657736338717UL;
                        if ((v & 0xFFUL) == 0x5AUL) ops++;
                    }
                    ops += 20000;
                }
                Interlocked.Add(ref totalOps, ops);
                Interlocked.Increment(ref threadsDone);
            });
            t.IsBackground = true;
            t.Priority = ThreadPriority.Normal;
            t.Start();
        }
    }
    public static void StopLoad() { running = false; while (threadsDone < threadCount) Thread.Sleep(2); }
    public static long TotalOps() { return totalOps; }

    public static double FixedOps(int threads, long iterationsEach) {
        long total = 0; object gate = new object();
        Stopwatch sw = Stopwatch.StartNew();
        Thread[] ts = new Thread[threads];
        for (int i = 0; i < threads; i++) {
            int idx = i;
            ts[i] = new Thread(delegate() {
                ulong x = (ulong)(idx + 7) * 0x9E3779B97F4A7C15UL + 1UL;
                long ops = 0; ulong sink = 0;
                for (long n = 0; n < iterationsEach; n++) {
                    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
                    ulong v = x * 2685821657736338717UL;
                    sink ^= v; ops++;
                }
                if (sink == 0xDEADBEEFUL) ops++;
                lock (gate) { total += ops; }
            });
            ts[i].Priority = ThreadPriority.Normal;
            ts[i].Start();
        }
        foreach (Thread t in ts) t.Join();
        sw.Stop();
        return (total / 1e6) / sw.Elapsed.TotalSeconds; // million ops/s
    }
}

public static unsafe class SpookyMemBench {
    static ulong sink;
    public static double ReadGBs(byte[] buf, int reps) {
        Stopwatch sw = Stopwatch.StartNew(); ulong acc = 0;
        fixed (byte* p0 = buf) {
            for (int r = 0; r < reps; r++) {
                ulong* p = (ulong*)p0;
                int n = buf.Length / 8;
                for (int i = 0; i < n; i++) acc ^= p[i];
            }
        }
        sw.Stop(); sink = acc;
        return ((double)buf.Length * reps) / sw.Elapsed.TotalSeconds / 1e9;
    }
    public static double WriteGBs(byte[] buf, int reps) {
        Stopwatch sw = Stopwatch.StartNew(); ulong v = 0x9E3779B97F4A7C15UL;
        fixed (byte* p0 = buf) {
            for (int r = 0; r < reps; r++) {
                ulong* p = (ulong*)p0;
                int n = buf.Length / 8;
                for (int i = 0; i < n; i++) { p[i] = v + (ulong)i; }
            }
        }
        sw.Stop(); sink = v + buf[0];
        return ((double)buf.Length * reps) / sw.Elapsed.TotalSeconds / 1e9;
    }
    public static double CopyGBs(byte[] src, byte[] dst, int reps) {
        Stopwatch sw = Stopwatch.StartNew();
        for (int r = 0; r < reps; r++) {
            Buffer.BlockCopy(src, 0, dst, 0, src.Length);
            sink += src[r % src.Length];
        }
        sw.Stop();
        return (2.0 * src.Length * reps) / sw.Elapsed.TotalSeconds / 1e9;
    }
    public static unsafe double MultiReadGBs(byte[][] bufs, int reps) {
        Stopwatch sw = Stopwatch.StartNew();
        Thread[] ts = new Thread[bufs.Length];
        long totalBytes = 0;
        for (int i = 0; i < bufs.Length; i++) {
            byte[] b = bufs[i]; totalBytes += b.Length;
            ts[i] = new Thread(delegate() {
                ulong acc = 0;
                fixed (byte* p0 = b) {
                    for (int r = 0; r < reps; r++) {
                        ulong* p = (ulong*)p0;
                        int n = b.Length / 8;
                        for (int k = 0; k < n; k++) acc ^= p[k];
                    }
                }
                sink += acc;
            });
            ts[i].Priority = ThreadPriority.Normal;
        }
        foreach (Thread t in ts) t.Start();
        foreach (Thread t in ts) t.Join();
        sw.Stop();
        return ((double)totalBytes * reps) / sw.Elapsed.TotalSeconds / 1e9;
    }
    public static double MultiCopyGBs(byte[][] srcs, byte[][] dsts, int reps) {
        Stopwatch sw = Stopwatch.StartNew();
        Thread[] ts = new Thread[srcs.Length];
        long totalBytes = 0;
        for (int i = 0; i < srcs.Length; i++) {
            byte[] s = srcs[i]; byte[] d = dsts[i]; totalBytes += s.Length;
            ts[i] = new Thread(delegate() {
                for (int r = 0; r < reps; r++) Buffer.BlockCopy(s, 0, d, 0, s.Length);
            });
            ts[i].Priority = ThreadPriority.Normal;
        }
        foreach (Thread t in ts) t.Start();
        foreach (Thread t in ts) t.Join();
        sw.Stop();
        return (2.0 * totalBytes * reps) / sw.Elapsed.TotalSeconds / 1e9;
    }
}
'@

$cp = New-Object System.CodeDom.Compiler.CompilerParameters
$cp.CompilerOptions = '/unsafe'
$cp.ReferencedAssemblies.Add('System.dll') | Out-Null
$cp.ReferencedAssemblies.Add('System.Core.dll') | Out-Null
Add-Type -TypeDefinition $csharp -Language CSharp -CompilerParameters $cp | Out-Null
function Median($vals) {
  $a = $vals | Sort-Object
  if($a.Count -eq 0){ return $null }
  if($a.Count % 2 -eq 1){ return [double]$a[[int]($a.Count/2)] }
  return ([double]$a[$a.Count/2 - 1] + [double]$a[$a.Count/2]) / 2.0
}
function RoundN($v,$n=2){ if($null -eq $v){ return $null }; return [math]::Round([double]$v,$n) }

function Sample-Cpu {
  $p = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation | Where-Object { $_.Name -eq '_Total' } | Select-Object -First 1
  $t = Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | Select-Object -First 1
  $tempC = $null
  if($t -and $t.CurrentTemperature){ $tempC = ($t.CurrentTemperature / 10.0) - 273.15 }
  $perf = $null; $time = $null; $freqMHz = $null
  if($p){
    $perf = [double]$p.PercentProcessorPerformance
    $time = [double]$p.PercentProcessorTime
    $freqMHz = 2000.0 * $perf / 100.0
  }
  return [pscustomobject]@{ perfPct = RoundN $perf 1; timePct = RoundN $time 1; estMHz = RoundN $freqMHz 0; tempC = RoundN $tempC 1 }
}

Write-Output "START $(Get-Date -Format o)"
$result = [ordered]@{
  meta = [ordered]@{ timestamp = (Get-Date -Format o); host = $env:COMPUTERNAME; stressSeconds = $StressSeconds; fast = [bool]$Fast }
  idle = $null
  singleThread = $null
  multiThread = $null
  memory = $null
  stress = $null
  loadCpuTop = $null
}
$result.meta.powerScheme = ((powercfg /getactivescheme) -join ' ').Trim()
$result.meta.memory = Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize, FreePhysicalMemory | ForEach-Object { [ordered]@{ totalMB = [math]::Round($_.TotalVisibleMemorySize/1024,0); freeMB = [math]::Round($_.FreePhysicalMemory/1024,0) } }
$result.meta.snapshotActive = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'voice_conversation_bench|bench_|probe' } | Select-Object ProcessId,Name,CommandLine | ForEach-Object { [ordered]@{ pid=$_.ProcessId; name=$_.Name; cmd=($_.CommandLine -replace '\s+',' ') } })

Write-Output "IDLE sampling 8s"
$idleSamples = @(); for($i=0;$i -lt 8;$i++){ $idleSamples += Sample-Cpu; Start-Sleep -Milliseconds 1000 }
$result.idle = [ordered]@{
  avgTimePct = RoundN (($idleSamples | Measure-Object timePct -Average).Average) 1
  avgPerfPct = RoundN (($idleSamples | Measure-Object perfPct -Average).Average) 1
  tempC = RoundN (($idleSamples | Measure-Object tempC -Average).Average) 1
}

Write-Output "SINGLE-THREAD CPU"
$single = @(); for($i=0;$i -lt 3;$i++){ $single += [SpookyCpuBench]::FixedOps(1, 120000000) }
$result.singleThread = [ordered]@{ runsMops = ($single | ForEach-Object { RoundN $_ 2 }); medianMops = RoundN (Median $single) 2 }

Write-Output "MULTI-THREAD CPU (4 threads fixed burst)"
$multi = @(); for($i=0;$i -lt 3;$i++){ $multi += [SpookyCpuBench]::FixedOps(4, 120000000) }
$result.multiThread = [ordered]@{ runsMops = ($multi | ForEach-Object { RoundN $_ 2 }); medianMops = RoundN (Median $multi) 2 }

Write-Output "MEMORY bandwidth (128MB)"
$src = New-Object byte[] (128MB); $dst = New-Object byte[] (128MB)
(New-Object Random 42).NextBytes($src)
$read = @(); $write = @(); $copy = @()
for($i=0;$i -lt 3;$i++){ $read += [SpookyMemBench]::ReadGBs($src, 2) }
for($i=0;$i -lt 3;$i++){ $write += [SpookyMemBench]::WriteGBs($dst, 2) }
for($i=0;$i -lt 3;$i++){ $copy += [SpookyMemBench]::CopyGBs($src, $dst, 2) }
$mtSrc = @(); $mtDst = @()
for($i=0;$i -lt 4;$i++){ $b = New-Object byte[] (64MB); (New-Object Random (100+$i)).NextBytes($b); $mtSrc += ,$b; $d = New-Object byte[] (64MB); $mtDst += ,$d }
$mread = @(); $mcopy = @()
for($i=0;$i -lt 2;$i++){ $mread += [SpookyMemBench]::MultiReadGBs([byte[][]]$mtSrc, 2) }
for($i=0;$i -lt 2;$i++){ $mcopy += [SpookyMemBench]::MultiCopyGBs([byte[][]]$mtSrc, [byte[][]]$mtDst, 2) }
$result.memory = [ordered]@{
  readGBs = [ordered]@{ runs=($read | ForEach-Object { RoundN $_ 2 }); median=RoundN (Median $read) 2 }
  writeGBs = [ordered]@{ runs=($write | ForEach-Object { RoundN $_ 2 }); median=RoundN (Median $write) 2 }
  copyGBs = [ordered]@{ runs=($copy | ForEach-Object { RoundN $_ 2 }); median=RoundN (Median $copy) 2 }
  read4ThreadGBs = [ordered]@{ runs=($mread | ForEach-Object { RoundN $_ 2 }); median=RoundN (Median $mread) 2 }
  copy4ThreadGBs = [ordered]@{ runs=($mcopy | ForEach-Object { RoundN $_ 2 }); median=RoundN (Median $mcopy) 2 }
}

if(-not $Fast){
  Write-Output "SUSTAINED 4-THREAD STRESS ${StressSeconds}s + sampling"
  $beforeProcs = Get-Process | Select-Object Id,Name,CPU
  [SpookyCpuBench]::StartLoad(4)
  $samples = @()
  $sw = [System.Diagnostics.Stopwatch]::StartNew()
  while($sw.Elapsed.TotalSeconds -lt $StressSeconds){
    $s = Sample-Cpu
    $s | Add-Member -NotePropertyName t -NotePropertyValue ([math]::Round($sw.Elapsed.TotalSeconds,1))
    $samples += $s
    Start-Sleep -Milliseconds 900
  }
  [SpookyCpuBench]::StopLoad()
  $ops = [SpookyCpuBench]::TotalOps()
  $secs = $sw.Elapsed.TotalSeconds
  $afterProcs = Get-Process | Select-Object Id,Name,CPU
  $deltas = foreach($p in $afterProcs){ $old = $beforeProcs | Where-Object { $_.Id -eq $p.Id } | Select-Object -First 1; if($old -and $p.CPU -ne $null -and $old.CPU -ne $null -and $old.CPU -gt 0 -and $p.CPU -ge $old.CPU){ [pscustomobject]@{ name=$p.Name; id=$p.Id; deltaSec=[math]::Round($p.CPU-$old.CPU,1) } } }
  $result.loadCpuTop = @($deltas | Sort-Object deltaSec -Descending | Select-Object -First 10 | ForEach-Object { [ordered]@{ name=$_.name; pid=$_.id; cpuSec=$_.deltaSec } })
  $perfs = @($samples | Where-Object { $_.perfPct -ne $null } | ForEach-Object { $_.perfPct })
  $early = @($samples | Where-Object { $_.t -ge 3 -and $_.t -le 15 } | ForEach-Object { $_.perfPct })
  $late = @($samples | Where-Object { $_.t -ge ($StressSeconds-25) } | ForEach-Object { $_.perfPct })
  $temps = @($samples | Where-Object { $_.tempC -ne $null } | ForEach-Object { $_.tempC })
  $result.stress = [ordered]@{
    seconds = RoundN $secs 1
    mopsPerSec = RoundN (($ops / 1e6) / $secs) 2
    perfPctMin = RoundN (($perfs | Measure-Object -Minimum).Minimum) 1
    perfPctMedian = RoundN (Median $perfs) 1
    perfPctEarlyMedian = RoundN (Median $early) 1
    perfPctLateMedian = RoundN (Median $late) 1
    estMHzMedian = RoundN ((Median $perfs) * 20.0) 0
    estMHzLate = RoundN ((Median $late) * 20.0) 0
    tempMinC = if($temps.Count){ RoundN (($temps | Measure-Object -Minimum).Minimum) 1 } else { $null }
    tempMaxC = if($temps.Count){ RoundN (($temps | Measure-Object -Maximum).Maximum) 1 } else { $null }
    tempMedianC = if($temps.Count){ RoundN (Median $temps) 1 } else { $null }
    samples = $samples
  }
}

Write-Output "DONE $(Get-Date -Format o)"
$json = $result | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText($OutFile, $json, $utf8)
Write-Output ("WROTE " + $OutFile)
Write-Output ($result | ConvertTo-Json -Depth 3)
