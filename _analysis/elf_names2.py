import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90","rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
def o(va): return LO+(va-LV) if LV<=va<LV+LS else None
def u32(va):
    p=o(va)
    return struct.unpack("<I",B[p:p+4])[0] if p is not None else None
def s(va,n=28):
    p=o(va)
    if p is None: return None
    e=p
    while e<len(B) and B[e] and e-p<n: e+=1
    try: return B[p:e].decode("cp932")
    except Exception: return B[p:e].decode("cp932","replace")
base=0x1BD638
print("=== 0x1BD638 表前 24 项 ===")
for i in range(24):
    p=u32(base+i*4)
    print(f"  [{i:2d}] {p:#010x} {s(p)!r}" if p and LV<=p<LV+LS else f"  [{i:2d}] {p}")
