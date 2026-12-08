param([string]$Action = "snap", [string]$Name = "shot", [int]$X = 0, [int]$Y = 0, [int]$Vk = 0)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class G2 {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, int e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint f, int e);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
$p = Get-Process Bara_re -ErrorAction SilentlyContinue
if (-not $p) { "NO GAME PROCESS"; exit 1 }
$h = $p.MainWindowHandle
if ($h -eq [IntPtr]::Zero) { "NO HWND"; exit 1 }
[void][G2]::ShowWindow($h, 9)          # SW_RESTORE
[void][G2]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 400
$r = New-Object G2+RECT
[void][G2]::GetWindowRect($h, [ref]$r)
$w = $r.R - $r.L; $hh = $r.B - $r.T
if ($Action -eq "snap") {
    $bmp = New-Object System.Drawing.Bitmap $w, $hh
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size $w, $hh))
    $g.Dispose()
    $path = "D:\Cyc Rose\Bara_re\_analysis\ps2shot\_$Name.png"
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    "SNAP $path ${w}x${hh} at $($r.L),$($r.T)"
}
elseif ($Action -eq "click") {
    [void][G2]::SetCursorPos($r.L + $X, $r.T + $Y)
    Start-Sleep -Milliseconds 120
    [G2]::mouse_event(0x0002, 0, 0, 0, 0)
    Start-Sleep -Milliseconds 80
    [G2]::mouse_event(0x0004, 0, 0, 0, 0)
    "CLICK $X,$Y"
}
elseif ($Action -eq "key") {
    [G2]::keybd_event([byte]$Vk, 0, 0, 0)
    Start-Sleep -Milliseconds 70
    [G2]::keybd_event([byte]$Vk, 0, 2, 0)
    "KEY $Vk"
}
