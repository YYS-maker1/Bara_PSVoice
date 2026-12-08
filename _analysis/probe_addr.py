"""探针 E：验证「大数值 = 指向常量池的字地址/字节偏移」假设
对代码区每个 word 值 V，尝试几种基址换算，看落点是否正好是池项边界。
"""
import struct, sys, re
from collections import Counter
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

def parse_pool_pos(B, start):
    """返回 池项起始字节位置集合 + 每项的 kind"""
    pos, items = start, []
    while pos + 4 <= len(B):
        if pos+12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos)); pos += 12; continue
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
        items.append(("TXT", pos)); pos += ((j-pos)+3)//4*4
    return items

tag = sys.argv[1] if len(sys.argv) > 1 else "0106"
B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
ps = pool_start(B, 4+WC*4)
nw = (ps-4)//4
W = struct.unpack("<%dI" % nw, B[4:4+nw*4])
items = parse_pool_pos(B, ps)
starts = {p: k for k, p in items}
print(f"{tag}: N={nw} pool={ps} size={len(B)} 池项={len(items)}")

# 只统计"大值"（可能是地址）：> nw
big = [(i, v) for i, v in enumerate(W) if v > nw]
print(f"大于 N 的字值个数={len(big)} 不同值={len(set(v for _,v in big))}")
forms = {
    "4+4V":  lambda v: 4+4*v,
    "4V":    lambda v: 4*v,
    "V":     lambda v: v,
    "4+4V-4":lambda v: 4*v,
    "(V-N)*4+ps": lambda v: (v-nw)*4+ps,
}
for name, f in forms.items():
    hit = sum(1 for _, v in big if f(v) in starts)
    inpool = sum(1 for _, v in big if f(v) is not None and ps <= f(v) < len(B))
    print(f"  {name:<12} 落在池项边界: {hit:>6}/{len(big)}   落在池区间内: {inpool}")

print("\n--- 抽样：大值按 4+4V 的落点 ---")
for i, v in big[:40]:
    b = 4+4*v
    kind = starts.get(b)
    ctx = B[b:b+24].decode("cp932", "replace").replace("\r\n", "|").replace("\x00", ".")
    prev = B[b-8:b].decode("cp932", "replace").replace("\r\n", "|").replace("\x00", ".")
    print(f"  w[{i:>6}]={v:<10} -> byte {b:<8} kind={kind}  prev={prev!r} ctx={ctx!r}")

print("\n--- 池区间内的 word 值（可能都是地址）：前 30 个不同值 ---")
inpool_vals = Counter(v for v in W if ps <= 4+4*v < len(B))
print(f"  个数={sum(inpool_vals.values())} 不同={len(inpool_vals)}")
for v, c in inpool_vals.most_common(10):
    print(f"   {v:<10} x{c}  byte={4+4*v} kind={starts.get(4+4*v)}")
