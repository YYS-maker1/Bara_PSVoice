param(
    [string]$Action = "snap",
    [string]$Name = "shot"
)
# 对游戏窗口截图 / 发点击（供自动化测试用）
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W {
    [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, int e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint f, int e);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
$h = [W]::FindWindow("Baranokinibaranohanasaku_reclass", $null)
if ($h -eq [IntPtr]::Zero) { "NO WINDOW"; exit 1 }
$r = New-Object W+RECT
[void][W]::GetWindowRect($h, [ref]$r)
$rectStr = "$($r.L),$($r.T),$($r.R),$($r.B)"

if ($Action -eq "snap") {
    $bmp = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size ($r.R - $r.L), ($r.B - $r.T)))
    $g.Dispose()
    $p = "D:\Cyc Rose\Bara_re\_analysis\ps2shot\_$Name.png"
    $bmp.Save($p, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    "SNAP $p RECT=$rectStr"
}
elseif ($Action -like "click:*") {
    $xy = $Action.Substring(6).Split(",")
    [void][W]::SetForegroundWindow($h)
    Start-Sleep -Milliseconds 200
    [void][W]::SetCursorPos($r.L + [int]$xy[0], $r.T + [int]$xy[1])
    Start-Sleep -Milliseconds 80
    [W]::mouse_event(0x0002, 0, 0, 0, 0)   # left down
    Start-Sleep -Milliseconds 60
    [W]::mouse_event(0x0004, 0, 0, 0, 0)   # left up
    "CLICK $($xy[0]),$($xy[1])"
}
elseif ($Action -eq "key") {
    $vk = [byte]$Name
    [void][W]::SetForegroundWindow($h)
    Start-Sleep -Milliseconds 150
    [W]::keybd_event($vk, 0, 0, 0)
    Start-Sleep -Milliseconds 60
    [W]::keybd_event($vk, 0, 2, 0)
    "KEY $vk"
}
