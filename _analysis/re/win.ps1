# Screen capture + input helpers for driving the game window.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

function Save-Screen([string]$path) {
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output ("saved {0} {1}x{2}" -f $path, $b.Width, $b.Height)
}

function Get-GameWindow() {
    Get-Process | Where-Object { $_.MainWindowTitle -ne "" } |
        Select-Object Id, ProcessName, MainWindowTitle, MainWindowHandle
}
