"""_chvolquad.py — 全进程"A/B + 稳定性"差分，用来定位「登場人物個別音声」那 8 个值。

动机：这个值不在 CGame 上（0x20000 窗口 diff 只有帧计数变化），也不在声音子对象
（+0x364，0x400 窗口零变化），所以只能全进程找。做法与当年找「音声%」时一致，
只是加了两个抗噪处理：

  1. 先拍两张**不做任何操作**的快照，得到"自己会变的地址"（计数器/动画）→ noise
  2. 改一次滑块，再连拍两张；目标字段要求 "相对基线变了" 且 "两张之间不变"
     → 再减掉 noise

用法：
    python _analysis\\re\\_chvolquad.py <点哪个 x> <点哪个 y> [标签]
    例：python _analysis\\re\\_chvolquad.py 88 203 slot1min
"""
import ctypes
import ctypes.wintypes as wt
import pickle
import subprocess
import sys
import time

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

LIMIT = 2147483647      # 不过滤值大小（音量可能存成 float / 大整数）
MAX_REGION = 64 * 1024 * 1024
SKIP_BIG = 0xFFFFFFFF   # 不排除大区域：引擎对象常在大堆里（0x80000 以下会漏掉）
PY = r"C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
ROOT = r"D:\Cyc Rose\Bara_re"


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
                and m.Type != 0x40000 and size <= MAX_REGION and size < SKIP_BIG):
            yield base, size
        addr = base + size


def snap(h):
    addrs, vals = [], []
    for base, size in regions(h):
        buf = (ctypes.c_char * size)()
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size,
                                     ctypes.byref(got)):
            continue
        n = got.value // 4 * 4
        if n < 4:
            continue
        arr = np.frombuffer(buf.raw[:n], dtype=np.int32)
        mask = (arr >= -LIMIT) & (arr <= LIMIT)
        if not mask.any():
            continue
        idx = np.nonzero(mask)[0]
        addrs.append(idx.astype(np.uint32) + np.uint32(base))
        vals.append(arr[idx].copy())
    return np.concatenate(addrs), np.concatenate(vals)


def as_map(a, v):
    order = np.argsort(a)
    return a[order], v[order]


def compare(ma, mv, mb, mv2):
    common, ia, ib = np.intersect1d(ma, mb, assume_unique=True, return_indices=True)
    return common, mv[ia], mv2[ib]


def click(x, y):
    subprocess.run([PY, ROOT + r"\_analysis\re\_win.py", "click", str(x), str(y)],
                   check=False, stdout=subprocess.DEVNULL)


def park():
    """把鼠标挪到固定的角落：悬停高亮/光标位置会改一堆 UI 状态，
    每次都停在同一处，这些就进不了差集。"""
    subprocess.run([PY, ROOT + r"\_analysis\re\_win.py", "move", "5", "5"],
                   check=False, stdout=subprocess.DEVNULL)


def main():
    x = int(sys.argv[1]); y = int(sys.argv[2])
    tag = sys.argv[3] if len(sys.argv) > 3 else "x"
    h = open_proc()

    print("[1/4] 基线快照 A …"); t = time.time()
    park(); time.sleep(0.4)
    a1, v1 = as_map(*snap(h)); print("      %d 项 %.1fs" % (len(a1), time.time() - t))
    time.sleep(0.9)
    print("[2/4] 基线快照 B（不动，取噪声）…")
    park(); time.sleep(0.3)
    a2, v2 = as_map(*snap(h))
    c, va, vb = compare(a1, v1, a2, v2)
    noise = set(c[va != vb].tolist())
    print("      会自己变的地址 %d 个" % len(noise))
    del a2, v2

    print("[3/4] 点 (%d,%d) 改滑块，再拍 C …" % (x, y))
    click(x, y)
    park()
    time.sleep(0.7)
    a3, v3 = as_map(*snap(h))
    c, va, vc = compare(a1, v1, a3, v3)
    ch = va != vc
    cand_addr = c[ch]; cand_old = va[ch]; cand_new = vc[ch]
    print("      相对基线变化 %d 个" % len(cand_addr))
    del a1, v1

    print("[4/4] 再拍 D，要求 C==D（排除还在跳的计数器）…")
    park()
    time.sleep(0.7)
    a4, v4 = as_map(*snap(h))
    # 逐个重读候选地址的当前值（候选只有几千条）
    keep = []
    for i in range(len(cand_addr)):
        addr = int(cand_addr[i])
        buf = (ctypes.c_char * 4)()
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, 4, ctypes.byref(got)):
            continue
        cur = int(np.frombuffer(buf.raw, dtype=np.int32)[0])
        if cur != int(cand_new[i]):
            continue
        if addr in noise:
            continue
        keep.append((addr, int(cand_old[i]), cur))
    print("=== 稳定且非噪声的候选：%d 个 ===" % len(keep))
    # 只留下"像音量"的：整数百分比 0..100 / 1/100dB -10000..0，或 float 值合理
    def f_of(i):
        return float(np.frombuffer(np.int32(i).tobytes(), dtype=np.float32)[0])
    plaus = []
    for addr, o, nv in keep:
        if (0 <= o <= 100 and 0 <= nv <= 100) or (-10000 <= o <= 0 and -10000 <= nv <= 0):
            plaus.append((addr, o, nv))
            continue
        fo, fn = f_of(o), f_of(nv)
        if (abs(fo) < 1e5 and abs(fn) < 1e5 and fo == fo and fn == fn
                and abs(fo) < 1e4 and abs(fn) < 1e4):
            plaus.append((addr, o, nv))
    print("=== 其中像音量的：%d 个 ===" % len(plaus))
    for addr, o, nv in (plaus if plaus else keep)[:100]:
        print("  %08X  %11d -> %11d  (Δ%+d)   float %.6f -> %.6f"
              % (addr, o, nv, nv - o, f_of(o), f_of(nv)))
    if keep:
        with open(ROOT + r"\_analysis\re\_cand_%s.pkl" % tag, "wb") as f:
            pickle.dump(keep, f)
        print("已保存 -> _analysis\\re\\_cand_%s.pkl" % tag)


main()
