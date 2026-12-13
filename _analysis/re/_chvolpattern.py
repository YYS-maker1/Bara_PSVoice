"""_chvolpattern.py — 用"把 8 个滑块摆成固定图案"来一次性定位角色音量数组。

比快照 diff 靠谱得多：先把 8 个滑块点成 3 值循环���图案
    slot1=最小 slot2=中 slot3=最大 slot4=最小 slot5=中 slot6=最大 slot7=最小 slot8=中
然后在进程内存里找 **连续 8 个 4 字节值，恰好是 3 个不同值、按 v0<v1<v2 循环** 的窗口。
随机数据几乎不可能命中，所以一次就能定位，而且顺带得到"值 → 滑块位置"的换算关系。

int32 与 float32 各试一遍。

用法：
    python _analysis\\re\\_chvolpattern.py set      # 按图案点滑块（游戏要在第 3 页）
    python _analysis\\re\\_chvolpattern.py scan
    python _analysis\\re\\_chvolpattern.py restore  # 8 个都点回最大
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PY = r"C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
ROOT = r"D:\Cyc Rose\Bara_re"
MAX_REGION = 64 * 1024 * 1024

# 客户区坐标：左列 x 84..212，右列 x 242..367；四行 y = 203 / 323 / 443 / 563
COLS = {"L": (86, 148, 210), "R": (244, 305, 365)}
ROWS = (203, 323, 443, 563)
# 3 值循环图案：min, mid, max
PATTERN = ["min", "mid", "max", "min", "mid", "max", "min", "mid"]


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


def click(x, y):
    subprocess.run([PY, ROOT + r"\_analysis\re\_win.py", "click", str(x), str(y)],
                   check=False, stdout=subprocess.DEVNULL)
    time.sleep(0.25)


def slot_xy(i, where):
    col = "L" if i % 2 == 0 else "R"
    row = ROWS[i // 2]
    k = {"min": 0, "mid": 1, "max": 2}[where]
    return COLS[col][k], row


def cmd_set(h):
    for i, where in enumerate(PATTERN):
        x, y = slot_xy(i, where)
        click(x, y)
        print("  slot%d -> %s at (%d,%d)" % (i + 1, where, x, y))
    time.sleep(0.6)


def cmd_restore(h):
    for i in range(8):
        x, y = slot_xy(i, "max")
        click(x, y)
        print("  slot%d -> max at (%d,%d)" % (i + 1, x, y))
    time.sleep(0.6)


def scan_int(a):
    """8 连 int32：3 个值按周期 3 循环，且大致是等差数列（滑块 min/mid/max）。"""
    win = np.lib.stride_tricks.sliding_window_view(a, 8)
    v0, v1, v2 = win[:, 0], win[:, 1], win[:, 2]
    p = ((win[:, 3] == v0) & (win[:, 6] == v0) &
         (win[:, 4] == v1) & (win[:, 7] == v1) &
         (win[:, 5] == v2))
    small = (np.abs(v0) <= 1000) & (np.abs(v1) <= 1000) & (np.abs(v2) <= 1000)
    o = (v0 < v1) & (v1 < v2)
    d1, d2 = v1 - v0, v2 - v1
    ap = np.abs(d1 - d2) <= np.maximum(1, (v2 - v0) // 10)
    return np.nonzero(p & o & small & ap)[0]


def scan_flt(a):
    """同一图案的 float32 版。"""
    win = np.lib.stride_tricks.sliding_window_view(a, 8)
    v0, v1, v2 = win[:, 0], win[:, 1], win[:, 2]
    p = ((win[:, 3] == v0) & (win[:, 6] == v0) &
         (win[:, 4] == v1) & (win[:, 7] == v1) &
         (win[:, 5] == v2))
    with np.errstate(invalid="ignore"):
        small = (np.abs(v0) <= 1000) & (np.abs(v1) <= 1000) & (np.abs(v2) <= 1000)
        o = (v0 < v1) & (v1 < v2)
        d1, d2 = v1 - v0, v2 - v1
        ap = np.abs(d1 - d2) <= np.maximum(0.01, (v2 - v0) * 0.1)
    return np.nonzero(p & small & o & ap)[0]


def cmd_scan(h):
    hits = []
    for base, size in regions(h):
        buf = (ctypes.c_char * size)()
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size,
                                     ctypes.byref(got)):
            continue
        n = got.value // 4 * 4
        if n < 32:
            continue
        raw = buf.raw[:n]
        ai = np.frombuffer(raw, dtype=np.int32)
        for i in scan_int(ai):
            hits.append((int(base) + int(i) * 4, "int",
                         tuple(int(x) for x in ai[i:i + 8])))
        af = np.frombuffer(raw, dtype=np.float32).copy()
        for i in scan_flt(af):
            hits.append((int(base) + int(i) * 4, "flt",
                         tuple(round(float(x), 4) for x in af[i:i + 8])))
        if len(hits) > 400:
            break
    print("命中 %d 条" % len(hits))
    for addr, kind, vals in hits[:60]:
        print("  %08X %s %s" % (addr, kind, vals))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    h = open_proc()
    if cmd == "set":
        cmd_set(h)
    elif cmd == "restore":
        cmd_restore(h)
    elif cmd == "scan":
        cmd_scan(h)
    else:
        raise SystemExit(__doc__)


main()
