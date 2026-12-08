"""psp_map1.py — 把 PSP afs01.afs 的所有条目分类，找出日文字多的（=脚本）。"""
import sys, struct, gzip, zlib, collections, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"

d = open(AFS, "rb").read()
n = struct.unpack("<I", d[4:8])[0]
ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]
print("entries", n, "file", len(d))

def uncompress(off, size):
    blob = d[off:off + size]
    if blob[:4] == b"\x1f\x8b\x08\x08" or blob[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(blob), "gzip"
        except Exception:
            pass
    for wbits in (15, -15, 31):
        try:
            return zlib.decompress(blob, wbits), "zlib%d" % wbits
        except Exception:
            pass
    return None, "raw"

def jp_count(raw):
    # 粗略统计 cp932 双字节字符数
    c, i = 0, 0
    while i < len(raw) - 1:
        b = raw[i]
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEF):
            c += 1
            i += 2
        else:
            i += 1
    return c

types = collections.Counter()
rows = []
for i, (off, size) in enumerate(ent):
    head = d[off:off + 8]
    raw, how = uncompress(off, size)
    if raw is None:
        types["undecoded"] += 1
        rows.append((i, size, None, 0, how, head))
        continue
    types[how] += 1
    rows.append((i, size, len(raw), jp_count(raw), how, raw[:8]))

print("解压方式:", types.most_common())
rows.sort(key=lambda r: -r[3])
print("\n日文字数最多的 15 条:")
for i, size, usz, jp, how, head in rows[:15]:
    print("  #%-5d 压缩%9d 原始%9d 日文字%6d %s %s" %
          (i, size, usz or 0, jp, how, head.hex(" ")[:23] if isinstance(head, bytes) else ""))

# 把最像脚本的那条的前 400 字节打出来看看
best = rows[0][0]
off, size = ent[best]
raw, how = uncompress(off, size)
print("\n#%d 原始大小 %d，前 64 字节:" % (best, len(raw)))
print(" ", raw[:64].hex(" "))
print("  文本片段:", re.sub(rb"[^\x81-\x9f\xe0-\xef\x40-\x7e\x0a]", b".", raw[:300])[:200].decode("cp932", "replace"))
