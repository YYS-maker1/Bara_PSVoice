"""_cfgobj.py — 按"字段指纹"找配置对象，并可以把 autoIsVoice 打开。

依据（配置加载器 0x00455FFD 一带）：
    +0x374 ← "windowPercentIsVoice"   默认 1（没有任何 fxf 覆盖它）
    +0x378 ← "autoIsVoice" 默认 1，**随后被 "autoSpeedIsVoice" 覆盖**
             —— 而 config.fxf 里 autoSpeedIsVoice = 0
    +0x37C ← "mainCaptureOk"          默认 1
所以配置对象上这三个 dword 应该是 (1, 0, 1)，用它当指纹扫堆。

用法：
    python _analysis\\re\\_cfgobj.py scan            # 只找，不改
    python _analysis\\re\\_cfgobj.py set <addr> <v>  # 把 [addr+0x378] 写成 v
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc(write=False):
    h = k32.OpenProcess(0x0438 if write else 0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def regions(h, limit=8 * 1024 * 1024):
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


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "scan"
    if mode == "set":
        h = open_proc(True)
        obj = int(sys.argv[2], 16)
        v = int(sys.argv[3], 0)
        cur = rd(h, obj + 0x378, 4)
        old = int.from_bytes(cur, "little") if cur else -1
        data = struct.pack("<I", v)
        got = ctypes.c_size_t()
        k32.WriteProcessMemory(h, ctypes.c_void_p(obj + 0x378), data, 4, ctypes.byref(got))
        new = int.from_bytes(rd(h, obj + 0x378, 4), "little")
        print("obj=%08X  +0x378 %d -> %d" % (obj, old, new))
        return

    h = open_proc()
    hits = []
    for base, size in regions(h):
        d = rd(h, base, size)
        if not d or len(d) < 0x380:
            continue
        a = np.frombuffer(d, dtype=np.uint32)
        # 需要 a[i+0x374/4..] 三个连续 dword = 1,0,1
        if len(a) < 0x380 // 4:
            continue
        w = a
        for i in range(0, len(w) - 0x380 // 4):
            if w[i + 0x374 // 4] == 1 and w[i + 0x378 // 4] == 0 and w[i + 0x37C // 4] == 1:
                hits.append(base + i * 4)
    print("候选 %d 个：" % len(hits))
    for obj in hits[:40]:
        extra = []
        for off in (0x320, 0x374, 0x378, 0x37C, 0x434, 0x438, 0x538, 0x554, 0x558, 0x55C, 0x560, 0x564):
            v = rd(h, obj + off, 4)
            extra.append("%03X=%d" % (off, int.from_bytes(v, "little")) if v else "?")
        d = rd(h, obj, 4)
        vt = int.from_bytes(d, "little") if d else 0
        print("  obj=%08X vt=%08X  %s" % (obj, vt, " ".join(extra)))


main()
