param([string]$OutFile = '')
if(-not $OutFile){ $OutFile = Join-Path $env:TEMP 'spooky_winsat_disk.txt' }
$ErrorActionPreference = 'Continue'
$utf8 = New-Object Text.UTF8Encoding($false)
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add(("=== WINSAT DISK " + (Get-Date -Format o) + " ==="))
try {
  $out = & winsat disk -drive c 2>&1 | Out-String
  foreach($l in ($out -split "`r?`n")){ $lines.Add($l) }
} catch {
  $lines.Add("WINSAT_ERROR " + $_.Exception.Message)
}
# Simple treiberunabhaengiger Sequential-Write-Test (256 MB, WriteThrough, 1 MB Block)
$csharp = @'
using System;
using System.Diagnostics;
using System.IO;
public static class SeqDiskBench {
  public static double WriteMBs(string path, int mb) {
    byte[] buf = new byte[1024 * 1024];
    for (int i = 0; i < buf.Length; i++) buf[i] = (byte)(i * 31 + 7);
    Stopwatch sw = Stopwatch.StartNew();
    using (FileStream fs = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None, 4096, FileOptions.WriteThrough)) {
      for (int i = 0; i < mb; i++) fs.Write(buf, 0, buf.Length);
      fs.Flush(true);
    }
    sw.Stop();
    return (double)mb * 1024 * 1024 / sw.Elapsed.TotalSeconds / 1e6;
  }
}
'@
$cp = New-Object System.CodeDom.Compiler.CompilerParameters
$cp.ReferencedAssemblies.Add('System.dll') | Out-Null
Add-Type -TypeDefinition $csharp -Language CSharp -CompilerParameters $cp | Out-Null
$tmp = Join-Path $env:TEMP 'spooky_disk_bench_256m.bin'
$runs = @()
for($i=0;$i -lt 2;$i++){
  try { $runs += [math]::Round([SeqDiskBench]::WriteMBs($tmp, 256), 1) } catch { $lines.Add("WRITE_ERROR " + $_.Exception.Message) }
}
Remove-Item $tmp -Force -ErrorAction SilentlyContinue
$lines.Add(("SEQ_WRITE_256MB_WRITETHROUGH_MBs=" + ($runs -join ', ')))
$lines.Add(("=== DONE " + (Get-Date -Format o) + " ==="))
[IO.File]::WriteAllLines($OutFile, $lines, $utf8)
Write-Output ($lines -join "`n")
