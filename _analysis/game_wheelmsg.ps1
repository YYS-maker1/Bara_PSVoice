param(
    [int]$delta = 120,     # +120 = wheel up, -120 = wheel down
    [int]$times = 1,
    [int]$sleep = 900,
    [int]$x = 400, [int]$y = 300
)
# game_wheelmsg.ps1 - POST WM_MOUSEWHEEL to the game window.
# SendInput/mouse_event wheel is ignored by this engine (it reads the wheel through
# its own message pump), but posted WM_MOUSEWHEEL works: that is how the back log
# (追憶) opens and pages.
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WM {
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output "NO-WINDOW"; exit 1 }
$h = $p.MainWindowHandle
$o = New-Object WM+POINT; $o.X = 0; $o.Y = 0
[WM]::ClientToScreen($h, [ref]$o) | Out-Null
$sx = $o.X + $x; $sy = $o.Y + $y
$lp = [IntPtr]((($sy -band 0xFFFF) -shl 16) -bor ($sx -band 0xFFFF))
$wp = [IntPtr]((($delta -band 0xFFFF) -shl 16))
[WM]::SetForegroundWindow($h) | Out-Null
for ($i = 0; $i -lt $times; $i++) {
    [WM]::PostMessage($h, 0x020A, $wp, $lp) | Out-Null
    Start-Sleep -Milliseconds $sleep
}
Write-Output ("wheel delta={0} times={1} at screen {2},{3}" -f $delta, $times, $sx, $sy)
