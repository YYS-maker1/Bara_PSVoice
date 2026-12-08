"""探针 D：按 (op, argc) 统计参数值域，找 文本索引 / 语音ID索引"""
import struct, sys, re
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"

def pool_start(B, code_end):
    for p in range(max(0, code_end - 8192) // 4, len(B) // 4):
        p4 = p * 4
        if B[p4] == 0:
            continue
        e = p4
        while e < len(B) and B[e] != 0 and e - p4 < 400:
            e += 1
        seg = B[p4:e]
        if len(seg) >= 12 and b"\x0d\x0a" in seg and sum(1 for c in seg if c >= 0x80) > len(seg) * 0.3:
            return p4
    return None

IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')

def parse_pool(B, start):
    """返回 items = [(kind,pos,val)]，与 pool_export 同判据"""
    pos, items = start, []
    while pos + 4 <= len(B):
        if pos + 12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos + n < len(B) and B[pos+n] == 0:
                n += 1
            pos += (n + 3)//4*4; continue
        j, ok = pos, True
        while j < len(B) and B[j] != 0:
            c = B[j]
            if c == 0x0d and j+1 < len(B) and B[j+1] == 0x0a:
                j += 2; continue
            if c < 0x20 or c == 0x7f:
                ok = False; break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if not ok or j == pos:
            pos += 4; continue
        items.append(("TXT", pos, B[pos:j].decode("cp932", "replace")))
        pos += ((j-pos)+3)//4*4
    return items

tag = sys.argv[1] if len(sys.argv) > 1 else "0106"
B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
ps = pool_start(B, 4 + WC*4)
nw = (ps - 4)//4
W = struct.unpack("<%dI" % nw, B[4:4+nw*4])
items = parse_pool(B, ps)
ntxt = sum(1 for k, _, _ in items if k == "TXT")
nid = sum(1 for k, _, _ in items if k == "ID")
print(f"{tag}: N={nw} 池: TXT={ntxt} ID={nid} 合计项={len(items)}")

# 解析 model A
ins, i = [], 0
while i < nw:
    op = W[i]; j = i+1
    while j < nw and W[j] != 0:
        j += 1
    ins.append((i, op, W[i+1:j]))
    i = j+1

print(f"指令数={len(ins)}")
by = defaultdict(Counter)
for pos, op, args in ins:
    by[(op, len(args))][tuple(args)] += 1

print(f"\n{'op':>3} {'argc':>4} {'条数':>7}  参数值域统计")
for (op, argc), cnt in sorted(by.items(), key=lambda kv: -sum(kv[1].values())):
    total = sum(cnt.values())
    if total < 3:
        continue
    allargs = [a for t in cnt for a in t]
    if not allargs:
        print(f"{op:>3} {argc:>4} {total:>7}  <无参数>")
        continue
    lo, hi = min(allargs), max(allargs)
    small = sum(1 for a in allargs if a <= 32)
    mid = sum(1 for a in allargs if 32 < a < 4000)
    big = sum(1 for a in allargs if a >= 4000)
    ex = cnt.most_common(3)
    print(f"{op:>3} {argc:>4} {total:>7}  min={lo:<12} max={hi:<12} ≤32:{small:<7} 33..3999:{mid:<6} ≥4000:{big:<6}")
    for t, c in ex:
        print(f"       示例 x{c}: {t}")
