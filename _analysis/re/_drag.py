"""_drag.py — 在客户区里拖一下（滑条要用）。这个引擎的点击/拖动都认 mouse_event。

用法: python _analysis/re/_drag.py x1 y1 x2 y2 [步数]
"""
import ctypes
import sys
import time

x1, y1, x2, y2 = (int(a) for a in sys.argv[1:5])
steps = int(sys.argv[5]) if len(sys.argv) > 5 else 20

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_win"]
from _win import main_win, bring, client_origin    # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32

w = main_win()
hwnd = w["hwnd"]
bring(hwnd)
ox, oy = client_origin(hwnd)
u32.SetCursorPos(ox + x1, oy + y1)
time.sleep(0.2)
u32.mouse_event(0x0002, 0, 0, 0, 0)            # LEFTDOWN
time.sleep(0.2)
for i in range(1, steps + 1):
    u32.SetCursorPos(ox + int(x1 + (x2 - x1) * i / steps),
                     oy + int(y1 + (y2 - y1) * i / steps))
    time.sleep(0.05)
time.sleep(0.2)
u32.mouse_event(0x0004, 0, 0, 0, 0)            # LEFTUP
print("drag (%d,%d) -> (%d,%d) steps=%d" % (x1, y1, x2, y2, steps))
