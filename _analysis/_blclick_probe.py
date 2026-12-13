"""_blclick_probe.py — 在履历里按候选坐标点 ♪，看日志里有没有 PV / PV-SELF。

用法: python _analysis/_blclick_probe.py 70,164 70,195 78,164 78,195
每点一次就查一次 %TEMP%\\JPVoice.log 有没有新增 PV 行，命中就停并打印坐标。
"""
import ctypes
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "re"))
_argv = sys.argv
sys.argv = ["_win"]
from _win import main_win, bring, client_origin    # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")


def log_size():
    try:
        return os.path.getsize(LOG)
    except OSError:
        return 0


def tail_since(off):
    with open(LOG, "rb") as f:
        f.seek(off)
        return f.read().decode("utf-8", "replace")


def pv_lines(txt):
    out = []
    for ln in txt.splitlines():
        p = ln.split("\t")
        if len(p) >= 2 and p[1] in ("PV", "PV-SELF", "PV-BLCLICK", "PV-SELF-FALL"):
            out.append(ln)
    return out


def click(hwnd, x, y, hold=450):
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + int(x), oy + int(y))
    time.sleep(0.15)
    u32.mouse_event(0x0002, 0, 0, 0, 0)          # LEFTDOWN
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)          # LEFTUP
    time.sleep(0.6)


def main():
    pts = []
    for a in sys.argv[1:]:
        x, y = a.split(",")
        pts.append((int(x), int(y)))
    if not pts:
        pts = [(70, 164), (70, 195), (78, 164), (78, 195)]
    w = main_win()
    hwnd = w["hwnd"]
    print("client=%dx%d origin=%s" % (w["client"][0], w["client"][1], client_origin(hwnd)))
    bring(hwnd)
    for (x, y) in pts:
        off = log_size()
        click(hwnd, x, y)
        hits = pv_lines(tail_since(off))
        print("click (%d,%d) -> %s" % (x, y, ("命中: " + hits[0][:100]) if hits else "无声/没触发"))
        if hits:
            print("★ 命中坐标 (%d,%d)" % (x, y))
            return 0
    print("都不命中")
    return 1


sys.exit(main())
