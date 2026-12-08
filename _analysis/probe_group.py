import sys, os, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\spt\voiceflag.tbl","rb").read()
cnt = struct.unpack("<I", b[16:20])[0]
recs = []
for i in range(cnt):
    o = 32+i*16
    nm = b[o:o+8].decode("latin1")
    a, g = struct.unpack("<HH", b[o+8:o+12])
    idx = struct.unpack("<I", b[o+12:o+16])[0]
    recs.append((nm, a, g, idx))
print("a(保留)分布:", dict(collections.Counter(r[1] for r in recs)))
print("group 分布:", dict(sorted(collections.Counter(r[2] for r in recs).items())))
print()
print("每个前缀的 group 分布:")
for ch in sorted({r[0][:2] for r in recs}):
    c = collections.Counter(r[2] for r in recs if r[0][:2]==ch)
    print(f"  {ch}: {dict(sorted(c.items()))}")
print()
print("group>0 的样例:", [r for r in recs if r[2] > 0][:10])
print()
# index 是否是 0..n-1 的排列
idx = sorted(r[3] for r in recs)
print("index: min", idx[0], "max", idx[-1], "唯一数", len(set(idx)), "是否连续", idx == list(range(len(idx))))
