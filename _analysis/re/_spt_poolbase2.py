"""Find the string-pool base in 0106.spt (numpy)."""
import struct, os
import numpy as np

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
CODE_END = 413336

S = np.zeros(N, dtype=bool)
arr = np.frombuffer(d, dtype=np.uint8)
S[1:] = arr[:-1] == 0  # position right after a NUL

vals = []
for i in range(0, CODE_END - 4, 4):
    v = struct.unpack_from("<I", d, i)[0]
    if v < 12000:
        vals.append(v)
print("small code values:", len(vals))
sub = vals[:1500]

P0, P1 = 400000, 665700 - 12000
hits = np.zeros(P1 - P0, dtype=np.int32)
for v in sub:
    seg = S[P0 + v:P1 + v]
    hits += seg[:P1 - P0]
idx = np.argsort(hits)[::-1][:8]
for k in idx:
    print("base=%d hits=%d / %d" % (P0 + k, hits[k], len(sub)))
