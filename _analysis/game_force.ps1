param([int]$key = 13, [int]$times = 1, [int]$sleep = 800, [int]$clickX = -1, [int]$clickY = -1)
# 强制把游戏窗口拉到前台再发真实输入（SendInput）。前台拿不到就直接报错。
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Q {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] public struct INU { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct IN { public uint type; public INU u; }
  [DllImport("user32.dll")] public static extern uint SendInput(uint n, IN[] p, int cb);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SetActiveWindow(IntPtr h);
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
if (-not $p) { "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle

[Q]::ShowWindow($h, 9) | Out-Null                    # SW_RESTORE
[Q]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0003) | Out-Null   # NOMOVE|NOSIZE, TOPMOST
$fg = [Q]::GetForegroundWindow()
$fgt = [Q]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
[Q]::AttachThreadInput([Q]::GetCurrentThreadId(), $fgt, $true) | Out-Null
[Q]::BringWindowToTop($h) | Out-Null
[Q]::SetForegroundWindow($h) | Out-Null
[Q]::SetActiveWindow($h) | Out-Null
[Q]::AttachThreadInput([Q]::GetCurrentThreadId(), $fgt, $false) | Out-Null
Start-Sleep -Milliseconds 500
$fg2 = [Q]::GetForegroundWindow()
"foreground_ok=" + ($fg2 -eq $h)

for ($i = 0; $i -lt $times; $i++) {
  if ($clickX -ge 0) {
    $r = New-Object Q+RECT
    [Q]::GetWindowRect($h, [ref]$r) | Out-Null
    [Q]::SetCursorPos($r.Left + 8 + $clickX, $r.Top + 31 + $clickY) | Out-Null
    Start-Sleep -Milliseconds 100
    [Q]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 80
    [Q]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
  }
  if ($key -gt 0) {
    $d = New-Object Q+IN; $d.type = 1; $d.u.ki.wVk = [uint16]$key; $d.u.ki.dwFlags = 0
    $u = New-Object Q+IN; $u.type = 1; $u.u.ki.wVk = [uint16]$key; $u.u.ki.dwFlags = 2
    [Q]::SendInput(2, @($d, $u), [Runtime.InteropServices.Marshal]::SizeOf([type]'Q+IN')) | Out-Null
  }
  Start-Sleep -Milliseconds $sleep
}
"sent"
