"""探针 F：确认 代码区字值 V -> 池项起始字节 4V+8，并输出「引用顺序」"""
import struct, sys, re
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')

def pool_start(B, code_end):
    for p in range(max(0, code_end-8192)//4, len(B)//4):
        p4 = p*4
        if B[p4] == 0: continue
        e = p4
        while e < len(B) and B[e] != 0 and e-p4 < 400: e += 1
        seg = B[p4:e]
        if len(seg) >= 12 and b"\x0d\x0a" in seg and sum(1 for c in seg if c >= 0x80) > len(seg)*0.3:
            return p4
    return None

def parse_pool(B, start):
    pos, items = start, []
    while pos + 4 <= len(B):
        if pos+12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos+n < len(B) and B[pos+n] == 0: n += 1
            pos += (n+3)//4*4; continue
        j, ok = pos, True
        while j < len(B) and B[j] != 0:
            c = B[j]
            if c == 0x0d and j+1 < len(B) and B[j+1] == 0x0a: j += 2; continue
            if c < 0x20 or c == 0x7f: ok = False; break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if not ok or j == pos: pos += 4; continue
        items.append(("TXT", pos, B[pos:j].decode("cp932", "replace"))); pos += ((j-pos)+3)//4*4
    return items

tag = sys.argv[1] if len(sys.argv) > 1 else "0106"
B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
ps = pool_start(B, 4+WC*4)
nw = (ps-4)//4
W = struct.unpack("<%dI" % nw, B[4:4+nw*4])
items = parse_pool(B, ps)
at = {p: (k, i, v) for i, (k, p, v) in enumerate(items)}
print(f"{tag}: N={nw} pool={ps} items={len(items)}")

for K in (0, 4, 8, 12):
    hit = sum(1 for v in W if 4*v+K in at)
    print(f"  addr=4V+{K}: 命中池项边界 {hit}")

# 用 K=8
refs = []
unhit = Counter()
for i, v in enumerate(W):
    b = 4*v+8
    if b in at:
        refs.append((i, at[b][1]))
print(f"\n引用总数={len(refs)}  被引用到的不同池项={len(set(j for _,j in refs))}/{len(items)}")

coverage = Counter(j for _, j in refs)
print(f"每项引用次数分布={Counter(coverage.values()).most_common(8)}")
missing = [items[j] for j in range(len(items)) if j not in coverage]
print(f"未被引用的池项 {len(missing)} 个，前 10: {[(k, v[:20]) for k, _, v in missing[:10]]}")

# 引用顺序 → 池项的「执行顺序」
order = []
seen = set()
for pos, j in refs:
    if j not in seen:
        seen.add(j)
        order.append((pos, j))
print(f"\n按引用位置排序后取首次出现: {len(order)} 项")
print("--- 前 60 项（代码位置 / 类型 / 内容）---")
for pos, j in order[:60]:
    k, p, v = items[j]
    print(f"  w[{pos:>6}] {k} {v[:46]!r}")
print("--- 找 mn070040 ---")
for pos, j in order:
    k, p, v = items[j]
    if v.startswith("mn070040") or v.startswith("mn070042"):
        print(f"  w[{pos:>6}] {k} {v}")
        idx = order.index((pos, j))
        for pos2, j2 in order[max(0, idx-8):idx+14]:
            k2, p2, v2 = items[j2]
            print(f"      w[{pos2:>6}] {k2} {v2[:50]!r}")
        break
