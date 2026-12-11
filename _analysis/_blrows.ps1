param(
    [string]$Png = "D:\Cyc Rose\Bara_re\_analysis\_btn1.png",
    [int]$X0 = 90, [int]$X1 = 700, [int]$Thr = 160
)
# 量履历截图里的文字行 y 范围（每行取一条水平扫描带的最大亮度）
Add-Type -AssemblyName System.Drawing
$bmp = [System.Drawing.Bitmap]::FromFile($Png)
$w = $bmp.Width; $h = $bmp.Height
$runs = @()
$cur = $null
for ($y = 0; $y -lt $h; $y++) {
    $m = 0
    for ($x = $X0; $x -lt [Math]::Min($X1, $w); $x += 2) {
        $c = $bmp.GetPixel($x, $y)
        $v = [int](($c.R + $c.G + $c.B) / 3)
        if ($v -gt $m) { $m = $v }
    }
    if ($m -ge $Thr) {
        if ($null -eq $cur) { $cur = @($y, $y) } else { $cur[1] = $y }
    } else {
        if ($null -ne $cur) { $runs += , $cur; $cur = $null }
    }
}
if ($null -ne $cur) { $runs += , $cur }
$bmp.Dispose()
"图片 ${w}x${h}  阈值 $Thr  x=[$X0,$X1]"
$prev = $null
foreach ($r in $runs) {
    $a = $r[0]; $b = $r[1]
    if (($b - $a) -lt 3) { continue }
    $c = ($a + $b) / 2
    $d = if ($null -eq $prev) { "" } else { "  delta=" + [int]($c - $prev) }
    "  y={0,3}..{1,3}  中心 {2,5}{3}" -f $a, $b, $c, $d
    $prev = $c
}
