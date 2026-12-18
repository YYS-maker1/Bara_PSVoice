param(
    [int]$x1 = 70, [int]$y1 = 403,
    [int]$x2 = 70, [int]$y2 = 355,
    [int]$gap = 250,
    [int]$hold = 120,
    [int]$lead = 300
)
# _click_pair.ps1 - click two client-space points with a short gap (ASCII only on purpose:
# PowerShell 5.1 reads .ps1 as ANSI, so non-ASCII here broke parsing before).
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class KP {
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SetActiveWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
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
[KP]::ShowWindow($h, 5) | Out-Null
$fg = [KP]::GetForegroundWindow()
$fgt = [KP]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
[KP]::AttachThreadInput([KP]::GetCurrentThreadId(), $fgt, $true) | Out-Null
[KP]::BringWindowToTop($h) | Out-Null
[KP]::SetForegroundWindow($h) | Out-Null
[KP]::SetActiveWindow($h) | Out-Null
[KP]::AttachThreadInput([KP]::GetCurrentThreadId(), $fgt, $false) | Out-Null
Start-Sleep -Milliseconds $lead

function Click-At([int]$cx, [int]$cy) {
    $o = New-Object KP+POINT
    $o.X = 0; $o.Y = 0
    [KP]::ClientToScreen($h, [ref]$o) | Out-Null
    $sx = $o.X + $cx; $sy = $o.Y + $cy
    [KP]::SetCursorPos($sx, $sy) | Out-Null
    Start-Sleep -Milliseconds 60
    $got = New-Object KP+POINT
    [KP]::GetCursorPos([ref]$got) | Out-Null
    Write-Output ("click client=({0},{1}) cursor=({2},{3})" -f $cx, $cy, $got.X, $got.Y)
    [KP]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
    Start-Sleep -Milliseconds $hold
    [KP]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
}
$t0 = Get-Date
Click-At $x1 $y1
$el = [int]((Get-Date) - $t0).TotalMilliseconds
if ($gap -gt $el) { Start-Sleep -Milliseconds ($gap - $el) }
Click-At $x2 $y2
Write-Output ("done gap_ms=" + [int]((Get-Date) - $t0).TotalMilliseconds)
