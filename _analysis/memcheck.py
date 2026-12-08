import sys, ctypes, ctypes.wintypes as wt
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PROCESS_VM_READ=0x0010; PROCESS_QUERY_INFORMATION=0x0400
MEM_COMMIT=0x1000; PAGE_GUARD=0x100; PAGE_NOACCESS=0x01
class MBI32(ctypes.Structure):
    _fields_=[("BaseAddress",ctypes.c_void_p),("AllocationBase",ctypes.c_void_p),
              ("AllocationProtect",wt.DWORD),("RegionSize",ctypes.c_size_t),
              ("State",wt.DWORD),("Protect",wt.DWORD),("Type",wt.DWORD)]
k=ctypes.WinDLL("kernel32",use_last_error=True)
k.OpenProcess.restype=wt.HANDLE
k.VirtualQueryEx.restype=ctypes.c_size_t
pid=int(sys.argv[1])
h=k.OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION,False,pid)
pats=[b"SLPM_663.90", b"afs01.afs", b"AFSLIST.DIR", b"vmc\\sys.vmc", b".vtb", b"crt0"]
addr=0; mbi=MBI32(); found={p:[] for p in pats}; total=0
while addr < 0x7FFFFFFF:
    if not k.VirtualQueryEx(h,ctypes.c_void_p(addr),ctypes.byref(mbi),ctypes.sizeof(mbi)): break
    base=mbi.BaseAddress or 0; size=mbi.RegionSize or 0
    if size==0: break
    if mbi.State==MEM_COMMIT and not (mbi.Protect & PAGE_NOACCESS) and not (mbi.Protect & PAGE_GUARD) and 0<size<=64*1024*1024:
        buf=ctypes.create_string_buffer(size); got=ctypes.c_size_t(0)
        if k.ReadProcessMemory(h,ctypes.c_void_p(base),buf,size,ctypes.byref(got)):
            d=buf.raw[:got.value]; total+=len(d)
            for p in pats:
                i=d.find(p)
                if i>=0: found[p].append(base+i)
    addr=base+size
print(f"扫描 {total/1048576:.1f} MB")
for p in pats: print(f"  {p!r}: {len(found[p])} 处 {[hex(a) for a in found[p][:4]]}")
