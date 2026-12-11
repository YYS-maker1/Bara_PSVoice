"""_autotog2.py — 自动模式开关：小区域内存的"翻转差分"（numpy）。

只取 size <= LIMIT 的已提交私有区（大的图/音缓冲跳过），做 4 次采样：
    snap0(态X) -> 点一次自動字幕送り -> snap1(态Y) -> 点 -> snap2(态X) -> 点 -> snap3(态Y)
候选 = snap0==snap2 且 snap1==snap3 且 snap0!=snap1 的字节。

用法：python _autotog2.py [LIMIT_MB]
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)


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


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def regions(h, limit):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if (m.State == 0x1000 and not (m.Protect & 0x101)
                and m.Type != 0x40000 and size <= limit):
            yield base, size
        addr = base + size


def post_key(vk):
    scan = u32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    u32.PostMessageW(HWND, 0x0100, vk, lp)
    time.sleep(0.04)
    u32.PostMessageW(HWND, 0x0101, vk, lp | 0xC0000000)
    time.sleep(0.05)


def click(cx, cy, hold=0.35):
    p = wt.POINT(0, 0)
    u32.ClientToScreen(HWND, ctypes.byref(p))
    u32.SetCursorPos(p.x + cx, p.y + cy)
    time.sleep(0.2)
    u32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(hold)
    u32.mouse_event(0x0004, 0, 0, 0, None)


def toggle_auto():
    post_key(0x4F)
    time.sleep(0.7)
    click(*MENU_ITEM)
    time.sleep(0.4)


def snap(h, limit):
    d = {}
    for base, size in regions(h, limit):
        b = rd(h, base, size)
        if b and len(b) == size:
            d[base] = np.frombuffer(b, dtype=np.uint8)
    return d


def main():
    limit = int(sys.argv[1]) * 1024 * 1024 if len(sys.argv) > 1 else 1024 * 1024
    h = open_proc()
    snaps = []
    for i in range(4):
        s = snap(h, limit)
        tot = sum(len(v) for v in s.values())
        print("snap%d regions=%d %.1fMB" % (i, len(s), tot / 1e6), flush=True)
        snaps.append(s)
        if i < 3:
            toggle_auto()
            print("  toggled", flush=True)
    common = set(snaps[0]) & set(snaps[1]) & set(snaps[2]) & set(snaps[3])
    print("公共区 %d" % len(common))
    A, B, C, D = snaps
    hits = []
    for base in sorted(common):
        a, b, c, d = A[base], B[base], C[base], D[base]
        n = min(len(a), len(b), len(c), len(d))
        a, b, c, d = a[:n], b[:n], c[:n], d[:n]
        m = (a == c) & (b == d) & (a != b)
        m = m & (((a == 0) & (b == 1)) | ((a == 1) & (b == 0)))
        for off in np.nonzero(m)[0]:
            hits.append((base + int(off), int(a[off]), int(b[off])))
    print("候选字节 %d 个：" % len(hits))
    for addr, x, y in hits[:400]:
        print("  %08X  %d -> %d" % (addr, x, y))


main()
