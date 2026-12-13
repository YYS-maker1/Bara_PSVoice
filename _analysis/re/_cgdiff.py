"""_cgdiff.py — 在 CGame 对象里找"改角色滑块会变的 dword"。

配置整体挂在 CGame 上（+0x364 是声音子对象、+0x374 是几个 auto 开关……），
角色別音量很可能也在这个大对象里。做法：拍 CGame 头 0x8000 字节 → 拖滑块 → diff。

用法：
    python _analysis\\re\\_cgdiff.py save _analysis\\re\\_cg.pkl
    （拖一个滑块）
    python _analysis\\re\\_cgdiff.py diff _analysis\\re\\_cg.pkl [窗口=0x8000]
"""
import ctypes
import ctypes.wintypes as wt
import pickle
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

BASE_RVA = 0x1AE554
WIN = 0x20000        # 默认比 0x8000 宽一点，防止数组在更后面


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    row = out.splitlines()[0]
    if "No tasks" in row or row.count('","') < 1:
        raise SystemExit("游戏没在跑")
    return int(row.split('","')[1])


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD),
                ("th32ProcessID", wt.DWORD), ("GlblcntUsage", wt.DWORD),
                ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
                ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE),
                ("szModule", ctypes.c_char * 256), ("szExePath", ctypes.c_char * 260)]


def open_proc():
    h = k32.OpenProcess(0x0410, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess 失败")
    return h


def module_base(pid):
    snap = k32.CreateToolhelp32Snapshot(0x18, pid)
    me = MODULEENTRY32()
    me.dwSize = ctypes.sizeof(MODULEENTRY32)
    ok = k32.Module32First(snap, ctypes.byref(me))
    base = None
    while ok:
        if me.szModule.lower() == b"bara_re.exe":
            base = ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value
            break
        ok = k32.Module32Next(snap, ctypes.byref(me))
    k32.CloseHandle(snap)
    return base


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return buf.raw[:got.value]
    return None


def read_u32(h, addr):
    d = rd(h, addr, 4)
    return struct.unpack("<I", d)[0] if d and len(d) == 4 else None


def get_cg(h):
    base = module_base(pid_of())
    cg = read_u32(h, base + BASE_RVA)
    if not cg:
        raise SystemExit("读不到 CGame")
    return base, cg


def snap(h, cg, win):
    """CGame 指针单独存；对象内容按页读，读不到的页记 None。"""
    pages = {}
    for off in range(0, win, 0x1000):
        d = rd(h, cg + off, 0x1000)
        pages[off] = d
    return {"cg": cg, "win": win, "pages": pages}


def load(p):
    with open(p, "rb") as f:
        return pickle.load(f)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "save"
    h = open_proc()
    base, cg = get_cg(h)
    win = int(sys.argv[3], 0) if len(sys.argv) > 3 else WIN
    if cmd == "save":
        s = snap(h, cg, win)
        with open(sys.argv[2], "wb") as f:
            pickle.dump(s, f)
        print("CGame=%08X 快照 0x%X -> %s" % (cg, win, sys.argv[2]))
        return
    old = load(sys.argv[2])
    if old["cg"] != cg:
        print("⚠ CGame 变了（%08X → %08X）" % (old["cg"], cg))
        return
    changed = 0
    for off in range(0, old["win"], 0x1000):
        a = old["pages"].get(off)
        b = rd(h, cg + off, 0x1000)
        if not a or not b or a == b:
            continue
        n = min(len(a), len(b)) // 4 * 4
        for i in range(0, n, 4):
            va = struct.unpack_from("<i", a, i)[0]
            vb = struct.unpack_from("<i", b, i)[0]
            if va != vb:
                changed += 1
                if changed <= 60:
                    print("  +%05X  %6d -> %6d   (Δ%+d)" % (off + i, va, vb, vb - va))
    print("共变化 %d 个 dword（窗口 0x%X）" % (changed, old["win"]))


main()
