"""_diffwatch2.py —— 全印象扫描：exe 映像 + CGame + snd，抓"稀疏变化"的偏移。

用 numpy 做整块对比，只在变了的 4 字节位置打印（每个偏移最多报 6 次）。
用途：让用户翻一下界面开关（比如「音声継続」），看它到底写在哪。
全局变量通常在 exe 的 .data 里 —— 这是第一轮查 snd/CGame 都没抓到时的下一步。

用法: python _analysis/re/_diffwatch2.py [秒数=180]
"""
import ctypes
import struct
import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 180


def rdblock(h, addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not C.k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return buf.raw[:n]


def image_size(h, base):
    e_lfanew = C.rd(h, base + 0x3C, 4)
    # PE: OptionalHeader.SizeOfImage 位于 e_lfanew + 24 + 56
    return C.rd(h, base + e_lfanew + 24 + 56, 4)


def main():
    pid = C.find_pid()
    if not pid:
        print("找不到 Bara_re.exe")
        return 1
    h = C.k32.OpenProcess(C.PROCESS_QUERY_INFORMATION | C.PROCESS_VM_READ, False, pid)
    base = C.module_base(h)
    cg = C.rd(h, base + 0x1AE554)
    snd = C.rd(h, cg + 0x364)
    imgsz = image_size(h, base)
    print("base=%08X image=%X cg=%08X snd=%08X" % (base, imgsz, cg, snd), flush=True)

    regions = [("img", base, imgsz), ("cg", cg, 0x4000), ("snd", snd, 0x2000)]
    prev = {}
    for (name, addr, size) in regions:
        prev[name] = rdblock(h, addr, size)
    counts = {}
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time() - t0
        for (name, addr, size) in regions:
            cur = rdblock(h, addr, size)
            p = prev[name]
            if cur is None or p is None or cur == p:
                continue
            n = size // 4 * 4
            a = np.frombuffer(p[:n], dtype=np.uint32)
            b = np.frombuffer(cur[:n], dtype=np.uint32)
            idx = np.nonzero(a != b)[0]
            prev[name] = cur
            for i in idx:
                off = int(i) * 4
                k = (name, off)
                counts[k] = counts.get(k, 0) + 1
                if counts[k] <= 6:
                    print("%7.1fs  %s+0x%05X  %d -> %d   (第%d次)"
                          % (now, name, off, int(a[i]), int(b[i]), counts[k]), flush=True)
        time.sleep(0.15)
    print("结束", flush=True)
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
