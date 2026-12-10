param([int]$advance = 60, [int]$sleep = 700)
# 走"存档1 → 组合人物画面 → 点两个人 → 点右下角蝴蝶 → 剧情"这条路
# 用法: powershell -File _analysis\play_pair.ps1 -advance 60
$root = "D:\Cyc Rose\Bara_re"
$force = "$root\_analysis\game_force.ps1"
function Click($x, $y, $n = 1, $s = 2000) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $force -clickX $x -clickY $y -times $n -sleep $s 2>&1 | Out-Null
}
Stop-Process -Name Bara_re -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
Start-Process -FilePath "$root\StartJP.exe" -WorkingDirectory $root
Start-Sleep -Seconds 15
Click 378 489 1 2500          # 免责声明
Start-Sleep -Seconds 12
Click 190 217 1 3000          # 続きから始める → 読込
Start-Sleep -Seconds 2
Click 300 180 1 5000          # slot 1 → 组合画面
Start-Sleep -Seconds 3
& powershell -NoProfile -ExecutionPolicy Bypass -File "$root\_analysis\shot_game.ps1" | Out-Null
Click 523 129 1 1500          # 人物 1（間宮要）
Click 638 289 1 1500          # 人物 2（堂島抱月）
Click 718 524 1 5000          # 右下角蝴蝶 → 进剧情
Start-Sleep -Seconds 3
Click 180 470 $advance $sleep
Start-Sleep -Seconds 2
& powershell -NoProfile -ExecutionPolicy Bypass -File "$root\_analysis\shot_game.ps1" | Out-Null
Write-Output "done advance=$advance"
