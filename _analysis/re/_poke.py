"""_poke.py — 往运行中的 Bara_re.exe 里写字节（实验用；只改内存，不动文件）。

用法：
    python _poke.py <地址(hex)> <ascii 字符串>     # 写字符串（不足 16 字节补 0）
    python _poke.py <地址(hex)> -r <字节数>        # 读出来看看
例：
    python _poke.py 0DD07950 pz000314
"""
import ctypes
import subprocess
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ |
                        PROCESS_VM_WRITE | PROCESS_VM_OPERATION, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed err=%d" % ctypes.get_last_error())
    return h


def main():
    h = open_proc()
    addr = int(sys.argv[1], 16)
    if sys.argv[2] == "-r":
        n = int(sys.argv[3], 16)
        buf = (ctypes.c_char * n)()
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            raise SystemExit("read failed err=%d" % ctypes.get_last_error())
        data = bytes(buf[:got.value])
        for off in range(0, len(data), 16):
            c = data[off:off + 16]
            print("  %08X  %-47s  %s" % (addr + off, " ".join("%02X" % b for b in c),
                                         "".join(chr(b) if 32 <= b < 127 else "." for b in c)))
        return

    text = sys.argv[2].encode("ascii")
    slot = text + b"\x00" * (16 - len(text))
    old = (ctypes.c_char * 16)()
    got = ctypes.c_size_t()
    k32.ReadProcessMemory(h, ctypes.c_void_p(addr), old, 16, ctypes.byref(got))
    print("旧值:", bytes(old[:16]).hex())
    written = ctypes.c_size_t()
    ok = k32.WriteProcessMemory(h, ctypes.c_void_p(addr), ctypes.c_char_p(slot), 16,
                                ctypes.byref(written))
    print("写入 %s -> %08X  ok=%s written=%d 新值:" % (sys.argv[2], addr, bool(ok),
                                                    written.value))
    k32.ReadProcessMemory(h, ctypes.c_void_p(addr), old, 16, ctypes.byref(got))
    print("  ", bytes(old[:16]).hex())


main()
