"""psp_map2.py — 找出没解压出来的条目，按头 4 字节分类，并筛"日文字多"的（脚本候选）。"""
import sys, struct, gzip, zlib, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"

d = open(AFS, "rb").read()
n = struct.unpack("<I", d[4:8])[0]
ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]

def decomp(off, size):
    blob = d[off:off + size]
    if blob[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(blob), "gzip"
        except Exception:
            return None, "gzip-bad"
    return None, "raw"

heads = collections.Counter()
rawmulti = []
for i, (off, size) in enumerate(ent):
    blob = d[off:off + size]
    if blob[:2] == b"\x1f\x8b":
        continue
    key = blob[:4]
    heads[key[:4]] += 1
    rawmulti.append((i, off, size, key))

print("未压缩/未识别条目:", len(rawmulti))
for k, c in heads.most_common(12):
    print("   %s  x%d" % (k.hex(" "), c))

# 在未压缩条目里数 cp932 双字节字符
def jp(raw, limit=400000):
    c = 0
    for i in range(0, min(len(raw) - 1, limit), 2):
        b = raw[i]
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEF):
            c += 1
    return c

scored = []
for i, off, size, key in rawmulti:
    blob = d[off:off + size]
    scored.append((jp(blob), i, size, key))
scored.sort(reverse=True)
print("\n未压缩条目里日文字最多的 10 条:")
for s, i, size, key in scored[:10]:
    print("   #%-5d size %8d jp %6d  head %s" % (i, size, s, key.hex(" ")))

# 顺便：解压出来的条目里，找不是 MIG 的
print("\n解压后不是 MIG 的条目:")
cnt = 0
for i, (off, size) in enumerate(ent):
    raw, how = decomp(off, size)
    if raw is None:
        continue
    if raw[:4] != b"MIG.":
        cnt += 1
        if cnt <= 12:
            print("   #%-5d 原始 %8d %s head %s" % (i, len(raw), how, raw[:12].hex(" ")))
print("   共", cnt, "条")
