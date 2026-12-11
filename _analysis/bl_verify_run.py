# -*- coding: utf-8 -*-
"""一键实机验证：重启游戏 → 读档 1（序章剧情）→ 前进 7 句 → 开履历 → 上翻两格。

用法:
    python _analysis/bl_verify_run.py             # 用 JPVoice.ini 当前的 native 设置
    python _analysis/bl_verify_run.py 1           # 临时把 native 改成 1 再测

结果看 %TEMP%\\JPVoice.log 里的 BL-PAGE / BL-PLAY / BL-SKIP / BL-NOV / BL-SAME /
BL-OUT / AV-PLAY / NATIVE-PLAY 行：
    BL-PAGE ... pick=N   这一页画好了，挑了第 N 条（屏幕上第 N+1 行）
    BL-PLAY rec ...      真的播了（后面跟 AV-PLAY / NATIVE-PLAY）
    BL-SKIP vid=-        问卷写明这行不补音
    BL-NOV  novoice      recvoice 里没有这条（旁白/问卷没填）
    BL-SAME same         和刚在剧情里播过的是同一条，不重播
    BL-OUT               条号离邻居太远 = 认到别处的重复文本，宁可不播
"""
import os
import re
import subprocess
import sys
import time

ROOT = r"D:\Cyc Rose\Bara_re"
INI = ROOT + r"\JPVoice.ini"
PS = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]


def run(script, *args):
    subprocess.run(PS + [ROOT + "\\_analysis\\" + script] + [str(a) for a in args],
                   check=False, stdout=subprocess.DEVNULL)
    time.sleep(0.4)


def set_ini(key, val):
    s = open(INI, encoding="utf-8", newline="").read()
    s2, n = re.subn(r"(?m)^%s=\S*" % key, "%s=%s" % (key, val), s)
    if n:
        open(INI, "w", encoding="utf-8", newline="").write(s2)
    return n


def main():
    if len(sys.argv) > 1:
        print("native ->", sys.argv[1], "changed", set_ini("native", sys.argv[1]))

    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-Process | Where-Object { $_.ProcessName -match 'Bara|StartJP' } "
                    "| ForEach-Object { $_.Kill() }"], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    subprocess.run(["cmd", "/c", "start", "", ROOT + r"\StartJP.exe"], cwd=ROOT,
                   check=False, shell=False)
    print("game starting...")
    time.sleep(32)

    run("game_click2.ps1", "-x", 378, "-y", 489, "-hold", 450, "-times", 1, "-sleep", 22000)
    run("game_click2.ps1", "-x", 175, "-y", 250, "-hold", 450, "-times", 1, "-sleep", 4000)
    run("game_click2.ps1", "-x", 142, "-y", 164, "-hold", 450, "-times", 1, "-sleep", 6000)
    run("game_click2.ps1", "-x", 180, "-y", 470, "-hold", 250, "-times", 7, "-sleep", 1300)
    run("game_wheelmsg.ps1", "-delta", 120, "-times", 1, "-sleep", 3000)
    run("shot_game.ps1")
    run("game_wheelmsg.ps1", "-delta", 120, "-times", 1, "-sleep", 3000)
    run("shot_game.ps1")
    print("done; now grep %TEMP%\\JPVoice.log for BL-")


if __name__ == "__main__":
    main()
