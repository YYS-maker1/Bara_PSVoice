# game_send.ps1 — 用 SendInput 真发按键/鼠标（对 DirectInput 游戏有效，需要窗口在前台）
#   -key 13  -times 3        Enter
#   -click 400 300          客户端坐标点击
param([int]$key = 0, [int]$x = -1, [int]$y = -1, [int]$times = 1, [int]$sleep = 350)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class S {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] public struct INPUTUNION { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public INPUTUNION u; }
  [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, uint d, IntPtr e);
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
[S]::ShowWindow($h, 5) 2>$null | Out-Null
[S]::ShowWindow($h, 5) | Out-Null
[S]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0040) | Out-Null
[S]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 400
$fg = [S]::GetForegroundWindow()
Write-Output ("foreground=" + ($fg -eq $h))
for ($i = 0; $i -lt $times; $i++) {
  if ($key -gt 0) {
    $dn = New-Object S+INPUT
    $dn.type = 1; $dn.u.ki.wVk = [uint16]$key; $dn.u.ki.dwFlags = 0
    $up = New-Object S+INPUT
    $up.type = 1; $up.u.ki.wVk = [uint16]$key; $up.u.ki.dwFlags = 2
    [S]::SendInput(2, @($dn, $up), [Runtime.InteropServices.Marshal]::SizeOf([type]'S+INPUT')) | Out-Null
  }
  if ($x -ge 0 -and $y -ge 0) {
    $r = New-Object S+RECT
    [S]::GetWindowRect($h, [ref]$r) | Out-Null
    [S]::SetCursorPos($r.Left + [int](($r.Right - $r.Left) / 2), $r.Top + ($r.Bottom - $r.Top) / 2) | Out-Null
    Start-Sleep -Milliseconds 60
    # 用窗口客户区坐标换算成屏幕坐标：窗口有边框，这里按 8/31 的偏移粗算
    [S]::SetCursorPos($r.Left + 8 + $x, $r.Top + 31 + $y) | Out-Null
    Start-Sleep -Milliseconds 80
    [S]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 70
    [S]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
  }
  Start-Sleep -Milliseconds $sleep
}
Write-Output "sent key=$key click=$x,$y times=$times"
