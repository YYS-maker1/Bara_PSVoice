# game_input.ps1 — 给 Bara_re 窗口发按键 / 点击
#   -key 13        （13=Enter, 32=Space, 27=Esc, 38=Up, 40=Down, 37=Left, 39=Right）
#   -click 400 300 （客户区坐标）
#   -times 3       （重复次数）
param([int]$key = 0, [int]$x = -1, [int]$y = -1, [int]$times = 1, [int]$sleep = 300)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class G {
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
[G]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0040) | Out-Null
[G]::ShowWindow($h, 5) | Out-Null
[G]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 300
for ($i = 0; $i -lt $times; $i++) {
  if ($key -gt 0) {
    [G]::PostMessage($h, 0x0100, [IntPtr]$key, [IntPtr]0x001E0001) | Out-Null   # WM_KEYDOWN
    Start-Sleep -Milliseconds 60
    [G]::PostMessage($h, 0x0101, [IntPtr]$key, [IntPtr]0xC01E0001) | Out-Null   # WM_KEYUP
  }
  if ($x -ge 0 -and $y -ge 0) {
    $lp = [IntPtr](($y -shl 16) -bor $x)
    [G]::PostMessage($h, 0x0200, [IntPtr]0, $lp) | Out-Null                    # WM_MOUSEMOVE
    Start-Sleep -Milliseconds 40
    [G]::PostMessage($h, 0x0201, [IntPtr]1, $lp) | Out-Null                    # WM_LBUTTONDOWN
    Start-Sleep -Milliseconds 60
    [G]::PostMessage($h, 0x0202, [IntPtr]0, $lp) | Out-Null                    # WM_LBUTTONUP
  }
  Start-Sleep -Milliseconds $sleep
}
Write-Output "sent key=$key click=$x,$y times=$times"
