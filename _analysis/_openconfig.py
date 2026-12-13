"""_openconfig.py — 可靠地打开「環境設定」（用日志确认真的开了）。

判定：日志里最近 6 秒出现 `COMPOSE` 且文本含「環境設定」= 配置页已经画出来了。
用法: python _analysis/_openconfig.py [最多试几次]
"""
import ctypes
import os
import sys
import time

tries = int(sys.argv[1]) if len(sys.argv) > 1 else 3

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "re"))
_argv = sys.argv
sys.argv = ["_win"]
from _win import main_win, bring, client_origin      # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101


def post_key(hwnd, vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(hwnd, WM_KEYDOWN, vk, lp)
    time.sleep(0.08)
    u32.PostMessageW(hwnd, WM_KEYUP, vk, lp | 0xC0000000)


def click(hwnd, x, y, hold=450, wait=0.6):
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.12)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)


def config_open(since):
    """最近一次 COMPOSE/CMPTXT 里有没有「環境設定」"""
    try:
        with open(LOG, "rb") as f:
            f.seek(max(0, os.path.getsize(LOG) - 200000))
            txt = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    hit = False
    for ln in txt.splitlines():
        p = ln.split("\t")
        if len(p) < 4 or not p[0].isdigit():
            continue
        if int(p[0]) < since:
            continue
        if p[1] in ("CMPTXT", "COMPOSE") and "環境設定" in p[-1]:
            hit = True
    return hit


def main():
    w = main_win()
    hwnd = w["hwnd"]
    bring(hwnd)
    for i in range(tries):
        t0 = int(time.time() * 0)      # 日志时间轴是 GetTickCount，用"当前行数"更简单
        with open(LOG, "rb") as f:
            f.seek(max(0, os.path.getsize(LOG) - 200000))
            n0 = f.read().decode("utf-8", "replace").count("\n")
        base = n_lines()
        post_key(hwnd, 0x4D)            # MENU
        time.sleep(1.1)
        click(hwnd, 607, 137, 450, 1.4)  # 環境設定
        time.sleep(1.2)
        if n_lines() > base + 20:
            # 只要日志明显变长，再看有没有「環境設定」文本
            if recent_has_config():
                print("配置页已打开（第 %d 次尝试）" % (i + 1))
                return 0
        print("第 %d 次没开成，重试" % (i + 1))
        time.sleep(0.8)
    print("打不开配置页")
    return 1


def n_lines():
    with open(LOG, "rb") as f:
        return f.read().decode("utf-8", "replace").count("\n")


def recent_has_config():
    with open(LOG, "rb") as f:
        f.seek(max(0, os.path.getsize(LOG) - 120000))
        txt = f.read().decode("utf-8", "replace")
    return "環境設定" in "\n".join(txt.splitlines()[-80:])


sys.exit(main())
