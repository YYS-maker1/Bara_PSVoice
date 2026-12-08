"""Check the boundary between message pool and string pool in 0106.spt."""
import struct, os, re
import numpy as np

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
f = open(r"D:\Cyc Rose\Bara_re\_analysis\out\spt_bound.txt", "w", encoding="utf-8")
f.write("header fields:\n")
for i in range(0, 0x60, 4):
    f.write("  %04x %d\n" % (i, struct.unpack_from("<I", d, i)[0]))
f.write("\naround 585221:\n")
for p in range(585150, 585420, 16):
    row = d[p:p + 16]
    f.write("%06x %-47s %s\n" % (p, " ".join("%02x" % c for c in row),
                                 "".join(chr(c) if 32 <= c < 127 else "." for c in row)))
zero = np.zeros(N + 1, dtype=np.int64)
arr = np.frombuffer(d, dtype=np.uint8)
zero[1:] = np.cumsum(arr == 0)
idpos = [m.start() for m in re.finditer(rb"[a-z]{2}[0-9]{6}", d)]
for P in (585221, 585222, 585220):
    idx = sorted(zero[p] - zero[P] for p in idpos)
    f.write("\nbase=%d first ids idx: %s max=%d\n" % (P, idx[:8], idx[-1]))
f.close()
print("ok")
