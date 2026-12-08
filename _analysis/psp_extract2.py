"""psp_extract2.py — 抓全部 *.vmc.zp（含 special/syuki/date/ed 等字母名）。"""
import sys, os, struct, zlib, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\psp\vmc"
os.makedirs(OUT, exist_ok=True)

d = open(AFS, "rb").read()
n = struct.unpack("<I", d[4:8])[0]
ent = [struct.unpack("<II", d[8 + i * 8:16 + i * 8]) for i in range(n)]

pat = re.compile(rb"([0-9A-Za-z_]{2,16})\.vmc\.zp\x00")
found = {}
for i, (off, size) in enumerate(ent):
    blob = d[off:off + size]
    if b".vmc.zp" not in blob:
        continue
    for m in pat.finditer(blob):
        st = m.end()
        while st < len(blob) and blob[st] == 0:
            st += 1
        if blob[st:st + 3] != b"\x1f\x8b\x08":
            continue
        do = zlib.decompressobj(16 + 15)
        try:
            raw = do.decompress(blob[st:]) + do.flush()
        except Exception as e:
            print("  %s 解压失败 %s" % (m.group(1).decode(), e))
            continue
        name = m.group(1).decode()
        found[name] = len(raw)
        with open(os.path.join(OUT, name + ".vmc"), "wb") as f:
            f.write(raw)

print("抠出 %d 个脚本：" % len(found))
for k in sorted(found):
    print("   %-10s %8d 字节" % (k, found[k]))
