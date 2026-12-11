"""_vmprobe.py — 找"语音期间为真、前后为假"的那个字段（自动翻页的等待闸）。

判据（比"开播/播完各看一次"稳得多）：
    value(t-250ms) == value(t+dur+250ms)  !=  value(t+dur/2)
即"语音开播前是这个值、播完之后又回到这个值、中间不一样"。
这样的字段就是"语音还在播"的标记。

采样区：三个脚本 VM（日志 `VMNEW vm=XXXXXXXX`）+ CGame 通道区。
用法：python _analysis\\re\\_vmprobe.py [秒数=110] [容差ms=250]
"""
import bisect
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
HWND = 0x01330CB6
MENU_ITEM = (642, 273)
MENU_KEY = 0x4D
CGAME_RVA = 0x1AE554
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


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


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
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 110
    tol = int(sys.argv[2]) if len(sys.argv) > 2 else 250
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")

    vms = []
    for ln in open(LOG, encoding="utf-8", errors="replace"):
        if "\tVMNEW\t" in ln:
            m = re.search(r"vm=([0-9A-F]{8})", ln)
            if m and int(m.group(1), 16) not in vms:
                vms.append(int(m.group(1), 16))
    # 正文窗口对象（合成钩子 self）和音频管理器（LoadPack 的 this）也一起盯
    mw = am = 0
    try:
        txt = open(LOG, encoding="utf-8", errors="replace").read()[-600000:]
        h1 = re.findall(r"self=([0-9A-F]{6,8})", txt)
        if h1:
            mw = int(h1[-1], 16)
        h2 = re.findall(r"\tLOAD\t(\d+)\t", txt)
        if h2:
            am = int(h2[-1])
    except OSError:
        pass
    regions = [("VM%d" % i, v, 0, 0x2000) for i, v in enumerate(vms)]
    regions.append(("CG", cg, 0x6D00, 0xB00))
    if mw:
        regions.append(("MW", mw, 0, 0x2000))
    if am:
        regions.append(("AM", am, 0, 0x8000))
    print("VM: %s  CGame=%08X  MW=%08X  AM=%08X" %
          ([hex(v) for v in vms], cg, mw, am), flush=True)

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

    prev, init = {}, {}
    for tag, base, o0, ln in regions:
        d = rd(h, base + o0, ln)
        if d and len(d) == ln:
            prev[tag] = np.frombuffer(d, dtype=np.uint32).copy()
            init[tag] = prev[tag].copy()
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    changes, events = [], []
    t0 = time.time()
    tstart = k32.GetTickCount()
    while time.time() - t0 < secs:
        time.sleep(0.025)
        for tag, base, o0, ln in regions:
            if tag not in prev:
                continue
            d = rd(h, base + o0, ln)
            if d is None or len(d) != ln:
                continue
            cur = np.frombuffer(d, dtype=np.uint32)
            idx = np.nonzero(cur != prev[tag])[0]
            if len(idx):
                tick = k32.GetTickCount()
                for i in idx:
                    changes.append((tag, int(i), tick, int(prev[tag][i]), int(cur[i])))
                prev[tag] = cur.copy()
        ev, pos = tail_events(LOG, pos)
        for (t, v) in ev:
            events.append((t + off, v))

    print("变化 %d 条，PC 事件 %d 条" % (len(changes), len(events)), flush=True)

    # 每个 (tag, idx) 的时间线
    tl = {}
    for tag, i, tick, o, n in changes:
        tl.setdefault((tag, i), []).append((tick, n))
    for k in tl:
        tl[k].sort()

    def val(tag, i, t):
        seq = tl.get((tag, i))
        base_v = int(init[tag][i]) if tag in init else 0
        if not seq:
            return base_v
        j = bisect.bisect_right([s[0] for s in seq], t)
        return seq[j - 1][1] if j else base_v

    evs = [(t, v, dur_ms(v)) for t, v in events]
    evs = [(t, v, d) for t, v, d in evs if d and d > 800]
    print("可用于判据的事件（时长>0.8s）%d 条" % len(evs), flush=True)
    for t, v, d in evs:
        print("  %8d %s %.1fs" % (t, v, d / 1000), flush=True)

    hits = []
    for tag, base, o0, ln in regions:
        if tag not in init:
            continue
        for i in range(ln // 4):
            ok = 0
            for t, v, d in evs:
                a_ = val(tag, i, t - tol)
                b_ = val(tag, i, t + int(d / 2))
                c_ = val(tag, i, t + d + tol)
                if a_ == c_ and a_ != b_:
                    ok += 1
            if evs and ok >= max(2, len(evs) - 1):
                hits.append((ok, tag, o0 + i * 4,
                             [(val(tag, i, t - tol), val(tag, i, t + int(d / 2)),
                               val(tag, i, t + d + tol)) for t, v, d in evs]))
    print("\n=== 「语音期间不同、前后相同」的字段 ===")
    for ok, tag, o, samples in sorted(hits, reverse=True)[:40]:
        print("  %s+%04X  命中 %d/%d   前/中/后: %s" %
              (tag, o, ok, len(evs), " ".join("%d/%d/%d" % s for s in samples[:3])))


main()
