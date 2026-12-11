param([string]$Png = "D:\Cyc Rose\Bara_re\_analysis\_game.png")
# 找截图里"粉色 ♪"的位置（引擎原生音符是粉红色）：输出候选中心点（客户区坐标）
Add-Type -AssemblyName System.Drawing
$bmp = [System.Drawing.Bitmap]::FromFile($Png)
$w = $bmp.Width; $h = $bmp.Height
$rows = @{}
for ($y = 40; $y -lt $h; $y++) {
    $minx = 9999; $maxx = -1
    for ($x = 40; $x -lt 200; $x++) {
        $c = $bmp.GetPixel($x, $y)
        if ($c.R -gt 140 -and $c.G -lt 100 -and $c.B -gt 40 -and $c.B -lt 160) {
            if ($x -lt $minx) { $minx = $x }
            if ($x -gt $maxx) { $maxx = $x }
        }
    }
    if ($maxx -ge 0) { $rows[$y] = @($minx, $maxx) }
}
$bmp.Dispose()
# 按连续 y 聚成簇
$keys = $rows.Keys | Sort-Object
$clusters = @()
$cur = $null
foreach ($y in $keys) {
    if ($null -eq $cur -or $y -gt $cur.y1 + 3) {
        if ($null -ne $cur) { $clusters += $cur }
        $cur = [pscustomobject]@{ y0 = $y; y1 = $y; x0 = $rows[$y][0]; x1 = $rows[$y][1]; n = 1 }
    } else {
        $cur.y1 = $y
        if ($rows[$y][0] -lt $cur.x0) { $cur.x0 = $rows[$y][0] }
        if ($rows[$y][1] -gt $cur.x1) { $cur.x1 = $rows[$y][1] }
        $cur.n++
    }
}
if ($null -ne $cur) { $clusters += $cur }
"粉色簇（image 坐标 → 客户区 = -8,-31）:"
foreach ($c in $clusters) {
    if ($c.n -lt 4) { continue }
    $cx = [int](($c.x0 + $c.x1) / 2); $cy = [int](($c.y0 + $c.y1) / 2)
    "  image ({0},{1}) 客户区 ({2},{3})  尺寸 {4}x{5}" -f $cx, $cy, ($cx - 8), ($cy - 31), ($c.x1 - $c.x0), ($c.y1 - $c.y0)
}
