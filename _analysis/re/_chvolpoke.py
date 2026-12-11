"""_chvolpoke.py — 在运行中的进程里直接改 JPVoice.dll 的角色分量表（g_charaVol），
用来做"引擎到底怎么算 pz 缓冲音量"的现场实验。

表结构（jpvoice.c）：
    static struct { int grp; LONG vol; } g_charaVol[CHARVOL_MAX];   // 8 字节一项
    static int g_charaVolN;

实验原理：DLL 会把我们自己的 pz 缓冲强制设成 DesiredPzVol() = 音声滑条 + delta。
把 delta 改成很显眼的值（如 -6000），那么只要引擎随后又按自己的算法设一次音量，
PZVOLFIX 就会打出 `engine-asked=N -> forced=-6000` —— 那个 N 就是引擎的原始值。

用法：
    python _analysis\\re\\_chvolpoke.py find            # 找表，打印
    python _analysis\\re\\_chvolpoke.py set <vol>       # 把所有项的 vol 改成 <vol>
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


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


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    row = out.splitlines()[0]
    if "No tasks" in row or row.count('","') < 1:
        raise SystemExit("游戏没在跑")
    return int(row.split('","')[1])


def module(pid, want=b"JPVoice.dll"):
    snap = k32.CreateToolhelp32Snapshot(0x18, pid)
    me = MODULEENTRY32()
    me.dwSize = ctypes.sizeof(MODULEENTRY32)
    ok = k32.Module32First(snap, ctypes.byref(me))
    got = None
    while ok:
        if me.szModule.lower() == want.lower():
            got = (ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value, me.modBaseSize)
            break
        ok = k32.Module32Next(snap, ctypes.byref(me))
    k32.CloseHandle(snap)
    return got


def open_proc(write=False):
    h = k32.OpenProcess(0x0438 if write else 0x0418, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess 失败")
    return h


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "find"
    pid = pid_of()
    mb = module(pid)
    if not mb:
        raise SystemExit("JPVoice.dll 没加载（是不是没用 StartJP.exe 启动？）")
    base, size = mb
    print("JPVoice.dll base=%08X size=%X" % (base, size))
    h = open_proc(write=(cmd == "set"))

    # 在 DLL 的映像里找"表"：连续若干项 (grp, vol)，grp 递增、vol 都相等且为负
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
        raise SystemExit("读 DLL 映像失败")
    data = buf.raw[:got.value]
    hits = []
    # 精确签名：(0,-2000),(2,-2000) —— 日志里就是这两个组被拉到最小
    sig = struct.pack("<iiii", 0, -2000, 2, -2000)
    off = data.find(sig)
    while off >= 0:
        hits.append((off, 2, [(0, -2000), (2, -2000)]))
        off = data.find(sig, off + 1)
    if not hits:
        # 退路：找"至少 2 项、vol 非 0 且相等、grp 都是 0..7"
        for off in range(0, len(data) - 32, 4):
            grp0, vol0 = struct.unpack_from("<ii", data, off)
            if not (0 <= grp0 < 8) or vol0 == 0 or not (-9900 <= vol0 <= 2000):
                continue
            n = 1
            for k in range(1, 8):
                if off + 8 * k + 8 > len(data):
                    break
                g2, v2 = struct.unpack_from("<ii", data, off + 8 * k)
                if 0 <= g2 < 8 and v2 == vol0:
                    n += 1
                else:
                    break
            if n >= 2:
                hits.append((off, n, [struct.unpack_from("<ii", data, off + 8 * k)
                                      for k in range(n)]))
    print("候选表 %d 处" % len(hits))
    for off, n, items in hits[:12]:
        print("  +%05X n=%d %s" % (off, n, items))

    if cmd == "set":
        if not hits:
            raise SystemExit("没找到表")
        off, n, items = max(hits, key=lambda t: t[1])
        newvol = int(sys.argv[2])
        addr = base + off
        for k in range(n):
            vaddr = addr + 8 * k + 4
            old = struct.unpack_from("<i", data, off + 8 * k + 4)[0]
            ok = k32.WriteProcessMemory(h, ctypes.c_void_p(vaddr),
                                        struct.pack("<i", newvol), 4, None)
            print("  grp=%d vol %d -> %d @%08X ok=%s"
                  % (items[k][0], old, newvol, vaddr, bool(ok)))


main()
