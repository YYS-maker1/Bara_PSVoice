import sys, struct, os, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
def parse_afs(path):
    f = open(path,"rb")
    magic = f.read(4)
    n = struct.unpack("<I", f.read(4))[0]
    tbl = f.read(n*8)
    ent = []
    for i in range(n):
        off, size = struct.unpack("<II", tbl[i*8:i*8+8])
        ent.append((off, size))
    return f, n, ent

for p in [r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS", r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"]:
    f, n, ent = parse_afs(p)
    print("="*60)
    print(os.path.basename(p), "entries:", n, "file size:", os.path.getsize(p))
    sizes = [s for _, s in ent]
    print("  条目大小: min %d, max %d, 平均 %d" % (min(sizes), max(sizes), sum(sizes)//len(sizes)))
    # 探测每条内容头部
    magics = collections.Counter()
    for i in (0, 1, 2, n//2, n-2, n-1):
        off, size = ent[i]
        f.seek(off); head = f.read(16)
        magics[head[:4]] += 1
        print(f"  [{i}] off={off} size={size} head={head!r}")
    # 全表统计头 4 字节
    cnt = collections.Counter()
    for i in range(min(n, 4000)):
        off, size = ent[i]
        f.seek(off); cnt[f.read(4)] += 1
    print("  前 4000 条头 4 字节统计:", cnt.most_common(6))
    f.close()
