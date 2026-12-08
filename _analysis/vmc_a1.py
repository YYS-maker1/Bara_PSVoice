import sys, struct, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
print("size", len(B))
print("head 64:", B[:64].hex(" "))
print("head u32 x8:", [struct.unpack("<I", B[i*4:i*4+4])[0] for i in range(8)])

ID = re.compile(rb'[a-z][a-z0-9][0-9]{6}')
ids = [(m.start(), m.group().decode()) for m in ID.finditer(B)]
print("ID 出现数:", len(ids), "首个 ID 位置:", ids[0] if ids else None)
print("最后一个 ID 位置:", ids[-1] if ids else None)

# 文本区与 ID 区边界：第一个 ID 之前最后一个 CRLF 文本
first = ids[0][0]
print("首 ID 前 96 字节:", B[first-96:first].hex(" "))
print("首 ID 前 96 文本:", B[first-96:first].decode("cp932", "replace").replace("\r\n", "⏎").replace("\x00", "·"))

# 统计：连续 ID 簇
clusters = []
cur = [ids[0]]
for p, s in ids[1:]:
    if p - cur[-1][0] <= 24:
        cur.append((p, s))
    else:
        clusters.append(cur); cur = [(p, s)]
clusters.append(cur)
print("ID 簇数:", len(clusters), " 最大簇:", max(len(c) for c in clusters))
for c in clusters[:5]:
    print(f"   簇 @{c[0][0]:#08x} n={len(c)}: {[x[1] for x in c[:6]]}")

# 常量区起点猜测：取第一个簇起点前的对齐
print()
print("=== 代码区 u32 落在 ID 区/文本区的统计 ===")
const_start = 687112
vals = struct.unpack("<%dI" % ((const_start)//4), B[:const_start])
inconst = [i for i, v in enumerate(vals) if const_start <= v < len(B)]
print("落在常量区的 u32 个数:", len(inconst), " 前 20:", [(hex(i*4), hex(vals[i])) for i in inconst[:20]])
