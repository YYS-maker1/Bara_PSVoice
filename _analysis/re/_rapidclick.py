# -*- coding: utf-8 -*-
"""Rapid client-area clicks for overlap tests."""
import ctypes
import ctypes.wintypes as wt
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis\re")
_argv = sys.argv
sys.argv = ["_win"]
from _win import main_win, bring, client_origin  # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32
count = int(sys.argv[1]) if len(sys.argv) > 1 else 4
hold = int(sys.argv[2]) if len(sys.argv) > 2 else 320
gap = int(sys.argv[3]) if len(sys.argv) > 3 else 60
x = int(sys.argv[4]) if len(sys.argv) > 4 else 180
y = int(sys.argv[5]) if len(sys.argv) > 5 else 470

w = main_win()
hwnd = w["hwnd"]
bring(hwnd)
ox, oy = client_origin(hwnd)
for i in range(count):
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.03)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    print("click", i + 1, flush=True)
    time.sleep(gap / 1000.0)
