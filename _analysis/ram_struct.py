import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAM = open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin", "rb").read()
VMC = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\op.vmc.bin", "rb").read()
BASE = 14755200
LN = len(VMC)
lo, hi = BASE, BASE + LN

def what(off):
    if off >= LN:
        return "?"
    p = off
    e = p
    while e < LN and VMC[e] != 0 and e - p < 40:
        e += 1
    if e == p:
        return ""
    try:
        s = VMC[p:e].decode("cp932")
    except Exception:
        return "bin"
    if all(32 <= ord(c) < 0x10000 for c in s) and any(ord(c) > 127 or c.isalnum() for c in s):
        return s.replace("\r\n", "⏎")[:34]
    return "bin"

ptr_at = {}
for i in range(0, len(RAM) - 4, 4):
    v = struct.unpack_from("<I", RAM, i)[0]
    if lo <= v < hi:
        ptr_at[i] = v
offs = sorted(ptr_at)
groups = []
cur = [offs[0]]
for o in offs[1:]:
    if o - cur[-1] <= 32:
        cur.append(o)
    else:
        groups.append(cur); cur = [o]
groups.append(cur)
groups.sort(key=len, reverse=True)
print("最大指针组:", [len(g) for g in groups[:6]])
for g in groups[:3]:
    s = g[0] - 24
    print("=" * 70)
    print(f"组 @{g[0]:#08x} 共 {len(g)} 个指针")
    for a in range(s, g[-1] + 16, 4):
        v = struct.unpack_from("<I", RAM, a)[0]
        tag = ""
        if lo <= v < hi:
            tag = f"  → op.vmc+{v-lo:#07x}  {what(v-lo)!r}"
        print(f"   {a:#08x}: {v:#010x}{tag}")
