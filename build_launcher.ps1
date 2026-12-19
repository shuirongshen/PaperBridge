$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) {
    throw "Microsoft.NET Framework64 csc.exe not found at $csc"
}
$src = Join-Path $PSScriptRoot "launcher\Launcher.cs"
$out = Join-Path $PSScriptRoot "论文译读.exe"
& $csc /nologo /target:winexe /optimize+ /out:$out /r:System.Windows.Forms.dll /r:System.Drawing.dll $src
Write-Host "Built: $out"
