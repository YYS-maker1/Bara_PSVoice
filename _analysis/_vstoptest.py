"""_vstoptest.py — 「音声を続ける」验收：等一句语音开播，然后在它没播完时推进一句，
看我们的 waveOut 到底有没有被掐断。

判据（看日志）：
    WAVPLAY ...           语音开播
    VSTOP  advance        ← 有这一行 = 我们的"AutoLine 掐断"逻辑触发了
    WAVSTOP played=<ms> done=0/1 len=<字节>  ← played 明显小于应有时长且 done=0 = 真被掐断
没有 VSTOP/WAVSTOP（或 WAVSTOP 里 done=1） = 上一句接着放 = 继续

用法: python _analysis/_vstoptest.py [推进前等多少毫秒]
"""
import ctypes
import os
import sys
import time

delay = int(sys.argv[1]) if len(sys.argv) > 1 else 700

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "re"))
_argv = sys.argv
sys.argv = ["_win"]
from _win import main_win, bring, client_origin      # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")


def lines():
    with open(LOG, "rb") as f:
        return f.read().decode("utf-8", "replace").splitlines()


def tail(k):
    return lines()[-k:]


def click(hwnd, x, y, hold=450):
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.12)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)


def n_wavplay():
    return sum(1 for l in lines() if "\tWAVPLAY\t" in l)


def main():
    w = main_win()
    hwnd = w["hwnd"]
    bring(hwnd)
    base = n_wavplay()
    print("等一句新的语音开播（最多 40 秒）…")
    t0 = time.time()
    while time.time() - t0 < 40:
        if n_wavplay() > base:
            break
        click(hwnd, 180, 470, 450)          # 推进，直到有新语音
        time.sleep(1.2)
    else:
        print("没等到新语音")
        return 1

    mark = len(lines())
    play = [l for l in lines()[mark - 3:] if "\tWAVPLAY\t" in l]
    print("开播: %s" % (play[-1] if play else "?"))
    time.sleep(delay / 1000.0)
    click(hwnd, 180, 470, 450)              # 在它没播完时推进
    print("已推进一句，收日志 2.5 秒…")
    time.sleep(2.5)

    out = lines()[mark - 3:]
    keep = [l for l in out if any(k in l for k in
                                  ("\tWAVPLAY\t", "\tVSTOP\t", "\tWAVSTOP\t",
                                   "\tREC2\t", "\tAV-PLAY\t", "\tPV-SELF\t"))]
    for l in keep:
        print("  " + l[:140])
    return 0


sys.exit(main())
