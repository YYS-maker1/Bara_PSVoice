"""_autotog7.py — 自动模式开关：多轮翻转差分，状态用"正文有没有推进"判定。

为什么不用玫瑰/菜单底色判状态：这一章的背景本身就是满屏红玫瑰，颜色判定全废。
所以状态只认一条：**3 秒内日志里 REC2 的 (chap,rec) 有没有变**（选项画面会误判，避开即可）。

每轮：采样 -> 点第 7 项「自動字幕送り」-> 校验状态翻过来了 -> 采样 ...
最后取"每一对相邻采样都变化 + 值只在 0/1 之间翻"的字节。

用法：python _autotog7.py [轮数=6] [堆块上限KB=256] [bool|all]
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
psapi = ctypes.WinDLL("psapi", use_last_error=True)

HWND = 0x01330CB6
MENU_ITEM = (642, 273)
IMG_SIZE = 0x244000
MENU_KEY = 0x4D
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
REC_RE = re.compile(r"REC2\t\d+\tchap=(\d+) rec=(\d+)")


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


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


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


def snap(h, mb, regs):
    mod = np.frombuffer(rd(h, mb, IMG_SIZE), dtype=np.uint8)
    heap = {}
    for base, size in regs:
        d = rd(h, base, size)
        if d and len(d) == size:
            heap[base] = np.frombuffer(d, dtype=np.uint8)
    return mod, heap


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    limit = (int(sys.argv[2]) * 1024) if len(sys.argv) > 2 else 256 * 1024
    all_mode = len(sys.argv) > 3 and sys.argv[3] == "all"
    h = open_proc()
    mb = mod_base(h)
    regs = small_regions(h, limit)
    print("模块 %08X；小块区 %d 个 / %.1fMB" % (mb, len(regs), sum(s for _, s in regs) / 1e6),
          flush=True)
    st = advancing()
    snaps, states = [snap(h, mb, regs)], [st]
    print("snap0 auto=%s" % ("ON " if st else "OFF"), flush=True)
    for i in range(1, rounds):
        ok = False
        for _ in range(4):
            toggle_auto()
            st2 = advancing()
            if st2 != states[-1]:
                ok = True
                break
            print("  切换没生效，重点一次", flush=True)
        if not ok:
            raise SystemExit("切不动了（可能进了选项/别的画面）")
        states.append(st2)
        snaps.append(snap(h, mb, regs))
        print("snap%d auto=%s" % (i, "ON " if st2 else "OFF"), flush=True)
    print("状态序列:", ["ON" if s else "OFF" for s in states], flush=True)

    def diffset(pa, pb):
        out = {}
        a, b = pa[0], pb[0]
        n = min(len(a), len(b))
        for off in np.nonzero(a[:n] != b[:n])[0]:
            out[int(off)] = (int(a[off]), int(b[off]))
        for base in set(pa[1]) & set(pb[1]):
            x, y = pa[1][base], pb[1][base]
            m = min(len(x), len(y))
            for off in np.nonzero(x[:m] != y[:m])[0]:
                out[base + int(off)] = (int(x[off]), int(y[off]))
        return out

    pairs = [diffset(snaps[i], snaps[i + 1]) for i in range(rounds - 1)]
    for i, p in enumerate(pairs):
        print("pair %d: %d 个字节变化" % (i, len(p)), flush=True)
    inter = set(pairs[0])
    for p in pairs[1:]:
        inter &= set(p)
    print("每对都变化：%d 个" % len(inter), flush=True)
    cands = []
    for addr in sorted(inter):
        vals = [pairs[i][addr] for i in range(len(pairs))]
        flat = [v[0] for v in vals] + [vals[-1][1]]
        if len(set(flat)) == 2 and all(flat[i] == flat[i % 2] for i in range(len(flat))):
            cands.append((addr, vals))
    print("候选（严格交替、两个值）：%d 个" % len(cands), flush=True)
    for addr, vals in cands[:200]:
        print("  %08X  " % addr + "  ".join("%d->%d" % v for v in vals))


main()
