param([string]$Action = "shot", [string]$Name = "p0")
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, int e);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
$dir = 'D:\Cyc Rose\Bara_re\_analysis\ps2shot'
New-Item -ItemType Directory -Path $dir -Force | Out-Null

$proc = Get-Process -Name 'PCSX2WX','PCSX2EX' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $proc) { "no emulator process"; exit 1 }
$proc.Refresh()
$h = $proc.MainWindowHandle
"pid=$($proc.Id) hwnd=$h title=$($proc.MainWindowTitle)"
if ($h -eq [IntPtr]::Zero) { "no main window yet"; exit 1 }
if ([W]::IsIconic($h)) { [void][W]::ShowWindow($h, 9) }
[void][W]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 400

if ($Action -eq "key") {
    # $Name = 键名，如 F1 / RETURN / DOWN
    $map = @{ 'F1'=0x70; 'F2'=0x71; 'F3'=0x72; 'RETURN'=0x0D; 'ESC'=0x1B; 'SPACE'=0x20;
              'DOWN'=0x28; 'UP'=0x26; 'LEFT'=0x25; 'RIGHT'=0x27; 'X'=0x58; 'Z'=0x5A;
              'J'=0x4A; 'K'=0x4B; 'L'=0x4C; '1'=0x31; '2'=0x32;
              'E'=0x45; 'D'=0x44; 'S'=0x53; 'F'=0x46;
              'ENTER'=0x0D; 'TAB'=0x09 }
    $vk = $map[$Name.ToUpper()]
    if (-not $vk) { "unknown key $Name"; exit 1 }
    [W]::keybd_event([byte]$vk, 0, 0, 0)
    Start-Sleep -Milliseconds 90
    [W]::keybd_event([byte]$vk, 0, 2, 0)
    "key $Name sent"
    Start-Sleep -Milliseconds 500
}

$r = New-Object W+RECT
[void][W]::GetWindowRect($h, [ref]$r)
$w = $r.R - $r.L; $ht = $r.B - $r.T
"rect=$($r.L),$($r.T) ${w}x${ht}"
if ($w -le 0 -or $ht -le 0) { "bad rect"; exit 1 }
$bmp = New-Object System.Drawing.Bitmap $w, $ht
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size $w, $ht))
$g.Dispose()
$out = Join-Path $dir ("_s_" + $Name + ".png")
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
"SNAP $out"
