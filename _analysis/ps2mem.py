"""直接扫 PCSX2 进程内存，找已加载的 .vmc 脚本（cp932 台词文本 / ID 记录）"""
import ctypes, ctypes.wintypes as wt, sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01

class MBI32(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI32), ctypes.c_size_t]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.IsWow64Process.argtypes = [wt.HANDLE, ctypes.POINTER(wt.BOOL)]

def pick_patterns(tsv, per_file=4, minlen=28):
    pats = {}
    cur = collections.defaultdict(list)
    for line in open(tsv, encoding="utf-8"):
        if line.startswith("#") or line.startswith("file"):
            continue
        f, kind, pos, val = line.rstrip("\n").split("\t")
        if kind != "TXT":
            continue
        s = val.replace("\\n", "")
        if len(s) >= minlen:
            cur[f].append(s)
    for f, lst in cur.items():
        lst.sort(key=len, reverse=True)
        for s in lst[:per_file]:
            try:
                pats[s.encode("cp932")] = (f, s)
            except Exception:
                pass
    return pats

def main():
    import subprocess
    pid = int(sys.argv[1])
    tsv = r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv"
    pats = pick_patterns(tsv)
    print("图案数", len(pats), " 最长", max(len(k) for k in pats))
    h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
    if not h:
        print("OpenProcess 失败", ctypes.get_last_error()); return
    wow = wt.BOOL()
    k32.IsWow64Process(h, ctypes.byref(wow))
    print(f"pid={pid} 32位进程={bool(wow.value)}")
    addr = 0
    mbi = MBI32()
    hits = []
    scanned = 0
    while addr < 0x7FFFFFFF:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        size = mbi.RegionSize or 0
        base = mbi.BaseAddress or 0
        if size == 0:
            break
        readable = (mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_NOACCESS)
                    and not (mbi.Protect & PAGE_GUARD))
        if readable and 0 < size <= 64 * 1024 * 1024:
            buf = ctypes.create_string_buffer(size)
            got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
                data = buf.raw[:got.value]
                scanned += len(data)
                for pat, (f, s) in pats.items():
                    i = data.find(pat)
                    if i >= 0:
                        hits.append((base + i, f, s))
                        if len(hits) > 60:
                            break
        addr = base + size
    print(f"扫描字节 {scanned/1048576:.1f} MB, 命中 {len(hits)}")
    byfile = collections.Counter(f for _, f, _ in hits)
    print("按文件:", byfile.most_common())
    for a, f, s in hits[:12]:
        print(f"  {a:#010x}  {f}  {s[:28]}")

if __name__ == "__main__":
    main()
