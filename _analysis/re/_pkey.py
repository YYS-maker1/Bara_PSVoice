"""_pkey.py — 给游戏窗口 PostMessage 一个按键（这个引擎只认 PostMessage 的键，
SendInput/keybd_event 时灵时不灵，见 判定_自动模式_等语音吗.md §7.2）。

用法: python _analysis/re/_pkey.py 0x4D [次数]
"""
import ctypes
import sys
import time

vk = int(sys.argv[1], 0)
times = int(sys.argv[2]) if len(sys.argv) > 2 else 1

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_win"]                    # _win.py 末尾会直接跑 main()，别让它吃掉我们的参数
from _win import main_win, bring                      # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
w = main_win()
hwnd = w["hwnd"]
bring(hwnd)
scan = u32.MapVirtualKeyW(vk, 0)
for i in range(times):
    lp = 1 | (scan << 16)
    u32.PostMessageW(hwnd, WM_KEYDOWN, vk, lp)
    time.sleep(0.08)
    u32.PostMessageW(hwnd, WM_KEYUP, vk, lp | 0xC0000000)
    time.sleep(0.5)
print("posted vk=0x%02X scan=%d times=%d hwnd=%08X" % (vk, scan, times, hwnd))
