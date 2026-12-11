"""Dump 0106.spt bytes around pool offset 106959 with table values marked."""
import struct, os, io

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
BASE = 427836
vals = [struct.unpack_from("<I", d, 413336 + 4 * k)[0] for k in range(3625)]
marks = {}
for i, v in enumerate(vals[:40]):
    marks.setdefault(BASE + v, []).append(i)

lo, hi = BASE + vals[0] - 24, BASE + vals[0] + 200
f = io.open(r"D:\Cyc Rose\Bara_re\_analysis\out\spt_zoom.txt", "w", encoding="utf-8")
for p in range(lo, hi, 16):
    row = d[p:p + 16]
    txt = "".join(chr(c) if 32 <= c < 127 else "." for c in row)
    tag = ""
    for q in range(p, p + 16):
        if q in marks:
            tag += " ^tbl[%s]" % ",".join(str(x) for x in marks[q])
    f.write("%06x off=%-7d %-47s %s %s\n" % (p, p - BASE, " ".join("%02x" % c for c in row), txt, tag))
f.close()
print("done", lo, hi)
