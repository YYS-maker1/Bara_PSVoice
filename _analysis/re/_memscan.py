"""_memscan.py — 在运行中的 Bara_re.exe 里按字节串搜索，用来看引擎的数据结构。

用法:
    python _memscan.py <进程名> <起始地址(hex, 可为 base+RVA 形式)> <半径(hex)> <要搜的字符串|-f 文件> [编码]
示例:
    python _memscan.py Bara_re.exe base+0x1AE554 0x400000 -f needle.bin cp932

打印每处命中前后 ±(半径) 的十六进制 + 可打印字符，便于认结构。
"""
import ctypes
import sys
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p),
                ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", w.DWORD),
                ("RegionSize", ctypes.c_size_t),
                ("State", w.DWORD),
                ("Protect", w.DWORD),
                ("Type", w.DWORD)]


def open_proc(name):
    import subprocess
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    for line in out.strip().splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == name.lower():
            pid = int(parts[1])
            h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
            if not h:
                raise SystemExit("OpenProcess failed %d" % ctypes.get_last_error())
            return h, pid
    raise SystemExit("process not found: %s" % name)


def module_base(h, name):
    mods = (ctypes.c_void_p * 1024)()
    need = w.DWORD()
    if not psapi.EnumProcessModules(h, mods, ctypes.sizeof(mods), ctypes.byref(need)):
        raise SystemExit("EnumProcessModules failed")
    n = need.value // ctypes.sizeof(ctypes.c_void_p)
    buf = ctypes.create_unicode_buffer(260)
    for i in range(n):
        psapi.GetModuleBaseNameW(h, mods[i], buf, 260)
        if buf.value.lower() == name.lower():
            return mods[i]
    return None


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
    return bytes(buf[:got.value]) if ok else None


def regions(h, low, high):
    addr = low
    mbi = MEMORY_BASIC_INFORMATION()
    while addr < high:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize
        if mbi.State == MEM_COMMIT and not (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)):
            yield max(base, low), min(base + size, high)
        addr = base + size


def hexdump(data, base, radius):
    out = []
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hexs = " ".join("%02X" % b for b in chunk)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out.append("  %08X  %-47s  %s" % (base + off, hexs, text))
    return "\n".join(out)


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return
    pname, where, radius, needle_arg = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    enc = sys.argv[6] if len(sys.argv) > 6 else "cp932"
    radius = int(radius, 16)

    if needle_arg == "-f":
        needle = open(sys.argv[5], "rb").read()
        limit = 0
    else:
        needle = needle_arg.encode(enc, "replace")
        limit = int(sys.argv[5], 0) if len(sys.argv) > 5 else 0

    h, pid = open_proc(pname)
    base = module_base(h, pname)
    print("pid=%d base=%08X" % (pid, base or 0))

    span = 0x2000000
    if where == "all":
        addr = 0x10000
        span = 0x7FFF0000
    elif where.startswith("base+"):
        addr = base + int(where[5:], 16)
    elif where.startswith("*base+"):          # dereference a pointer stored at base+RVA
        slot = read(h, base + int(where[6:], 16), 4)
        addr = int.from_bytes(slot, "little")
        print("deref %s -> %08X" % (where, addr))
    elif where.startswith("*"):
        slot = read(h, int(where[1:], 16), 4)
        addr = int.from_bytes(slot, "little")
        print("deref %s -> %08X" % (where, addr))
    else:
        addr = int(where, 16)

    total = 0
    scanned_bytes = 0
    CHUNK = 8 * 1024 * 1024
    for lo, hi in regions(h, addr, addr + span):
        size = hi - lo
        for start in range(0, size, CHUNK):
            clo = lo + start
            chi = min(hi, clo + CHUNK)
            data = read(h, clo, chi - clo)
            if not data:
                continue
            scanned_bytes += len(data)
            i = data.find(needle)
            while i != -1:
                hit = clo + i
                total += 1
                s = max(0, i - radius)
                e = min(len(data), i + len(needle) + radius)
                print("\n--- hit #%d at %08X (+%X from %08X) ---" % (total, hit, hit - addr, addr))
                print(hexdump(data[s:e], clo + s, radius))
                if limit and total >= limit:
                    print("\n(stop after %d hits)" % limit)
                    return
                i = data.find(needle, i + 1)
    print("\ntotal hits: %d  (scanned %.1f MB)" % (total, scanned_bytes / 1e6))


main()
