"""_sndbig.py — 声音配置对象 snd 的大窗口 diff（找角色別音量的 8 个值）。

    snd = *(CGame + 0x364)，CGame = *(exe + 0x1AE554)

用法：
    python _analysis\\re\\_sndbig.py snap A.bin
    （点一下设置页的滑条）
    python _analysis\\re\\_sndbig.py diff A.bin [窗口=0x8000]
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
BASE_RVA = 0x1AE554
OFF_SND = 0x364
WIN = 0x8000


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD),
                ("th32ProcessID", wt.DWORD), ("GlblcntUsage", wt.DWORD),
                ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
                ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE),
                ("szModule", ctypes.c_char * 256), ("szExePath", ctypes.c_char * 260)]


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


def u32(h, addr):
    d = rd(h, addr, 4)
    return struct.unpack("<I", d)[0] if d and len(d) == 4 else None


def snd_of(h):
    base = module_base(pid_of())
    cg = u32(h, base + BASE_RVA)
    snd = u32(h, cg + OFF_SND) if cg else None
    return cg, snd


def cmd_snap(h, path, win):
    cg, snd = snd_of(h)
    data = rd(h, snd, win)
    with open(path, "wb") as f:
        f.write(struct.pack("<II", snd, win) + data)
    print("snd=%08X win=%X -> %s (%d bytes)" % (snd, win, path, len(data)))


def cmd_diff(h, path, win):
    with open(path, "rb") as f:
        raw = f.read()
    snd0, win0 = struct.unpack_from("<II", raw, 0)
    old = raw[8:]
    cg, snd = snd_of(h)
    if snd != snd0:
        print("⚠ snd 变了 %08X -> %08X" % (snd0, snd))
        return
    new = rd(h, snd, win0)
    n = min(len(old), len(new)) // 4 * 4
    hits = 0
    for off in range(0, n, 4):
        a = struct.unpack_from("<i", old, off)[0]
        b = struct.unpack_from("<i", new, off)[0]
        if a != b:
            hits += 1
            print("  +%05X  %10d -> %10d  (Δ%+d)" % (off, a, b, b - a))
    print("变化 %d 个 dword（窗口 %X）" % (hits, win0))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "snap"
    win = int(sys.argv[3], 0) if len(sys.argv) > 3 else WIN
    h = open_proc()
    if cmd == "snap":
        cmd_snap(h, sys.argv[2], win)
    elif cmd == "diff":
        cmd_diff(h, sys.argv[2], win)
    else:
        raise SystemExit(__doc__)


main()
