"""_valscan.py — 直接按"数值"找字段：在两条不同时长的语音行上各扫一次，取地址交集。

原理：如果引擎把"这一行语音多长"存下来了，那么这一行的存活期间，
内存里某个 dword 就应当 ≈ 该语音的毫秒数。两条时长不同的行各自扫一遍，
**两次都命中的地址** 就是那个字段（值分别是两条的时长）。

用法：python _analysis\\re\\_valscan.py [条数=4]
"""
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

ROOT = r"D:\Cyc Rose\Bara_re"
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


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


def regions(h, limit=16 * 1024 * 1024):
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


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


_DUR = {}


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


def scan_near(h, target, tol):
    """返回 {地址: 值}：所有 dword 落在 [target-tol, target+tol] 的位置"""
    out = {}
    lo, hi = target - tol, target + tol
    for base, size in regions(h):
        d = rd(h, base, size)
        if not d or len(d) < 4:
            continue
        a = np.frombuffer(d, dtype=np.uint32)
        m = (a >= lo) & (a <= hi)
        for i in np.nonzero(m)[0]:
            out[base + int(i) * 4] = int(a[i])
    return out


def tail(path, pos):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(pos)
            chunk = f.read()
            pos = f.tell()
    except OSError:
        return [], pos
    pcs = []
    for ln in chunk.splitlines():
        p = ln.split("\t")
        if len(p) >= 4 and p[0].isdigit() and p[1] == "PC":
            pcs.append((int(p[0]), p[3].strip()))
    return pcs, pos


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    h = open_proc()
    pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    rounds = []
    t_end = time.time() + 240
    while len(rounds) < want and time.time() < t_end:
        ev, pos = tail(LOG, pos)
        hit = None
        for t, vid in ev:
            d = dur_ms(vid)
            if d and 1500 <= d <= 20000:
                hit = (vid, d)
        if not hit:
            time.sleep(0.05)
            continue
        vid, d = hit
        time.sleep(0.35)                     # 等它稳定下来
        st = scan_near(h, d, 300)
        print("  %s  %.0fms -> 命中 %d 个 dword" % (vid, d, len(st)), flush=True)
        if st:
            rounds.append((vid, d, st))
        time.sleep(0.2)

    if len(rounds) < 2:
        print("有效样本不足（%d）" % len(rounds))
        return
    common = set(rounds[0][2])
    for _, _, st in rounds[1:]:
        common &= set(st)
    print("\n=== 各轮都出现的地址：%d 个 ===" % len(common))
    for addr in sorted(common)[:40]:
        vals = ", ".join("%s:%.0f" % (r[0], r[2][addr]) for r in rounds)
        print("  %08X  %s" % (addr, vals))


main()
