"""_volslider.py — 用"改音量滑条前后 diff"找引擎里的音量字段。

    python _volslider.py save A     # 把 CGame 头 0x20000 字节存成 A.bin（附带基址）
    python _volslider.py diff A B   # 打印 A/B 之间变化的 dword / word（值都在 0..200 的优先）

CGame 指针来自 exe 全局 RVA 0x1AE554。
"""
import ctypes
import os
import pickle
import subprocess
import sys
from ctypes import wintypes as w

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
CGame_RVA = 0x1AE554
SPAN = 0x20000
HERE = os.path.dirname(os.path.abspath(__file__))


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    pid = int([p.strip('"') for p in out.splitlines()[0].split('","')][1])
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed %d" % ctypes.get_last_error())
    return h, pid


def module_base(h):
    import ctypes.wintypes
    mods = (ctypes.c_void_p * 1024)()
    need = w.DWORD()
    psapi = ctypes.WinDLL("psapi")
    psapi.EnumProcessModules(h, mods, ctypes.sizeof(mods), ctypes.byref(need))
    return mods[0]


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
    return bytes(buf[:got.value]) if ok else None


def deref(h, addr):
    b = read(h, addr, 4)
    return int.from_bytes(b, "little") if b else 0


def save(tag):
    h, pid = open_proc()
    base = module_base(h)
    cgame = deref(h, base + CGame_RVA)
    data = read(h, cgame, SPAN)
    path = os.path.join(HERE, "_vol_%s.bin" % tag)
    with open(path, "wb") as f:
        pickle.dump({"cgame": cgame, "base": base, "data": data}, f)
    print("saved %s  cgame=%08X  bytes=%d" % (path, cgame, len(data or b"")))


def diff(a, b):
    pa = os.path.join(HERE, "_vol_%s.bin" % a)
    pb = os.path.join(HERE, "_vol_%s.bin" % b)
    A = pickle.load(open(pa, "rb"))
    B = pickle.load(open(pb, "rb"))
    if A["cgame"] != B["cgame"]:
        print("!! CGame 指针变了（%08X -> %08X），两次快照不在同一局" % (A["cgame"], B["cgame"]))
    da, db = A["data"], B["data"]
    n = min(len(da), len(db))
    print("diff %s vs %s  cgame=%08X span=%X" % (a, b, A["cgame"], n))
    cand = []
    for off in range(0, n - 4, 4):
        x = int.from_bytes(da[off:off + 4], "little")
        y = int.from_bytes(db[off:off + 4], "little")
        if x == y:
            continue
        if 0 <= x <= 300 and 0 <= y <= 300:
            cand.append((off, x, y))
    print("候选（0..300 的 dword 变化）：%d 个" % len(cand))
    for off, x, y in cand[:80]:
        print("  +0x%05X  %d -> %d   (delta %+d)" % (off, x, y, y - x))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
    elif sys.argv[1] == "save":
        save(sys.argv[2])
    elif sys.argv[1] == "diff":
        diff(sys.argv[2], sys.argv[3])
