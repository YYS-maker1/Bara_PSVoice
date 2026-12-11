param(
    [int]$wheel = 0,        # positive = wheel up (scroll backlog up), negative = wheel down
    [int]$times = 1,
    [int]$sleep = 700,
    [int]$note = ""
)
# game_wheel.ps1 - send real mouse-wheel steps to the Bara_re window (foreground forced).
# The engine ignores PostMessage, so this uses SendInput/mouse_event like game_force.ps1.
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class QW {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] public struct INU { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct IN { public uint type; public INU u; }
  [DllImport("user32.dll")] public static extern uint SendInput(uint n, IN[] p, int cb);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SetActiveWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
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
[QW]::ShowWindow($h, 9) | Out-Null
# the game walks itself back to the bottom-right corner every frame: re-pin position each time
[QW]::SetWindowPos($h, [IntPtr](-1), 60, 60, 0, 0, 0x0001 -bor 0x0002) | Out-Null
$fg = [QW]::GetForegroundWindow()
$fgt = [QW]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
[QW]::AttachThreadInput([QW]::GetCurrentThreadId(), $fgt, $true) | Out-Null
[QW]::BringWindowToTop($h) | Out-Null
[QW]::SetForegroundWindow($h) | Out-Null
[QW]::SetActiveWindow($h) | Out-Null
[QW]::AttachThreadInput([QW]::GetCurrentThreadId(), $fgt, $false) | Out-Null
Start-Sleep -Milliseconds 400
$r = New-Object QW+RECT
[QW]::GetWindowRect($h, [ref]$r) | Out-Null
[QW]::SetCursorPos($r.Left + 400, $r.Top + 300) | Out-Null
Start-Sleep -Milliseconds 150
for ($i = 0; $i -lt $times; $i++) {
    $d = [uint32]($wheel * 120)
    $in = New-Object QW+IN
    $in.type = 0
    $in.u.mi.dwFlags = 0x0800   # MOUSEEVENTF_WHEEL
    $in.u.mi.mouseData = $d
    [QW]::SendInput(1, @($in), [Runtime.InteropServices.Marshal]::SizeOf([type]'QW+IN')) | Out-Null
    Start-Sleep -Milliseconds $sleep
}
Write-Output ("wheel={0} times={1} fg_ok={2} rect={3},{4} {5}" -f $wheel, $times, ([QW]::GetForegroundWindow() -eq $h), $r.Left, $r.Top, $note)
