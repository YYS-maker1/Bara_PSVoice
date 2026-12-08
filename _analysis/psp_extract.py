"""psp_extract.py — 从 PSP afs01.afs 里把所有 "NNNN.vmc.zp"（gzip 过的 .vmc）抠出来。"""
import sys, os, struct, zlib, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\psp\vmc"
os.makedirs(OUT, exist_ok=True)

d = open(AFS, "rb").read()
n = struct.unpack("<I", d[4:8])[0]
ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]

pat = re.compile(rb"([0-9]{4}(?:_[0-9])?)\.vmc\.zp\x00")
found = []
for i, (off, size) in enumerate(ent):
    blob = d[off:off + size]
    if b".vmc.zp" not in blob:
        continue
    for m in pat.finditer(blob):
        st = m.end()
        if blob[st:st + 3] != b"\x1f\x8b\x08":
            continue
        do = zlib.decompressobj(16 + 15)      # 只解第一个 gzip member
        try:
            raw = do.decompress(blob[st:])
            raw += do.flush()
        except Exception as e:
            print("  %s 解压失败 %s" % (m.group(1).decode(), e))
            continue
        name = m.group(1).decode()
        found.append((i, name, len(raw), len(blob) - st - len(do.unused_data)))
        with open(os.path.join(OUT, name + ".vmc"), "wb") as f:
            f.write(raw)

print("抠出 %d 个 .vmc" % len(found))
for i, name, sz, csz in found:
    print("   条目#%-5d %-8s %8d 字节（压缩 %d）" % (i, name, sz, csz))
