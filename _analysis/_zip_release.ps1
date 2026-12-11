param(
    [string]$Src = "D:\Cyc Rose\Bara_re\发布\v1.1.5-beta",
    [string]$Zip = "D:\Cyc Rose\Bara_re\发布\Bara_re_语音补丁_v1.1.5-beta.zip"
)
# 打发布包（700MB 的 pz.vpk 已经是压缩过的 ogg，用 Fastest 就够）
Add-Type -AssemblyName System.IO.Compression.FileSystem
if (Test-Path $Zip) { Remove-Item $Zip -Force }
$sw = [Diagnostics.Stopwatch]::StartNew()
[System.IO.Compression.ZipFile]::CreateFromDirectory(
    $Src, $Zip, [System.IO.Compression.CompressionLevel]::Fastest, $true)
$sw.Stop()
$len = (Get-Item $Zip).Length
"zip = {0}  ({1:N1} MB, {2:N1} s)" -f $Zip, ($len / 1MB), $sw.Elapsed.TotalSeconds
