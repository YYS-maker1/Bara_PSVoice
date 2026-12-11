"""_chartab.py — 把「语音 id 前缀 → 角色音量 idx」那张表从运行中的进程里 dump 出来。

反汇编结论（RVA 0x32F60 ← 0x32E40 ← 0x459E60）：
    obj  = *(CGame + 0x3C0)      ; obj+8 = 记录条数, obj+0xC = 记录基址
    记录步长 0x100，第 0 条跳过；记录头 2 字节 = 小写化的语音前缀（"ka"/"kn"/…）
    0x32E40(前缀) 返回命中的记录号 i（= 字节偏移 / 0x100）
    0x32F60 再： if (*(CGame+0x3C)) idx = 0x459E60(i) - 1; else idx = i;
    然后 idx 喂给 snd 虚表 +0x48 → 位域取值 → imul [CGame+0x741C]

用法：
    py _analysis\\re\\_chartab.py             # dump 前缀表 + [CGame+0x3C] 的分组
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
OFF_TAB = 0x3C0
OFF_GROUP = 0x3C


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


def main():
    pid = pid_of()
    h = k32.OpenProcess(0x0410, False, pid)
    base = module_base(pid)
    cg = u32(h, base + BASE_RVA)
    snd = u32(h, cg + OFF_SND)
    print("CGame=%08X snd=%08X" % (cg, snd))

    obj = u32(h, cg + OFF_TAB)
    print("[CGame+%X] table obj = %08X" % (OFF_TAB, obj or 0))
    if obj:
        n = i32(h, obj + 8)
        b = u32(h, obj + 0xC)
        print("  count[+8]=%d base[+C]=%08X" % (n or 0, b or 0))
        if b and n and 0 < n < 4096:
            for i in range(0, min(n, 64) + 1):
                rec = rd(h, b + i * 0x100, 24)
                if not rec:
                    print("  [%2d] <unreadable>" % i)
                    continue
                pfx = bytes(rec[0] | 0x20 if 65 <= rec[0] <= 90 else rec[0] for _ in [0])
                p = bytes([rec[0] | 0x20, rec[1] | 0x20])
                rest = rec[2:16]
                print("  [%2d] %-6r %s" % (i, p, rest.hex(" ")))

    g = u32(h, cg + OFF_GROUP)
    print("[CGame+%X] group obj = %08X" % (OFF_GROUP, g or 0))
    if g:
        flag = i32(h, g + 0x234)
        arr = u32(h, g + 0x1DC)
        cnt = i32(h, g + 0x1F0)
        print("  +234=%d +1DC=%08X +1F0(count)=%d" % (flag or 0, arr or 0, cnt or 0))
        if arr and cnt and 0 < cnt < 64:
            for k in range(cnt):
                p = u32(h, arr + k * 4)
                if not p:
                    print("  grp[%d] = NULL" % k)
                    continue
                m = i32(h, p)
                ids = []
                if m and 0 < m < 64:
                    raw = rd(h, p + 4, m * 4)
                    if raw:
                        ids = list(struct.unpack("<%di" % m, raw))
                print("  grp[%d] n=%d ids=%s" % (k, m or 0, ids))


main()
