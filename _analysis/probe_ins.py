"""探针 C：验证 [op][args...][0] / [op][nargs][args...] 两种指令模型"""
import struct, sys
from collections import Counter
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

tag = sys.argv[1] if len(sys.argv) > 1 else "0106"
B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
ps = pool_start(B, 4 + WC * 4)
nw = (ps - 4) // 4
W = struct.unpack("<%dI" % nw, B[4:4 + nw * 4])
print(f"{tag}: N={nw}  WC={WC}  float(1431699462)={struct.unpack('<f', struct.pack('<I',1431699462))[0]}")

def parse_until0(W):
    i, ins, bad_op, argc = 0, [], 0, Counter()
    n = len(W)
    while i < n:
        op = W[i]
        j = i + 1
        while j < n and W[j] != 0:
            j += 1
        args = W[i + 1:j]
        ins.append((i, op, args))
        if op > 64:
            bad_op += 1
        argc[len(args)] += 1
        i = j + 1
    return ins, bad_op, argc

ins, bad, argc = parse_until0(W)
print(f"\n模型 A  [op][args..][0]:")
print(f"  指令数={len(ins)}  扫到末尾 i={ins[-1][0] if ins else 0}  op>64 的比例={bad/len(ins):.3%}")
print(f"  argc 分布={argc.most_common(10)}")
print(f"  op 直方图={Counter(op for _,op,_ in ins).most_common(20)}")
print("  前 24 条:")
for pos, op, args in ins[:24]:
    print(f"    {pos:>7}: op={op:<6} args={args[:8]}{'...' if len(args)>8 else ''}")

# 模型 B: [op][nargs][args...]
print(f"\n模型 B  [op][nargs][args...]:")
i, bad2, cnt2 = 0, 0, 0
ops2 = Counter()
n = len(W)
while i + 1 < n:
    op, na = W[i], W[i + 1]
    ops2[op] += 1
    if op > 64:
        bad2 += 1
    cnt2 += 1
    i += 2 + na
    if na > 64:
        break
print(f"  指令数={cnt2}  op>64={bad2}  op 直方图={ops2.most_common(12)}")
