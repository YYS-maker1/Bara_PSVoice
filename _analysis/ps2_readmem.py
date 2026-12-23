"""Read/write PS2 EE RAM from PCSX2 host process.
Usage:
  py ps2_readmem.py dump <out.bin> [pid]
  py ps2_readmem.py read <ps2addr_hex> <len> [pid]
  py ps2_readmem.py write <ps2addr_hex> <hexbytes> [pid]
Default pid from arg or first PCSX2WX process.
Host mapping: 0x20000000 + ps2addr.
"""
import ctypes, ctypes.wintypes as wt, sys, subprocess, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.restype = wt.BOOL
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]

def default_pid():
    out = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
        "Get-Process PCSX2WX -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Id"], text=True)
    return int(out.strip())

def open_proc(pid):
    h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION, False, pid)
    if not h:
        raise OSError(ctypes.get_last_error())
    return h

def read(h, ps2addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t(0)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(0x20000000 + ps2addr), buf, n, ctypes.byref(got)):
        raise OSError(ctypes.get_last_error())
    return buf.raw[:got.value]

def write(h, ps2addr, data):
    buf = ctypes.create_string_buffer(data, len(data))
    got = ctypes.c_size_t(0)
    if not k32.WriteProcessMemory(h, ctypes.c_void_p(0x20000000 + ps2addr), buf, len(data), ctypes.byref(got)):
        raise OSError(ctypes.get_last_error())
    return got.value

def main():
    cmd = sys.argv[1]
    if cmd == "dump":
        out = sys.argv[2]
        pid = int(sys.argv[3]) if len(sys.argv) > 3 else default_pid()
        h = open_proc(pid)
        data = read(h, 0, 0x2000000)
        open(out, "wb").write(data)
        print(f"dumped {len(data):#x} bytes from pid {pid} -> {out}")
    elif cmd == "read":
        addr = int(sys.argv[2], 16); n = int(sys.argv[3], 0)
        pid = int(sys.argv[4]) if len(sys.argv) > 4 else default_pid()
        h = open_proc(pid); data = read(h, addr, n)
        for i in range(0, len(data), 16):
            chunk = data[i:i+16]
            print(f"{addr+i:#010x}  " + " ".join(f"{b:02x}" for b in chunk) + "  " + "".join(chr(b) if 32 <= b < 127 else "." for b in chunk))
    elif cmd == "write":
        addr = int(sys.argv[2], 16); data = bytes.fromhex(sys.argv[3])
        pid = int(sys.argv[4]) if len(sys.argv) > 4 else default_pid()
        h = open_proc(pid); n = write(h, addr, data)
        print(f"wrote {n} bytes at {addr:#x}")
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
