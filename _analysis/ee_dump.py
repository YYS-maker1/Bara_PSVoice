import sys, ctypes, ctypes.wintypes as wt, re, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PROCESS_VM_READ = 0x0010; PROCESS_QUERY_INFORMATION = 0x0400
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.OpenProcess.restype = wt.HANDLE
pid = int(sys.argv[1])
out = sys.argv[2] if len(sys.argv) > 2 else r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin"
h = k.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
# PS2 地址 X 在宿主 = 0x20000000 + X；EE 主内存 32MB
PS2MEM_HOST = 0x20000000
SIZE = 32 * 1024 * 1024
buf = ctypes.create_string_buffer(SIZE)
got = ctypes.c_size_t(0)
ok = k.ReadProcessMemory(h, ctypes.c_void_p(PS2MEM_HOST), buf, SIZE, ctypes.byref(got))
print("ReadProcessMemory:", bool(ok), "读取", got.value, "字节")
if not ok:
    sys.exit(1)
data = buf.raw[:got.value]
open(out, "wb").write(data)
print("已保存", out, len(data))
# 快速统计
jp = re.compile(rb'(?:[\x81-\x9f\xe0-\xfc][\x40-\xfc]){8,}')
runs = jp.findall(data)
print("cp932 长串(>=16字节):", len(runs))
for r in runs[:6]:
    try:
        print("   ", r[:40].decode("cp932", "replace"))
    except Exception:
        pass
idrec = re.compile(rb'[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00')
ids = idrec.findall(data)
print("ID 记录样式:", len(ids), " 前 8:", [i[:8].decode() for i in ids[:8]])
names = re.findall(rb'[a-z_]{3,12}\.vmc', data)
print(".vmc 名:", collections.Counter(names).most_common(8))
