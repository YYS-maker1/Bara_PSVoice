"""_fxfstore.py - 在堆里找 fxf 配置表的 `continueVoice` 记录，打印整条 0x100 字节。

表布局（实测）：每条 0x100 字节，名字在 +0x40 起（ASCII，NUL 结尾）。
用法: python _analysis/re/_fxfstore.py [键名前缀=continueVoice]
"""
import ctypes
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

prefix = (sys.argv[1] if len(sys.argv) > 1 else "continueVoice").encode()


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", ctypes.c_ulong), ("RegionSize", ctypes.c_size_t),
                ("State", ctypes.c_ulong), ("Protect", ctypes.c_ulong),
                ("Type", ctypes.c_ulong)]


def main():
    pid = C.find_pid()
    h = C.k32.OpenProcess(0x0400 | 0x0010 | 0x0020 | 0x0008, False, pid)
    base = C.module_base(h)
    addr, found = 0, []
    while addr < 0x7FFFFFFF:
        mbi = MBI()
        if not C.k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                    ctypes.sizeof(mbi)):
            break
        size = mbi.RegionSize or 0x1000
        if (mbi.State == 0x1000 and not (mbi.Protect & 0x100) and mbi.Protect not in (0, 1)
                and size <= 0x800000):
            buf = ctypes.create_string_buffer(size)
            got = ctypes.c_size_t()
            if C.k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
                raw = buf.raw[:size]
                pos = 0
                while True:
                    i = raw.find(prefix, pos)
                    if i < 0:
                        break
                    # 名字必须落在记录内 +0x40 处（对齐 0x100）
                    if i % 0x100 == 0x40:
                        found.append(addr + i - 0x40)
                    pos = i + 1
        addr += size

    print("记录数 %d（exe 自身那份 %.0f 不算）" % (len(found), base))
    for rec in found:
        blk = ctypes.create_string_buffer(0x100)
        got = ctypes.c_size_t()
        C.k32.ReadProcessMemory(h, ctypes.c_void_p(rec), blk, 0x100, ctypes.byref(got))
        raw = blk.raw[:0x100]
        name = raw[0x40:0x40 + 64].split(b"\0")[0].decode("latin1", "replace")
        if name != prefix.decode():
            continue
        print("== 记录 @%08X  name=%s ==" % (rec, name))
        for off in range(0, 0x100, 4):
            v = int.from_bytes(raw[off:off + 4], "little")
            if off == 0x40:
                continue
            mark = ""
            if v <= 3:
                mark = "  <== 小值(可能是开关)"
            print("   +0x%02X = %d%s" % (off, v, mark))
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
