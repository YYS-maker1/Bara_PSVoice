"""Find the string-pool base by testing whether the 436 voice-ID strings are referenced."""
import struct, os, re
import numpy as np

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
CODE_END = 413336

arr = np.frombuffer(d, dtype=np.uint8)
zero = np.zeros(N + 1, dtype=np.int64)
zero[1:] = np.cumsum(arr == 0)

# positions of the 436 ids
idpos = [m.start() for m in re.finditer(rb"[a-z]{2}[0-9]{6}", d)]
print("id strings:", len(idpos))
# keep only those in the pool area
idpos = [p for p in idpos if p > 500000]
print("ids in pool area:", len(idpos))

vals = set()
for i in range(0, CODE_END - 4, 4):
    v = struct.unpack_from("<I", d, i)[0]
    if v < 9000:
        vals.add(v)
vals = sorted(vals)
print("distinct small code values:", len(vals))

score = []
for P in range(480000, 665760 - 9000):
    idx = {(zero[p] - zero[P]) for p in idpos}
    hit = sum(1 for v in vals if v in idx)
    score.append((hit, P))
score.sort(reverse=True)
for h, P in score[:8]:
    print("base=%d hits=%d" % (P, h))
