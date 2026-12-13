"""_snapimg.py — 把 exe 映像 + CGame + snd 存成快照 / 与上一份对比。

用法:
    python _analysis/re/_snapimg.py save     # 存快照
    python _analysis/re/_snapimg.py diff     # 与上一份比，只报"小值(0..3)且两边不同"的偏移
"""
import ctypes
import os
import struct
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_snap")
SURF_LO, SURF_HI = 0x210000, 0x230000        # DDraw 表面区域：每帧都在变，直接跳过


def rd(h, addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not C.k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return buf.raw[:n]


def image_size(h, base):
    e = C.rd(h, base + 0x3C, 4)
    return C.rd(h, base + e + 24 + 56, 4)


def main():
    pid = C.find_pid()
    h = C.k32.OpenProcess(C.PROCESS_QUERY_INFORMATION | C.PROCESS_VM_READ, False, pid)
    base = C.module_base(h)
    cg = C.rd(h, base + 0x1AE554)
    snd = C.rd(h, cg + 0x364)
    imgsz = image_size(h, base)
    parts = [("img", base, imgsz), ("cg", cg, 0x8000), ("snd", snd, 0x2000)]
    data = {name: rd(h, addr, size) for (name, addr, size) in parts}

    if sys.argv[1] == "save":
        os.makedirs(OUT, exist_ok=True)
        for name, blob in data.items():
            open(os.path.join(OUT, "A_%s.bin" % name), "wb").write(blob)
        print("快照已存到 %s（img=%X cg=%08X snd=%08X）" % (OUT, imgsz, cg, snd))
        return 0

    for name, blob in data.items():
        prev = open(os.path.join(OUT, "A_%s.bin" % name), "rb").read()
        n = min(len(prev), len(blob))
        shown = 0
        for off in range(0, n - 3, 4):
            if name == "img" and SURF_LO <= off < SURF_HI:
                continue
            a = struct.unpack_from("<I", prev, off)[0]
            b = struct.unpack_from("<I", blob, off)[0]
            if a == b:
                continue
            if a > 3 or b > 3:          # 只关心小值（开关/标志）
                continue
            print("  %s+0x%05X  %d -> %d" % (name, off, a, b))
            shown += 1
            if shown >= 60:
                print("  ...(还有更多，略)")
                break
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
