"""探针 G：打印指定代码位置的原始字流 + 池项注释，确认 (ID, TEXT) 配对指令形态"""
import struct, sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
LSTDIR = r"D:\Cyc Rose\Bara_re\_analysis\lst"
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

tag = sys.argv[1]
centers = [int(x) for x in sys.argv[2:]]
B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
ps = pool_start(B, 4+WC*4)
nw = (ps-4)//4
W = struct.unpack("<%dI" % nw, B[4:4+nw*4])
items = parse_pool(B, ps)
at = {p: (k, v) for k, p, v in items}
Lb = open(rf"{LSTDIR}\{tag}.lst.bin", "rb").read()
nl = struct.unpack("<I", Lb[:4])[0]
labels = set(v for v in struct.unpack("<%dI" % nl, Lb[4:4+nl*4]) if v)

def ann(i):
    v = W[i]
    b = 4*v+8
    if b in at:
        k, s = at[b]
        return f"POOL:{k}:{s[:38]!r}"
    if v in labels:
        return "LABEL(lst)"
    return ""

for c in centers:
    lo, hi = max(0, c-6), min(nw, c+26)
    print(f"\n===== 窗口 {lo}..{hi} （中心 {c}）=====")
    for i in range(lo, hi):
        a = ann(i)
        mark = " <==" if i == c else ""
        print(f"  w[{i:>6}] = {W[i]:<12} {a}{mark}")
        if i > c and W[i] == 0 and (i - c) > 8:
            pass
