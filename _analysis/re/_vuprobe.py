"""_vuprobe.py — 在**所有小块堆**里找"语音播完那一刻被清掉"的那个字段。

为什么盯"播完"：实测自动翻页的时长 = 文字延时 + 语音剩余时间，
说明它是"文字延时到期时再问一句'语音还在播吗'，还在就等"。
那个被问的东西必须在**语音结束的那一刻**由"忙"变"闲"，所以以
`PC 事件 tick + 该 id 时长` 为中心去找变化，命中率高的就是它。

用法：python _analysis\\re\\_vuprobe.py [秒数=100] [块上限KB=64] [容差ms=200]
输出：_analysis\\_vu.txt
"""
import collections
import ctypes
import ctypes.wintypes as wt
import os
import re
import struct
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = os.path.join(ROOT, "_analysis", "_vu.txt")
HWND = 0x01330CB6
MENU_ITEM = (642, 273)
MENU_KEY = 0x4D
_DUR = {}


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


def vtb_dur(prefix):
    if prefix in _DUR:
        return _DUR[prefix]
    vtb = os.path.join(ROOT, "cdvaw", prefix + ".vtb")
    vpk = os.path.join(ROOT, "cdvaw", prefix + ".vpk")
    out = {}
    if os.path.exists(vtb) and os.path.exists(vpk):
        vt = open(vtb, "rb").read()
        vp = open(vpk, "rb").read()
        for k in range(len(vt) // 12):
            rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("latin1")
            off = struct.unpack_from("<I", vt, k * 12 + 8)[0]
            try:
                dsz = struct.unpack_from("<I", vp, 0x40 + off + 40)[0]
                rate = struct.unpack_from("<I", vp, 0x40 + off + 24)[0]
                if rate:
                    out[rid] = dsz / 2.0 / rate
            except Exception:
                pass
    _DUR[prefix] = out
    return out


def dur_ms(vid):
    for n in (2, 4):
        t = vtb_dur(vid[:n])
        if vid in t:
            return t[vid] * 1000.0
    return None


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


def tail_events(path, pos):
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(pos)
            chunk = f.read()
            pos = f.tell()
    except OSError:
        return out, pos
    for ln in chunk.splitlines():
        p = ln.split("\t")
        if len(p) >= 4 and p[0].isdigit() and p[1] == "PC":
            out.append((int(p[0]), p[3].strip()))
    return out, pos


def main():
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    limit = (int(sys.argv[2]) * 1024) if len(sys.argv) > 2 else 64 * 1024
    tol = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    h = open_proc()

    a = last_rec()
    time.sleep(2.5)
    if a == last_rec():
        print("自动模式没开，先打开…", flush=True)
        post_key(MENU_KEY)
        time.sleep(0.75)
        click(*MENU_ITEM)
        time.sleep(0.4)

    off = 0
    try:
        for ln in open(LOG, encoding="utf-8", errors="replace").readlines()[-50:]:
            p = ln.split("\t")
            if p[0].isdigit():
                off = int(k32.GetTickCount()) - int(p[0])
    except OSError:
        pass

    regs = small_regions(h, limit)
    print("小块区 %d 个 / %.1fMB，采 %d 秒" %
          (len(regs), sum(s for _, s in regs) / 1e6, secs), flush=True)
    prev = {}
    for base, size in regs:
        d = rd(h, base, size)
        if d and len(d) == size:
            prev[base] = np.frombuffer(d, dtype=np.uint8).copy()
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    changes, events = [], []
    t0 = time.time()
    while time.time() - t0 < secs:
        time.sleep(0.04)
        for base, size in regs:
            d = rd(h, base, size)
            if d is None or len(d) != size or base not in prev:
                continue
            cur = np.frombuffer(d, dtype=np.uint8)
            p = prev[base]
            idx = np.nonzero(cur != p)[0]
            if len(idx):
                tick = k32.GetTickCount()
                for i in idx:
                    changes.append((tick, base + int(i), int(p[i]), int(cur[i])))
                prev[base] = cur.copy()
        ev, pos = tail_events(LOG, pos)
        for (t, v) in ev:
            events.append((t + off, v))

    print("变化 %d 条，PC 事件 %d 条" % (len(changes), len(events)), flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for t, v in events:
            f.write("EV %d PC %s\n" % (t, v))
        for c in changes:
            f.write("CH %d %08X %d %d\n" % c)

    ends = [(t, v, dur_ms(v)) for t, v in events]
    ends = [(t, v, d) for (t, v, d) in ends if d]
    print("有已知时长的 PC 事件 %d 条" % len(ends), flush=True)
    score = collections.Counter()
    sample = {}
    for t, v, d in ends:
        end = t + d
        seen = set()
        for ct, addr, o, n in changes:
            if end - tol <= ct <= end + tol:
                seen.add(addr)
        for a in seen:
            score[a] += 1
    print("=== 语音播完窗口里变化的地址（命中 %d 条事件）===" % len(ends))
    for addr, n in score.most_common(40):
        vals = [(ct, o, nn) for ct, a, o, nn in changes if a == addr][:3]
        print("  %08X  命中 %d/%d   %s" % (addr, n, len(ends),
                                           "  ".join("%d->%d" % (o, nn) for _, o, nn in vals)))


main()
