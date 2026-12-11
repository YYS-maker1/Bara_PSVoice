"""_cgflags.py — 读 CGame 上角色音量相关的标量/槽位，并（可选）写位域值。

    scale    = *(int*)(CGame + 0x741C)   0x32F60 里 mul 的系数
    unknown  = *(int*)(CGame + 0x7420)   0x3515B 处「是否加角色分量」的开关
    slots    = *(void**)(CGame + 0x6ED8) 设置页 8 格的结构数组（步长 0x40，头 2 字节=前缀）

用法：
    py _analysis\\re\\_cgflags.py
    py _analysis\\re\\_cgflags.py put 0 -1 2 -3       # 把 idx0 设 -1、idx2 设 -3 …（直接写位域）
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
OFF_VOL_TABLE = 0x5D4
SCALARS = (0x740C, 0x7410, 0x7414, 0x7418, 0x741C, 0x7420, 0x7424, 0x6DE8)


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


def wr(h, addr, data):
    return bool(k32.WriteProcessMemory(h, ctypes.c_void_p(addr), data, len(data), None))


def u32(h, addr):
    d = rd(h, addr, 4)
    return struct.unpack("<I", d)[0] if d and len(d) == 4 else None


def i32(h, addr):
    d = rd(h, addr, 4)
    return struct.unpack("<i", d)[0] if d and len(d) == 4 else None


def s5(dword, idx):
    v = (dword >> ((idx % 6) * 5)) & 0x1F
    if v & 0x10:
        v -= 0x20
    return v


def main():
    pid = pid_of()
    write = len(sys.argv) > 1 and sys.argv[1] == "put"
    h = k32.OpenProcess(0x0438 if write else 0x0410, False, pid)
    base = module_base(pid)
    cg = u32(h, base + BASE_RVA)
    snd = u32(h, cg + OFF_SND)
    print("CGame=%08X snd=%08X" % (cg, snd))
    for off in SCALARS:
        v = i32(h, cg + off)
        print("  CGame+%04X = %d (0x%X)" % (off, v, v & 0xFFFFFFFF))

    slots = u32(h, cg + 0x6ED8)
    print("CGame+0x6ED8 slot array = %08X" % (slots or 0))
    if slots:
        for k in range(8):
            rec = rd(h, slots + k * 0x40, 0x40)
            if not rec:
                print("  cell %d unreadable" % k)
                continue
            print("  cell %d head=%r rest=%s" % (k, bytes(rec[:2]), rec[2:0x18].hex(" ")))

    for k in range(2):
        dw = u32(h, snd + OFF_VOL_TABLE + k * 4)
        print("  snd+%03X = %08X  vals=%s"
              % (OFF_VOL_TABLE + k * 4, dw or 0, [s5(dw, i) for i in range(6)]))

    if write:
        args = sys.argv[2:]
        pairs = [(int(args[i], 0), int(args[i + 1], 0)) for i in range(0, len(args), 2)]
        for idx, val in pairs:
            o = OFF_VOL_TABLE + (idx // 6) * 4
            dw = u32(h, snd + o)
            sh = (idx % 6) * 5
            dw = (dw & ~(0x1F << sh)) | ((val & 0x1F) << sh)
            ok = wr(h, snd + o, struct.pack("<I", dw))
            print("  put idx=%d val=%d -> %08X ok=%s" % (idx, val, dw, ok))
        for k in range(2):
            dw = u32(h, snd + OFF_VOL_TABLE + k * 4)
            print("  now snd+%03X = %08X vals=%s"
                  % (OFF_VOL_TABLE + k * 4, dw or 0, [s5(dw, i) for i in range(6)]))


main()
