"""Find the string-pool base in 0106.spt and locate code refs to string indices."""
import struct, os, io, collections

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
CODE_END = 413336  # start of the 3625-entry u32 table

# collect aligned u32 values in code
vals = []
for i in range(0, CODE_END - 4, 4):
    v = struct.unpack_from("<I", d, i)[0]
    if v < 20000:
        vals.append(v)
print("code u32 values < 20000:", len(vals), "distinct:", len(set(vals)))

best = []
for P in range(420000, 665700, 1):
    # string starts inside [P, N)
    starts = set()
    p = P
    while p < N:
        k = d.find(b"\x00", p)
        if k < 0:
            break
        starts.add(p - P)
        p = k + 1
    if not starts:
        continue
    hit = sum(1 for v in vals[:3000] if v in starts)
    best.append((hit, P))
best.sort(reverse=True)
print("top pool bases:", best[:5])
