"""_chvolpat2.py — 按"滑块图案"搜角色音量：元素宽度 1/2/4 字节都试。

背景：设置页第 3 页有 8 条滑块。把它们的值摆成周期 3 的图案
    slot1=最小 slot2=中 slot3=最大 slot4=最小 slot5=中 slot6=最大 slot7=最小 slot8=中
然后在进程内存里找"连续 8 个元素，恰好是 3 个值按 v0<v1<v2 循环"的窗口。

音量这种字段很可能是 **1 字节或 2 字节**（0..100 或 -100..100），
之前只按 int32 找所以没命中。

用法：
    python _analysis\\re\\_chvolpat2.py
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
MAX_REGION = 64 * 1024 * 1024


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    row = out.splitlines()[0]
    if "No tasks" in row or row.count('","') < 1:
        raise SystemExit("游戏没在跑")
    return int(row.split('","')[1])


def open_proc():
    h = k32.OpenProcess(0x0410, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess 失败")
    return h


def regions(h):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if (m.State == 0x1000 and (m.Protect & 0xCC) and not (m.Protect & 0x100)
                and m.Type == 0x20000 and size <= MAX_REGION):
            yield base, size
        addr = base + size


def hits_for(a, lo, hi):
    """a: 1D 整数数组；返回满足"8 连 = (v0,v1,v2) 周期 3、v0<v1<v2、等差"的起始下标。"""
    if len(a) < 8:
        return np.zeros(0, dtype=np.int64)
    win = np.lib.stride_tricks.sliding_window_view(a, 8)
    v0 = win[:, 0].astype(np.int64); v1 = win[:, 1].astype(np.int64); v2 = win[:, 2].astype(np.int64)
    p = ((win[:, 3] == win[:, 0]) & (win[:, 6] == win[:, 0]) &
         (win[:, 4] == win[:, 1]) & (win[:, 7] == win[:, 1]) &
         (win[:, 5] == win[:, 2]))
    small = (np.abs(v0) <= hi) & (np.abs(v1) <= hi) & (np.abs(v2) <= hi) & \
            (np.abs(v0) >= lo) & (np.abs(v1) >= lo) & (np.abs(v2) >= lo)
    o = (v0 < v1) & (v1 < v2)
    d1, d2 = v1 - v0, v2 - v1
    ap = np.abs(d1 - d2) <= np.maximum(1, (v2 - v0) // 10)
    return np.nonzero(p & small & o & ap)[0]


def main():
    h = open_proc()
    found = []
    for base, size in regions(h):
        buf = (ctypes.c_char * size)()
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
            continue
        raw = buf.raw[:got.value]
        for kind, dt, hi in (("u8", np.uint8, 255), ("i8", np.int8, 127),
                             ("i16", np.int16, 32767), ("i32", np.int32, 1000)):
            n = len(raw) // np.dtype(dt).itemsize * np.dtype(dt).itemsize
            arr = np.frombuffer(raw[:n], dtype=dt)
            idx = hits_for(arr, 0, hi)
            for i in idx[:20]:
                vals = tuple(int(x) for x in arr[i:i + 8])
                found.append((int(base) + int(i) * np.dtype(dt).itemsize, kind, vals))
        if len(found) > 600:
            break
    print("命中 %d 条" % len(found))
    seen = {}
    for addr, kind, vals in found:
        key = (kind, vals)
        seen.setdefault(key, []).append(addr)
    for (kind, vals), addrs in sorted(seen.items(), key=lambda kv: -len(kv[1]))[:40]:
        print("  %-3s %-40s x%d  e.g. %08X" % (kind, str(vals), len(addrs), addrs[0]))


main()
