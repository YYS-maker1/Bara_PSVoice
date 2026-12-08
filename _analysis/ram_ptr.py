import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAM = open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin", "rb").read()
BASE = 14755200          # op.vmc 在 EE RAM 中的偏移
LN = 272716
lo, hi = BASE, BASE + LN
hits = []
for i in range(0, len(RAM) - 4, 4):
    v = struct.unpack_from("<I", RAM, i)[0]
    if lo <= v < hi:
        hits.append((i, v))
print(f"op.vmc 区间 [{lo:#x},{hi:#x})  指向它的 u32 指针: {len(hits)} 个")
for i, v in hits[:20]:
    print(f"  指针@{i:#09x} -> {v:#09x} (op.vmc+{v-lo:#07x})")
# 再看这些指针附近是否成组
if hits:
    offs = [i for i, _ in hits]
    groups = []
    cur = [offs[0]]
    for o in offs[1:]:
        if o - cur[-1] <= 64:
            cur.append(o)
        else:
            groups.append(cur); cur = [o]
    groups.append(cur)
    print(f"连续成组的指针块: {len(groups)} 组，最大 {max(len(g) for g in groups)} 个")
    for g in groups[:5]:
        print(f"   组 @{g[0]:#09x} 共 {len(g)} 个，跨 {g[-1]-g[0]} 字节")
