"""探针 B：用 .lst 的 label 地址反推「跳转指令」格式
1) 全字数组 W = [4, pool_start)，长度 N
2) L = .lst 里的 label 字地址
3) 对每个候选 opcode，统计 "op, addr" 且 addr∈L 的比例
"""
import struct, sys, os
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
LSTDIR = r"D:\Cyc Rose\Bara_re\_analysis\lst"

def pool_start(B, code_end):
    # 与 pool_export 相同判据（避免 import 触发重跑）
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
code_end = 4 + WC * 4
ps = pool_start(B, code_end)
nw = (ps - 4) // 4
W = struct.unpack("<%dI" % nw, B[4:4 + nw * 4])
print(f"{tag}: WORDCOUNT={WC}  全字数组长度 N={nw}  (code_end@{code_end}, pool@{ps})")
print(f"      4+WC*4={code_end}; 尾部从字 {WC} 开始，尾部字数 {nw-WC}")

Lb = open(rf"{LSTDIR}\{tag}.lst.bin", "rb").read()
nl = struct.unpack("<I", Lb[:4])[0]
L = [v for v in struct.unpack("<%dI" % nl, Lb[4:4 + nl * 4]) if v]
print(f".lst: count={nl} 非零 {len(L)} 个 label: {L}")
print(f"  label 是否都 < N: {[v for v in L if v >= nw]}")

Ls = set(L)
print("\n--- 每个 label 被「等于它」的字引用次数 ---")
pos_of = defaultdict(list)
for i, v in enumerate(W):
    if v in Ls:
        pos_of[v].append(i)
for v in L:
    pp = pos_of[v]
    prev = Counter(W[i - 1] for i in pp if i > 0)
    nxt = Counter(W[i + 1] for i in pp if i + 1 < nw)
    print(f"  label {v:>7}: 引用 {len(pp):>3} 次, 前一个字 {prev.most_common(4)}, 后一个字 {nxt.most_common(4)}")

print("\n--- 候选 'op,<label>' 指令：全数组扫描 ---")
res = []
for op in range(0, 80):
    hit = 0
    for i in range(nw - 1):
        if W[i] == op and W[i + 1] in Ls:
            hit += 1
    if hit:
        res.append((hit, op))
res.sort(reverse=True)
print("  命中次数（op 后紧跟 label 地址）:", res[:15])
cnt = Counter(W)
print("  这些 op 在全数组出现次数:", [(op, cnt[op]) for _, op in res[:15]])

print("\n--- 尾部区（字 WC..N）内容 ---")
tail = W[WC:]
print(f"  尾部字数={len(tail)} min={min(tail)} max={max(tail)}")
for i in range(0, min(len(tail), 120), 10):
    print(f"  T{i:>4}: " + " ".join(f"{v:>9}" for v in tail[i:i + 10]))
print("  ...")
for i in range(max(0, len(tail) - 60), len(tail), 10):
    print(f"  T{i:>4}: " + " ".join(f"{v:>9}" for v in tail[i:i + 10]))
ctor = Counter(tail)
print(f"  尾部不同值={len(ctor)}; 出现>5次:", ctor.most_common(12))
print(f"  尾部值∈lst label 的个数: {sum(1 for v in tail if v in Ls)}")
print(f"  尾部值 >= WC 的个数: {sum(1 for v in tail if v >= WC)}  范围: {sorted(set(v for v in tail if v>=WC))[:20]}")
