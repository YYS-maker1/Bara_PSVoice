"""_reload_and_advance.py — 读同一个存档，然后按固定节奏推进 N 句（A/B 实验用）。

用法: python _analysis/_reload_and_advance.py [页内第几个=1] [推进次数=20] [间隔ms=1200]
      （存档页固定用第 2 排第 2 个 = data5/日向+月村那类；页号用当前页）
"""
import ctypes
import os
import sys
import time

slot = int(sys.argv[1]) if len(sys.argv) > 1 else 5
times = int(sys.argv[2]) if len(sys.argv) > 2 else 20
gap = int(sys.argv[3]) if len(sys.argv) > 3 else 1200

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
    time.sleep(0.4)

SLOTS = {1: (151, 147), 2: (317, 147), 3: (482, 147), 4: (649, 147),
         5: (151, 271), 6: (317, 271), 7: (482, 271), 8: (649, 271)}


def click(hwnd, x, y, hold=450, wait=0.5):
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.12)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)


def main():
    if os.path.exists(LOG):
        off = os.path.getsize(LOG)
    else:
        off = 0
    w = main_win()
    hwnd = w["hwnd"]
    bring(hwnd)

    post_key(hwnd, 0x4D)                 # MENU
    time.sleep(1.2)
    click(hwnd, 607, 110, 450, 1.2)      # 読込
    time.sleep(1.5)
    x, y = SLOTS[slot]
    click(hwnd, x, y, 450, 4.0)          # 点存档
    time.sleep(2.5)

    for i in range(times):
        click(hwnd, 180, 470, 450, gap / 1000.0)
    print("OFFSET=%d" % off)
    print("推进 %d 句完成（间隔 %dms，槽位 %d）" % (times, gap, slot))


main()
