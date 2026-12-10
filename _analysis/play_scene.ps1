param([int]$advance = 60, [int]$sleep = 700, [int]$cellX = 378, [int]$cellY = 299,
      [int]$sceneX = 145, [int]$sceneY = 170)
# 启动游戏 → 附录 → 活动写真 → 一个格 → 一个场景 → 点 $advance 下
# 用法: powershell -File _analysis\play_scene.ps1 -advance 60
$ErrorActionPreference = "Continue"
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
Start-Sleep -Seconds 12        # 等标题完全出来
Click 100 200 1 2500           # 付録
Start-Sleep -Seconds 3
Click 385 290 1 3000           # 活動写真
Start-Sleep -Seconds 2
Click $cellX $cellY 1 3000     # 一个组合格
Start-Sleep -Seconds 2
Click $sceneX $sceneY 1 4500   # 一个场景
Start-Sleep -Seconds 2
Click 180 470 $advance $sleep  # 一路点下去
Start-Sleep -Seconds 2
& powershell -NoProfile -ExecutionPolicy Bypass -File "$root\_analysis\shot_game.ps1" | Out-Null
Write-Output "done advance=$advance"
