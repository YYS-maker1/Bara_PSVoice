"""探针 A：代码区结构 + 尾部区内容"""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"

fn = sys.argv[1] if len(sys.argv) > 1 else "0106"
B = open(rf"{VMCDIR}\{fn}.vmc.bin", "rb").read()
WC = struct.unpack("<I", B[:4])[0]
code_end = 4 + WC * 4
print(f"{fn}: size={len(B)} WORDCOUNT={WC} code_end={code_end}")
W = struct.unpack("<%dI" % WC, B[4:code_end])

print("\n--- 前 48 个字 ---")
for i in range(0, 48, 8):
    print(f"{i:>7}: " + " ".join(f"{v:>10}" for v in W[i:i+8]))

print("\n--- 小值直方图 (0..32) ---")
from collections import Counter
c = Counter(v for v in W if v <= 32)
for k in range(33):
    if c[k]:
        print(f"  {k:>3} : {c[k]}")

print("\n--- 尾部区 (code_end .. pool_start) ---")
# pool start: 用 pool_export 的判据重算
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
from pool_export import find_pool_start  # noqa
st = find_pool_start(B, max(0, code_end - 8192))
print(f"pool_start={st} 尾部字节={st-code_end} 尾部字数={(st-code_end)//4}")
tw = struct.unpack("<%dI" % ((st - code_end) // 4), B[code_end:code_end + ((st - code_end) // 4) * 4])
print(f"尾部字数={len(tw)} min={min(tw)} max={max(tw)}")
print("  尾部前 40 字:")
for i in range(0, min(40, len(tw)), 8):
    print(f"  {i:>4}: " + " ".join(f"{v:>10}" for v in tw[i:i+8]))
print(f"  尾部后 24 字:")
for i in range(max(0, len(tw) - 24), len(tw), 8):
    print(f"  {i:>4}: " + " ".join(f"{v:>10}" for v in tw[i:i+8]))
# 尾部值分布
cs = Counter(tw)
print(f"  尾部不同值 {len(cs)} 个；最常见:", cs.most_common(8))
print(f"  尾部值 <={WC} 的个数: {sum(1 for v in tw if v <= WC)}")
