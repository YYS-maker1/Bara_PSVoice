param(
    [int]$x1 = 0, [int]$y1 = 0, [int]$x2 = 0, [int]$y2 = 0,
    [int]$steps = 12,
    [int]$sleep = 1500
)
# game_drag.ps1 - press at client (x1,y1), move to client (x2,y2), release.
# Used for the pairing screen where characters are dragged onto each other.
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class DG {
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SetActiveWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool attach);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
[DG]::ShowWindow($h, 9) | Out-Null
[DG]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0002) | Out-Null
$fg = [DG]::GetForegroundWindow()
$fgt = [DG]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
[DG]::AttachThreadInput([DG]::GetCurrentThreadId(), $fgt, $true) | Out-Null
[DG]::BringWindowToTop($h) | Out-Null
[DG]::SetForegroundWindow($h) | Out-Null
[DG]::SetActiveWindow($h) | Out-Null
[DG]::AttachThreadInput([DG]::GetCurrentThreadId(), $fgt, $false) | Out-Null
Start-Sleep -Milliseconds 400
$o = New-Object DG+POINT; $o.X = 0; $o.Y = 0
[DG]::ClientToScreen($h, [ref]$o) | Out-Null
$ax = $o.X + $x1; $ay = $o.Y + $y1
$bx = $o.X + $x2; $by = $o.Y + $y2
[DG]::SetCursorPos($ax, $ay) | Out-Null
Start-Sleep -Milliseconds 300
[DG]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)     # left down
Start-Sleep -Milliseconds 250
for ($i = 1; $i -le $steps; $i++) {
    $px = [int]($ax + ($bx - $ax) * $i / $steps)
    $py = [int]($ay + ($by - $ay) * $i / $steps)
    [DG]::SetCursorPos($px, $py) | Out-Null
    Start-Sleep -Milliseconds 45
}
Start-Sleep -Milliseconds 300
[DG]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)     # left up
Start-Sleep -Milliseconds $sleep
Write-Output ("drag client ({0},{1}) -> ({2},{3}) origin=({4},{5})" -f $x1, $y1, $x2, $y2, $o.X, $o.Y)
