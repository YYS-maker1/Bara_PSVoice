"""_chvolscan.py — 用"快照 A/B + 小整数过滤"找出「登場人物個別音声」那 8 个值在内存里。

思路：设置页面里静止时拍一次快照，把**某个角色滑块**从中间拖到最小，再拍一次，
两次的差集里凡是"小整数"（|v| ≤ 1000）的地址就是候选。再做一次另一个角色的，
两次都变的地址附近就是那张 8 元素表。

因为只留小整数，快照很小（几 MB），diff 也快。

用法：
    python _analysis\\re\\_chvolscan.py snap _analysis\\re\\_cv_A.pkl
    ...（在设置里把一个滑块拖到最小）...
    python _analysis\\re\\_chvolscan.py diff _analysis\\re\\_cv_A.pkl
    python _analysis\\re\\_chvolscan.py snap _analysis\\re\\_cv_B.pkl
    ...（把另一个滑块拖到最小）...
    python _analysis\\re\\_chvolscan.py diff _analysis\\re\\_cv_B.pkl

diff 的输出里重点看：
  * "连续 8 个都在候选里"的段（= 角色表）
  * 值形如 0..100（百分比）或 -100..100（dB*10）的变化
"""
import ctypes
import ctypes.wintypes as wt
import pickle
import subprocess
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

LIMIT = 1000            # 只保留 |v| <= LIMIT 的 dword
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
        # 可写、私有的提交内存（堆/数据段），跳过映像只读段
        if (m.State == 0x1000 and (m.Protect & 0xCC) and not (m.Protect & 0x100)
                and m.Type != 0x40000 and size <= MAX_REGION):
            yield base, size
        addr = base + size


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return buf.raw[:got.value]
    return None


def snap(h):
    addrs, vals = [], []
    for base, size in regions(h):
        data = rd(h, base, size)
        if not data:
            continue
        n = len(data) // 4 * 4
        if n < 4:
            continue
        arr = np.frombuffer(data[:n], dtype=np.int32)
        mask = (arr >= -LIMIT) & (arr <= LIMIT)
        if not mask.any():
            continue
        idx = np.nonzero(mask)[0]
        addrs.append(idx.astype(np.uint32) + np.uint32(base))
        vals.append(arr[idx])
    if not addrs:
        return np.zeros(0, np.uint32), np.zeros(0, np.int32)
    return np.concatenate(addrs), np.concatenate(vals)


def load(path):
    with open(path, "rb") as f:
        return pickle.load(f)


def save(path, a, v):
    with open(path, "wb") as f:
        pickle.dump((a, v), f)
    print("snapshot -> %s  (%d 个小整数)" % (path, len(a)))


def diff(oldpath, a, v):
    oa, ov = load(oldpath)
    order_o = np.argsort(oa)
    order_n = np.argsort(a)
    so, sv = oa[order_o], ov[order_o]
    sn, nv = a[order_n], v[order_n]
    common, io, inn = np.intersect1d(so, sn, assume_unique=True, return_indices=True)
    changes = []
    for k in range(0, len(common)):
        ovv, nvv = int(sv[io[k]]), int(nv[inn[k]])
        if ovv != nvv:
            changes.append((int(common[k]), ovv, nvv))
    print("共同地址 %d 个，值变了 %d 个" % (len(common), len(changes)))
    for addr, ovv, nvv in changes[:200]:
        print("  %08X  %5d -> %5d   (Δ%+d)" % (addr, ovv, nvv, nvv - ovv))
    # 聚集：把地址相差 4 字节的连成一串，长度 >= 8 的单独报
    addrs = sorted(c[0] for c in changes)
    runs = []
    for a_ in addrs:
        if runs and a_ - runs[-1][-1] == 4:
            runs[-1].append(a_)
        else:
            runs.append([a_])
    big = [r for r in runs if len(r) >= 8]
    if big:
        print("--- 连续段（长度 >= 8）---")
        for r in big:
            print("  %08X 起，%d 个" % (r[0], len(r)))
    return changes


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "snap"
    h = open_proc()
    if cmd == "snap":
        a, v = snap(h)
        save(sys.argv[2], a, v)
    elif cmd == "diff":
        a, v = snap(h)
        diff(sys.argv[2], a, v)
    else:
        raise SystemExit(__doc__)


main()
