"""_chraw.py — 直接读「登場人物個別音声」那 8 个值（snd+0x5D4 的 5 位位域）+ 相关标量。

    CGame = *(exe + 0x1AE554)
    snd   = *(CGame + 0x364)
    dword = *(DWORD*)(snd + 0x5D4 + (idx/6)*4)
    val   = (dword >> ((idx%6)*5)) & 0x1F;  if (val & 0x10) val -= 0x20

顺带打印：
    snd+0xF8   音声百分比
    CGame+0x741C  0x32F60 里乘的那个系数（本机以前看到是 2）

用法：
    python _analysis\\re\\_chraw.py            # 打印 idx 0..7 + 额外 8..11
    python _analysis\\re\\_chraw.py 12         # 打印 idx 0..11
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
OFF_VOICE_PCT = 0xF8
OFF_VOL_TABLE = 0x5D4
OFF_SCALE = 0x741C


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


def read_vals(h, snd, n=8):
    out = []
    for idx in range(n):
        dw = u32(h, snd + OFF_VOL_TABLE + (idx // 6) * 4)
        out.append(s5(dw, idx) if dw is not None else None)
    return out


def main():
    n = int(sys.argv[1], 0) if len(sys.argv) > 1 else 8
    pid = pid_of()
    h = k32.OpenProcess(0x0410, False, pid)
    base = module_base(pid)
    cg = u32(h, base + BASE_RVA)
    snd = u32(h, cg + OFF_SND) if cg else None
    print("exe=%08X CGame=%08X snd=%08X" % (base, cg or 0, snd or 0))
    if not cg or not snd:
        raise SystemExit("链路断了（还没进游戏？）")
    pct = i32(h, snd + OFF_VOICE_PCT)
    scale = i32(h, cg + OFF_SCALE)
    mute = i32(h, snd + 0x108)
    print("voice_pct=%d (dsvol=%s) muted_flag=%d scale[CGame+%X]=%d"
          % (pct, (pct - 100) * 100 if pct is not None else "?", mute,
             0x741C, scale if scale is not None else 0))
    for k in range((n + 5) // 6):
        dw = u32(h, snd + OFF_VOL_TABLE + k * 4)
        print("  +%03X dword=%08X  idx %2d..%2d = %s"
              % (OFF_VOL_TABLE + k * 4, dw or 0, k * 6, k * 6 + 5,
                 [s5(dw, i) for i in range(k * 6, k * 6 + 6)] if dw is not None else "?"))
    vals = read_vals(h, snd, n)
    print("idx 0..%d = %s" % (n - 1, vals))
    print("  推得 dsvol 偏移（scale*100*val）= %s"
          % [None if v is None or scale is None else scale * 100 * v for v in vals])


main()
