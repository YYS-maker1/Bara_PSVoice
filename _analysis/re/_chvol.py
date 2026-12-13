"""_chvol.py — 直接读写引擎里「登場人物個別音声」那 7 个值（不走 UI，最准）。

位置（`_jp/jpvoice.c` 的 ReadCharaVal 注释，反汇编 + 实测）：
    CGame = *(Bara_re.exe 模块基址 + 0x1AE554)
    snd   = *(CGame + 0x364)
    dword = *(DWORD *)(snd + 0x5D4 + (idx/6)*4)
    val   = (dword >> ((idx%6)*5)) & 0x1F ; if (val & 0x10) val -= 0x20
滑块范围 -10..10，**0 = 正中间 = 原音量**。引擎每一句都现读，所以改完下一句就生效。
（这些值只在内存里：config.fxf / sysfile3.sav 都没被写，退出游戏就回到默认。）

用法:
    python _analysis/re/_chvol.py                 # 只读 7 个值
    python _analysis/re/_chvol.py 1 0             # 把 idx=1（月村）写成 0
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
LIST_MODULES_ALL = 0x03

NAMES = ["日向", "月村", "火浦", "水川", "木下", "金子", "土田"]


def find_pid(name="Bara_re.exe"):
    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                    ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", wt.WCHAR * 260)]

    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(e)
    ok = k32.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        if e.szExeFile.lower() == name.lower():
            k32.CloseHandle(snap)
            return e.th32ProcessID
        ok = k32.Process32NextW(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return 0


def module_base(h, want="bara_re.exe"):
    HMODULE = ctypes.c_void_p
    mods = (HMODULE * 1024)()
    needed = wt.DWORD()
    if not psapi.EnumProcessModulesEx(h, mods, ctypes.sizeof(mods),
                                      ctypes.byref(needed), LIST_MODULES_ALL):
        return 0
    n = needed.value // ctypes.sizeof(HMODULE)
    for i in range(n):
        buf = ctypes.create_unicode_buffer(260)
        psapi.GetModuleBaseNameW(h, mods[i], buf, 260)
        if buf.value.lower() == want:
            class MODULEINFO(ctypes.Structure):
                _fields_ = [("lpBaseOfDll", ctypes.c_void_p), ("SizeOfImage", wt.DWORD),
                            ("EntryPoint", ctypes.c_void_p)]
            mi = MODULEINFO()
            psapi.GetModuleInformation(h, mods[i], ctypes.byref(mi), ctypes.sizeof(mi))
            return mi.lpBaseOfDll
    return 0


def rd(h, addr, n=4):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        raise OSError("ReadProcessMemory @%08X failed" % addr)
    return int.from_bytes(buf.raw[:n], "little")


def wr(h, addr, val):
    buf = struct.pack("<I", val)
    got = ctypes.c_size_t()
    if not k32.WriteProcessMemory(h, ctypes.c_void_p(addr), buf, 4, ctypes.byref(got)):
        raise OSError("WriteProcessMemory @%08X failed" % addr)


def main():
    pid = find_pid()
    if not pid:
        print("找不到 Bara_re.exe")
        return 1
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ | PROCESS_VM_WRITE |
                        PROCESS_VM_OPERATION, False, pid)
    if not h:
        print("OpenProcess 失败（可能被拒权）")
        return 1
    base = module_base(h)
    cg = rd(h, base + 0x1AE554)
    snd = rd(h, cg + 0x364)
    print("pid=%d base=%08X cg=%08X snd=%08X" % (pid, base, cg, snd))

    if len(sys.argv) >= 3:
        idx, val = int(sys.argv[1]), int(sys.argv[2])
        if not (-10 <= val <= 10) or not (0 <= idx <= 6):
            print("范围：idx 0..6, val -10..10")
            return 1
        addr = snd + 0x5D4 + (idx // 6) * 4
        dw = rd(h, addr)
        sh = (idx % 6) * 5
        enc = val & 0x1F
        dw = (dw & ~(0x1F << sh)) | (enc << sh)
        wr(h, addr, dw)
        print("写入 idx=%d（%s） val=%d" % (idx, NAMES[idx], val))

    for i in range(7):
        addr = snd + 0x5D4 + (i // 6) * 4
        dw = rd(h, addr)
        v = (dw >> ((i % 6) * 5)) & 0x1F
        if v & 0x10:
            v -= 0x20
        print("  idx=%d  %s  val=%+d" % (i, NAMES[i], v))
    k32.CloseHandle(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
