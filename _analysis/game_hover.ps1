param([int]$x = 79, [int]$y = 245)
# 只把鼠标移到游戏的"客户区坐标"，不点击（用来观察引擎有没有识别到悬停）。
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class HV {
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
[HV]::SetForegroundWindow($h) | Out-Null
$o = New-Object HV+POINT
$o.X = 0; $o.Y = 0
[HV]::ClientToScreen($h, [ref]$o) | Out-Null
$sx = $o.X + $x; $sy = $o.Y + $y
[HV]::SetCursorPos($sx, $sy) | Out-Null
Start-Sleep -Milliseconds 300
$got = New-Object HV+POINT
[HV]::GetCursorPos([ref]$got) | Out-Null
Write-Output ("hover client=({0},{1}) origin=({2},{3}) screen=({4},{5}) cursor=({6},{7})" -f $x, $y, $o.X, $o.Y, $sx, $sy, $got.X, $got.Y)
