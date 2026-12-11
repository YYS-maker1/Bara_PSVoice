"""_objflip.py — 对**指定地址范围**做翻转差分（自动模式开关这类"某个对象里的字段"）。

用法：
    python _objflip.py <起始地址hex> <字节数> [轮数=6]

每轮：采样 -> 点第 7 项「自動字幕送り」-> 校验状态翻过来（3 秒内正文有没有换行）-> 采样
最后列出"每一对相邻采样都变化、且严格在两组值之间交替"的字节。

默认拿的是正文消息窗口对象 self=0AAAF318（合成钩子日志里的那个）。
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
MENU_KEY = 0x4D
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


def post_key(vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(HWND, 0x0100, vk, lp)
    time.sleep(0.04)
    u32.PostMessageW(HWND, 0x0101, vk, lp | 0xC0000000)


def click(cx, cy, hold=0.35):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(HWND, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.2)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    time.sleep(0.12)


def toggle_auto():
    post_key(MENU_KEY)
    time.sleep(0.75)
    click(*MENU_ITEM)
    time.sleep(0.3)


def last_rec():
    try:
        with open(LOG, "r", encoding="utf-8", errors="replace") as f:
            data = f.readlines()[-300:]
    except OSError:
        return None
    for ln in reversed(data):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def advancing(win=3.0):
    a = last_rec()
    time.sleep(win)
    b = last_rec()
    return a is not None and b is not None and a != b


def main():
    addr = int(sys.argv[1], 16)
    n = int(sys.argv[2], 0)
    rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    h = open_proc()
    snaps, states = [], []
    st = advancing()
    snaps.append(np.frombuffer(rd(h, addr, n), dtype=np.uint8))
    states.append(st)
    print("snap0 auto=%s" % ("ON " if st else "OFF"), flush=True)
    for i in range(1, rounds):
        for _ in range(4):
            toggle_auto()
            st2 = advancing()
            if st2 != states[-1]:
                break
            print("  切换没生效，重点一次", flush=True)
        else:
            raise SystemExit("切不动了")
        states.append(st2)
        snaps.append(np.frombuffer(rd(h, addr, n), dtype=np.uint8))
        print("snap%d auto=%s" % (i, "ON " if st2 else "OFF"), flush=True)
    print("状态序列:", ["ON" if s else "OFF" for s in states], flush=True)
    p = (rounds - 1)
    m = np.ones(n, dtype=bool)
    for i in range(p):
        m &= (snaps[i] != snaps[i + 1])
    print("每对都变化：%d 个" % int(m.sum()))
    hits = []
    for off in np.nonzero(m)[0]:
        flat = [int(snaps[i][off]) for i in range(rounds)]
        if len(set(flat)) == 2 and all(flat[i] == flat[i % 2] for i in range(rounds)):
            hits.append((int(off), flat))
    print("候选：%d 个" % len(hits))
    for off, flat in hits:
        print("  %08X  %s" % (addr + off, " ".join("%d" % v for v in flat)))


main()
