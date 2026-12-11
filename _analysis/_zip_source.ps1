param(
    [string]$Root = "D:\Cyc Rose\Bara_re",
    [string]$ZipName = "source_v1.1.5-beta.zip"
)
# 源码/文档包（跟 source_v1.1.4.zip 一个路子）：_jp 的 C 源码、_analysis 的脚本与文档、
# 根目录 README/VERSION、发布说明。不含游戏素材、不含 700MB 的语音包。
$ErrorActionPreference = "Stop"
$tmp = Join-Path $env:TEMP ("src115_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null

function CopyDir($from, $to, $filter) {
    New-Item -ItemType Directory -Force -Path $to | Out-Null
    Get-ChildItem -Path $from -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Extension -in $filter } |
        ForEach-Object { Copy-Item $_.FullName -Destination $to -Force }
}

# _jp：只拿源码与构建脚本
New-Item -ItemType Directory -Force -Path "$tmp\_jp" | Out-Null
Get-ChildItem "$Root\_jp" -File | Where-Object { $_.Extension -in ('.c', '.h', '.cmd', '.rc', '.ico') } |
    ForEach-Object { Copy-Item $_.FullName -Destination "$tmp\_jp" -Force }

# _analysis：脚本 + 文档（跳过图片/日志/大素材）
CopyDir "$Root\_analysis" "$tmp\_analysis" ('.py', '.ps1', '.md', '.tsv', '.txt')

# 文档与说明
New-Item -ItemType Directory -Force -Path "$tmp\docs" | Out-Null
Get-ChildItem "$Root\_analysis" -File -Filter *.md | ForEach-Object { Copy-Item $_.FullName "$tmp\docs" -Force }
Copy-Item "$Root\README.md" "$tmp" -Force
Copy-Item "$Root\VERSION.md" "$tmp" -Force
Copy-Item "$Root\发布\release_notes_v1.1.5-beta.md" "$tmp\docs" -Force
Copy-Item "$Root\发布\notes\v1.1.5-beta.md" "$tmp\docs" -Force
Copy-Item "$Root\发布\notes\v1.1.4.md" "$tmp\docs" -Force

Push-Location (Join-Path $Root "发布")
if (Test-Path $ZipName) { Remove-Item $ZipName -Force }
tar -a -c -f $ZipName -C $tmp .
$len = (Get-Item $ZipName).Length
$n = (tar -tf $ZipName | Measure-Object).Count
Pop-Location
Remove-Item $tmp -Recurse -Force
"source zip = {0}  ({1:N0} B, {2} 个条目)" -f $ZipName, $len, $n
