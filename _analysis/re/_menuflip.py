"""_menuflip.py — 抓「点一次 自動字幕送り 到底改了哪几个字节」。

为什么这条最干净：
  · 自动模式**关着**的时候正文是冻结的（不会自己翻页），
  · 菜单在点之前 600ms 才打开、点完才关，所以"打开/关闭菜单"的动画落在窗口外，
  · 于是：以**点击时刻**为中心 ±180ms 的窗口里，全进程小堆块上变化过的字节，
    就是菜单项 handler 写的东西 —— 自动模式开关必定在其中。

用法：python _analysis\\re\\_menuflip.py [点击次数=10] [块上限KB=64]
"""
import bisect
import collections
import ctypes
import ctypes.wintypes as wt
import os
import re
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
HWND = 0x01330CB6
MENU_ITEM = (642, 273)
MENU_KEY = 0x4D
WIN = 180


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0438, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def small_regions(h, limit):
    addr, m = 0x10000, MBI()
    out = []
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if (m.State == 0x1000 and not (m.Protect & 0x101)
                and m.Type != 0x40000 and size <= limit):
            out.append((base, size))
        addr = base + size
    return out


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


def click(cx, cy, hold=0.30):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(HWND, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.15)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)
    t = k32.GetTickCount()
    time.sleep(0.1)
    return t


REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


def last_rec():
    try:
        d = open(LOG, encoding="utf-8", errors="replace").readlines()[-200:]
    except OSError:
        return None
    for ln in reversed(d):
        m = REC_RE.search(ln)
        if m:
            return (int(m.group(1)), int(m.group(2)))
    return None


def main():
    nth = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    limit = (int(sys.argv[2]) * 1024) if len(sys.argv) > 2 else 64 * 1024
    h = open_proc()
    regs = small_regions(h, limit)
    print("小块区 %d 个 / %.1fMB" % (len(regs), sum(s for _, s in regs) / 1e6), flush=True)

    # 先把自动模式关掉（正文冻结，噪声最小）
    a = last_rec()
    time.sleep(3.0)
    if a != last_rec():
        print("自动模式开着 -> 先关掉", flush=True)
        post_key(MENU_KEY)
        time.sleep(0.7)
        click(*MENU_ITEM)
        time.sleep(0.5)
        a = last_rec()
        time.sleep(3.0)
        print("现在还会自己翻页吗：", a != last_rec(), flush=True)

    prev = {}
    for base, size in regs:
        d = rd(h, base, size)
        if d and len(d) == size:
            prev[base] = np.frombuffer(d, dtype=np.uint8).copy()
    changes = []
    clicks = []
    stop = [False]

    # 采样 + 点击交替：先点一次菜单打开，再点项切换，循环
    for i in range(nth):
        post_key(MENU_KEY)
        time.sleep(0.65)
        t = click(*MENU_ITEM)
        clicks.append(t)
        # 点完立刻多采几轮，把 ±180ms 覆盖掉
        t_end = k32.GetTickCount() + 320
        while k32.GetTickCount() < t_end:
            for base, size in regs:
                d = rd(h, base, size)
                if d is None or len(d) != size or base not in prev:
                    continue
                cur = np.frombuffer(d, dtype=np.uint8)
                p = prev[base]
                idx = np.nonzero(cur != p)[0]
                if len(idx):
                    tick = k32.GetTickCount()
                    for j in idx:
                        changes.append((tick, base + int(j), int(p[j]), int(cur[j])))
                    prev[base] = cur.copy()
            time.sleep(0.02)
        # 再等一会儿，免得下一次的菜单打开落进上一个窗口
        time.sleep(0.5)

    print("点击 %d 次，变化 %d 条" % (len(clicks), len(changes)), flush=True)
    # 按地址建时间线，再做二分匹配（直接双层循环是 O(地址x点击x变化)，跑不完）
    tl = collections.defaultdict(list)
    for ct, a, o, n in changes:
        tl[a].append((ct, o, n))
    score = {}
    for addr, seq in tl.items():
        seq.sort()
        times = [s[0] for s in seq]
        hit = 0
        for t in clicks:
            lo = bisect.bisect_left(times, t - WIN)
            hi = bisect.bisect_right(times, t + WIN)
            if hi > lo:
                hit += 1
        if hit:
            score[addr] = hit
    print("=== 每次点击都变过的地址 ===")
    for addr, n in sorted(score.items(), key=lambda kv: -kv[1])[:40]:
        if n < len(clicks):
            continue
        vals = [(o, nn) for _, o, nn in tl[addr][:6]]
        print("  %08X  %d/%d   %s" % (addr, n, len(clicks),
                                      "  ".join("%d->%d" % v for v in vals)))
    print("--- 命中过、且值只在 0/1 之间翻的 ---")
    for addr, n in sorted(score.items(), key=lambda kv: -kv[1])[:60]:
        if n >= len(clicks):
            continue
        vals = [(o, nn) for _, o, nn in tl[addr][:12]]
        if len(vals) >= 2 and all(v in ((0, 1), (1, 0)) for v in vals):
            print("  %08X  %d/%d   %s" % (addr, n, len(clicks),
                                          "  ".join("%d->%d" % v for v in vals)))


main()
