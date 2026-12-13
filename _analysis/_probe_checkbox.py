"""_probe_checkbox.py — 确认「環境設定」页里「音声継続」勾选框到底改的是哪个内存位。

做法：反复「开配置 → 读 +0x114 → 点一个候选坐标 → 再读」，值一变就报出坐标。
配置页是否真的开了，用日志里有没有「環境設定」文本来判断（不依赖截图）。

用法: python _analysis/_probe_checkbox.py
"""
import ctypes
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "re"))
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = ["_win"]
from _win import main_win, bring, client_origin             # noqa: E402
sys.argv = _argv

u32 = ctypes.windll.user32
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101

CANDS = [(337, 505), (337, 512), (337, 498), (345, 505), (330, 505),
         (337, 490), (337, 520), (352, 505)]


def post_key(hwnd, vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(hwnd, WM_KEYDOWN, vk, lp)
    time.sleep(0.08)
    u32.PostMessageW(hwnd, WM_KEYUP, vk, lp | 0xC0000000)


def click(hwnd, x, y, hold=450, wait=0.7):
    ox, oy = client_origin(hwnd)
    u32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.12)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(hold / 1000.0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)


def p114(h):
    base = C.module_base(h)
    cg = C.rd(h, base + 0x1AE554)
    snd = C.rd(h, cg + 0x364)
    return C.rd(h, snd + 0x114)


def tail_has_config():
    try:
        with open(LOG, "rb") as f:
            f.seek(max(0, os.path.getsize(LOG) - 150000))
            txt = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    return any("環境設定" in l for l in txt.splitlines()[-60:])


def main():
    pid = C.find_pid()
    if not pid:
        print("找不到 Bara_re.exe")
        return 1
    h = C.k32.OpenProcess(C.PROCESS_QUERY_INFORMATION | C.PROCESS_VM_READ, False, pid)
    w = main_win()
    hwnd = w["hwnd"]
    bring(hwnd)
    v0 = p114(h)
    print("起始 +0x114 = %d (bit0=%d)" % (v0, v0 & 1))

    for (x, y) in CANDS:
        for attempt in (1, 2):
            post_key(hwnd, 0x4D)
            time.sleep(1.1)
            click(hwnd, 607, 137, 450, 1.5)
            time.sleep(1.2)
            if tail_has_config():
                break
            print("  配置没开成，重试 (%d,%d)" % (x, y))
        else:
            continue                          # 两次都没开成，换下一个候选

        before = p114(h)
        click(hwnd, x, y, 450, 0.9)
        after = p114(h)
        print("  点 (%3d,%3d): +0x114 %d -> %d %s"
              % (x, y, before, after, "  ★ 变了！" if before != after else ""))
        if before != after:
            print("★ 勾选框坐标 = (%d,%d)，它改的是 +0x114（bit%d）"
                  % (x, y, (before ^ after).bit_length() - 1))
            C.k32.CloseHandle(h)
            return 0
        # 配置被点关掉了就继续换下一个候选
    print("候选里没有一个改到 +0x114")
    C.k32.CloseHandle(h)
    return 1


sys.exit(main())
