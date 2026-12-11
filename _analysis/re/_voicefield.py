"""_voicefield.py — 找"引擎播一句原生语音时往哪个字段记账"（多区域版）。

每个 ~40ms 采一次若干区域，记下变化的 dword；同时抓日志里新出现的
`PC <id>`（引擎自己开播语音的时刻，单位是 GetTickCount，和这里同一个时钟）。
最后统计：哪些 (区域, 偏移) 在**每次** PC 事件前后（-250ms .. +600ms）都变了。

区域：
  CGame     = [模块 RVA 0x1AE554] 指向的对象，取前 N 字节
  MsgWin    = 正文窗口对象（合成钩子日志里的 self），取它附近一段

用法：python _analysis\\re\\_voicefield.py [秒数=100] [CGame字节=0x20000] [MsgWin字节=0x4000]
输出：_analysis\\_vfield.txt （EV/CH 两类行，可离线再分析）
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
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = os.path.join(ROOT, "_analysis", "_vfield.txt")
CGAME_RVA = 0x1AE554
MSG_RVA = 0x0AAAF318          # 合成钩子日志里的 self（正文窗口对象），下面取附近一段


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
        if len(p) >= 4 and p[0].isdigit() and p[1] in ("PC", "AV-PLAY"):
            out.append((int(p[0]), p[1], p[3].strip()))
    return out, pos


def main():
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    cg_size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x20000
    mw_size = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x4000
    h = open_proc()
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    regions = [("CG", cg, cg_size), ("MW", MSG_RVA, mw_size),
               ("MOD", mb, 0x244000)]
    print("模块 %08X" % mb, flush=True)
    for t, a, n in regions:
        print("  %s @ %08X (%X 字节)" % (t, a, n), flush=True)

    prev = {}
    for t, a, n in regions:
        b = rd(h, a, n)
        prev[t] = np.frombuffer(b, dtype=np.uint32).copy()

    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    # 日志里的 tick 是"DLL 载入之后"的相对值，和 GetTickCount 差了整个开机时长，
    # 用最后一行日志估一个偏移（日志每 40ms flush 一次，误差 <100ms）。
    off = 0
    try:
        with open(LOG, "r", encoding="utf-8", errors="replace") as f:
            for ln in f.readlines()[-50:]:
                p = ln.split("\t")
                if p[0].isdigit():
                    off = int(k32.GetTickCount()) - int(p[0])
    except OSError:
        pass
    print("日志 tick 偏移 = %d（日志 tick + 偏移 = GetTickCount）" % off, flush=True)
    changes, events = [], []
    t0 = time.time()
    while time.time() - t0 < secs:
        time.sleep(0.04)
        for t, a, n in regions:
            cur = rd(h, a, n)
            if cur is None or len(cur) != n:
                continue
            cur = np.frombuffer(cur, dtype=np.uint32)
            p = prev[t]
            if len(cur) != len(p):
                prev[t] = cur.copy()
                continue
            d = np.nonzero(cur != p)[0]
            if len(d):
                tick = k32.GetTickCount()
                for i in d:
                    changes.append((tick, t, int(i) * 4, int(p[i]), int(cur[i])))
                prev[t] = cur.copy()
        ev, pos = tail_events(LOG, pos)
        for (t, k, v) in ev:
            events.append((t + off, k, v))

    print("变化 %d 条，事件 %d 条" % (len(changes), len(events)), flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for e in events:
            f.write("EV %d %s %s\n" % e)
        for c in changes:
            f.write("CH %d %s %d %d %d\n" % c)

    nat = [e for e in events if e[1] == "PC"]
    for kind, evs in (("原生 PC", nat), ("补丁 AV-PLAY", [e for e in events if e[1] != "PC"])):
        if not evs:
            continue
        score = {}
        for tick, _, vid in evs:
            seen = {}
            for ct, t, off, o, nn in changes:
                if tick - 250 <= ct <= tick + 600:
                    seen[(t, off)] = (o, nn)
            for k, v in seen.items():
                score.setdefault(k, []).append(v)
        print("--- %s（%d 条事件）---" % (kind, len(evs)))
        for (t, off), vs in sorted(score.items(), key=lambda kv: -len(kv[1]))[:20]:
            print("  %s+0x%04X  命中 %d/%d   %s" % (t, off, len(vs), len(evs),
                                                   "  ".join("%d->%d" % v for v in vs[:4])))


main()
