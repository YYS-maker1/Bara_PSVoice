"""psp_probe.py — 看 PSP 的 AFS01 里有没有和 PS2 同构的 .vmc 脚本，并抽文本查 学生一。"""
import sys, struct, zlib, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"

d = open(AFS, "rb").read()
print("magic", d[:4], "size", len(d))
if d[:4] == b"AFS\0":
    n = struct.unpack("<I", d[4:8])[0]
    ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]
else:
    n = struct.unpack("<I", d[4:8])[0]
    ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]
print("entries", n)

magic = collections.Counter()
vmc = []
for i, (off, size) in enumerate(ent):
    head = d[off:off + 16]
    magic[head[:4]] += 1
    if head[:4] == b"ZPRS":
        # zlib 头在 ZPRS 之后
        try:
            raw = zlib.decompress(d[off + 4:off + size])
        except Exception:
            continue
        if raw[:4] == struct.pack("<I", 0) or True:
            wc = struct.unpack("<I", raw[:4])[0]
            if 4 + wc * 4 < len(raw) and wc > 1000:
                vmc.append((i, off, size, raw, wc))
print("magics:", magic.most_common(6))
print("疑似 .vmc 条目:", len(vmc), [v[0] for v in vmc[:12]])

# 在解出来的东西里找 cp932 文本
def find_text(raw):
    out = []
    i = 0
    cur = bytearray()
    while i < len(raw):
        b = raw[i]
        if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF:
            cur.append(b)
            cur.append(raw[i + 1] if i + 1 < len(raw) else 0)
            i += 2
            continue
        if cur:
            if len(cur) >= 6:
                out.append(cur.decode("cp932", "replace"))
            cur = bytearray()
        i += 1
    return out

targets = ["学生一", "学生二", "小使いさん、何か用", "何か用"]
hit = collections.Counter()
samples = {}
for i, off, size, raw, wc in vmc[:40]:
    for s in find_text(raw):
        for t in targets:
            if t in s:
                hit[t] += 1
                samples.setdefault(t, (i, s[:60]))
print("命中:", dict(hit))
for t, v in samples.items():
    print("   ", t, "->", v)
