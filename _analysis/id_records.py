import sys, re, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
IDRE = re.compile(rb'[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00')
for f in ("0106.vmc.bin", "0102.vmc.bin"):
    B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\\" + f, "rb").read()
    hits = list(IDRE.finditer(B))
    print("=" * 70)
    print(f, "ID 记录数", len(hits))
    # 检查每条后面的 u32（记录内 +8 已经是 0；看下一条前是否紧邻）
    gaps = collections.Counter()
    for m in hits:
        gaps[B[m.start()+12:m.start()+16] if m.start()+16 <= len(B) else b""] += 0
    # 连续 ID 链长度
    runs = []
    prev = None
    for m in hits:
        if prev is not None and m.start() == prev + 12:
            runs[-1] += 1
        else:
            runs.append(1)
        prev = m.start()
    print(" 连续 ID 链:", collections.Counter(runs).most_common(10))
    # 每个 ID 前 8 字节（可能是头）
    pre = collections.Counter()
    for m in hits[:400]:
        pre[bytes(B[m.start()-8:m.start()])] += 1
    print(" ID 前 8 字节最常见:", [(k.hex(' '), v) for k, v in pre.most_common(6)])
    # 第一条 ID 前 24 字节
    m = hits[0]
    print(" 首条 ID 前 24 字节:", B[m.start()-24:m.start()].hex(' '))
