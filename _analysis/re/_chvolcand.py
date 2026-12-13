"""_chvolcand.py — 找「登場人物個別音声」那 8 个值：先收集"连续 8 个 int32 都像音量"的候选，
再靠"改一个滑块 → 只重读候选地址"来确认。

比全进程快照小得多（候选只有几千条），而且不用反复拍大快照。

用法：
    python _analysis\\re\\_chvolcand.py cand _analysis\\re\\_cand.pkl
    （把某个角色的滑块拖到最小）
    python _analysis\\re\\_chvolcand.py check _analysis\\re\\_cand.pkl

check 会打印"候选里有值变化"的那些，并给出变化前后的 8 连，
变化位置靠前的（index 0..3）就是第 1/2 格滑块对应的下标。
"""
import ctypes
import ctypes.wintypes as wt
import pickle
import struct
import subprocess
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

VMIN, VMAX = -1000, 1000        # 每个元素的合理范围
MAX_REGION = 16 * 1024 * 1024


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
        if (m.State == 0x1000 and (m.Protect & 0x04 or m.Protect & 0x08)
                and m.Type == 0x20000 and size <= MAX_REGION):
            yield base, size
        addr = base + size


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return buf.raw[:got.value]
    return None


def find_cands(h):
    """收集 8 连 int32：都在 [VMIN,VMAX]、非全同、至少 3 个不为 0。"""
    cands = []
    for base, size in regions(h):
        data = rd(h, base, size)
        if not data:
            continue
        n = len(data) // 4
        if n < 8:
            continue
        arr = np.frombuffer(data[:n * 4], dtype=np.int32)
        ok = (arr >= VMIN) & (arr <= VMAX)
        # 8 连窗口内全部 ok
        win_ok = np.lib.stride_tricks.sliding_window_view(ok, 8).all(axis=1)
        idx = np.nonzero(win_ok)[0]
        for i in idx:
            v = arr[i:i + 8]
            if (v == v[0]).all():
                continue
            if int((v != 0).sum()) < 3:
                continue
            cands.append((int(base) + int(i) * 4, tuple(int(x) for x in v)))
    return cands


def cmd_cand(h, path):
    c = find_cands(h)
    with open(path, "wb") as f:
        pickle.dump(c, f)
    print("候选 %d 条 -> %s" % (len(c), path))


def cmd_check(h, path):
    with open(path, "rb") as f:
        c = pickle.load(f)
    hits = 0
    for addr, old in c:
        d = rd(h, addr, 32)
        if not d or len(d) < 32:
            continue
        new = struct.unpack("<8i", d)
        if new != old:
            hits += 1
            diffidx = [i for i in range(8) if new[i] != old[i]]
            print("  %08X  idx=%s" % (addr, diffidx))
            print("     old=%s" % (old,))
            print("     new=%s" % (new,))
            if hits >= 40:
                print("  …（只显示前 40 条）")
                break
    print("变化候选 %d 条（共 %d）" % (hits, len(c)))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "cand"
    h = open_proc()
    if cmd == "cand":
        cmd_cand(h, sys.argv[2])
    elif cmd == "check":
        cmd_check(h, sys.argv[2])
    else:
        raise SystemExit(__doc__)


main()
