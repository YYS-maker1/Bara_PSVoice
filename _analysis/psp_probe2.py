"""psp_probe2.py — PSP AFS01 里 1922 个 gzip 资源：解压后找脚本(.vmc)并查 学生一。"""
import sys, struct, gzip, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"

d = open(AFS, "rb").read()
n = struct.unpack("<I", d[4:8])[0]
ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]

def texts(raw):
    out, cur, i = [], bytearray(), 0
    while i < len(raw):
        b = raw[i]
        if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF:
            cur.append(b)
            cur.append(raw[i + 1] if i + 1 < len(raw) else 0)
            i += 2
            continue
        if len(cur) >= 6:
            out.append(cur.decode("cp932", "replace"))
        cur = bytearray()
        i += 1
    return out

cand = []
ok = bad = 0
for i, (off, size) in enumerate(ent):
    head = d[off:off + 4]
    if head != b"\x1f\x8b\x08\x08":
        continue
    try:
        raw = gzip.decompress(d[off:off + size])
        ok += 1
    except Exception:
        bad += 1
        continue
    wc = struct.unpack("<I", raw[:4])[0] if len(raw) >= 8 else 0
    if len(raw) > 10000 and 4 + wc * 4 < len(raw) and wc > 1000:
        cand.append((i, raw, wc))

print("gzip 解压成功 %d，失败 %d；疑似脚本 %d" % (ok, bad, len(cand)))
print("脚本条目:", [c[0] for c in cand][:20])

targets = ["学生一", "学生二", "小使いさん、何か用", "何か用", "至難の業"]
hit = collections.Counter()
sample = {}
for i, raw, wc in cand:
    for s in texts(raw):
        for t in targets:
            if t in s:
                hit[t] += 1
                sample.setdefault(t, (i, s[:70]))
print("命中:", dict(hit))
for t, v in sample.items():
    print("   ", t, "->", v)

# 顺便：如果没有脚本，就在所有解压内容里找
if not cand:
    allhit = collections.Counter()
    for i, (off, size) in enumerate(ent[:400]):
        if d[off:off + 4] != b"\x1f\x8b\x08\x08":
            continue
        try:
            raw = gzip.decompress(d[off:off + size])
        except Exception:
            continue
        for s in texts(raw):
            for t in targets:
                if t in s:
                    allhit[t] += 1
    print("全量文字命中:", dict(allhit))
