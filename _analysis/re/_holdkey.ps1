param([int]$Vk = 119, [int]$holdMs = 200)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class HK {
  [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
  [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
}
"@
$down = New-Object HK+INPUT; $down.type = 1; $down.ki.wVk = [uint16]$Vk; $down.ki.dwFlags = 0
$up = New-Object HK+INPUT; $up.type = 1; $up.ki.wVk = [uint16]$Vk; $up.ki.dwFlags = 2
[HK]::SendInput(1, @($down), [Runtime.InteropServices.Marshal]::SizeOf([type]'HK+INPUT')) | Out-Null
Start-Sleep -Milliseconds $holdMs
[HK]::SendInput(1, @($up), [Runtime.InteropServices.Marshal]::SizeOf([type]'HK+INPUT')) | Out-Null
"sent VK=$Vk hold=${holdMs}ms"
