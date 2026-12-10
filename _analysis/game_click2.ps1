param(
    [int]$x = -1, [int]$y = -1,
    [string]$button = "left",   # left | right
    [int]$hold = 450,           # ms the button stays down (engine ignores short clicks)
    [int]$times = 1,
    [int]$sleep = 1500
)
# game_click2.ps1 - calibrated click using ClientToScreen on every attempt.
# The engine walks its own window around the desktop, so the client origin is
# re-read immediately before positioning the cursor, and both the requested and
# the measured cursor position are printed for verification.
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class KC {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SetActiveWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool attach);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
[KC]::ShowWindow($h, 9) | Out-Null
[KC]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0002) | Out-Null
$fg = [KC]::GetForegroundWindow()
$fgt = [KC]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
[KC]::AttachThreadInput([KC]::GetCurrentThreadId(), $fgt, $true) | Out-Null
[KC]::BringWindowToTop($h) | Out-Null
[KC]::SetForegroundWindow($h) | Out-Null
[KC]::SetActiveWindow($h) | Out-Null
[KC]::AttachThreadInput([KC]::GetCurrentThreadId(), $fgt, $false) | Out-Null
Start-Sleep -Milliseconds 400

for ($i = 0; $i -lt $times; $i++) {
    $o = New-Object KC+POINT
    $o.X = 0; $o.Y = 0
    [KC]::ClientToScreen($h, [ref]$o) | Out-Null
    $wr = New-Object KC+RECT
    [KC]::GetWindowRect($h, [ref]$wr) | Out-Null
    $cx = $o.X + $x; $cy = $o.Y + $y
    [KC]::SetCursorPos($cx, $cy) | Out-Null
    Start-Sleep -Milliseconds 250
    $got = New-Object KC+POINT
    [KC]::GetCursorPos([ref]$got) | Out-Null
    Write-Output ("click {0} client=({1},{2}) origin=({3},{4}) asked=({5},{6}) cursor=({7},{8})" -f $button, $x, $y, $o.X, $o.Y, $cx, $cy, $got.X, $got.Y)
    if ($button -eq "right") {
        [KC]::mouse_event(0x0008, 0, 0, 0, [IntPtr]::Zero)
        Start-Sleep -Milliseconds $hold
        [KC]::mouse_event(0x0010, 0, 0, 0, [IntPtr]::Zero)
    } else {
        [KC]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
        Start-Sleep -Milliseconds $hold
        [KC]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
    }
    Start-Sleep -Milliseconds $sleep
}
Write-Output "done"
