"""Find where the 3625-entry offset table's chain of deltas lands in 0106.spt."""
import struct, os

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
vals = [struct.unpack_from("<I", d, 413336 + 4 * k)[0] for k in range(3625)]
dl = [vals[k + 1] - vals[k] for k in range(3624)]
print("deltas[0:12]", dl[:12], "sum12", sum(dl[:12]))

# positions whose predecessor is 0x00 (i.e. right after a NUL)
cand = [p for p in range(1, N) if d[p - 1] == 0]
candset = set(cand)
print("positions after NUL:", len(cand))

for depth in (6, 10, 14):
    off = [0]
    for i in range(depth):
        off.append(off[-1] + dl[i])
    hits = [p for p in cand if all((p + o) in candset for o in off[1:])]
    print("depth %d chain starts: %d  %s" % (depth, len(hits), hits[:10]))
    if hits:
        for p in hits[:5]:
            base = p - vals[0]
            print("  base=%d -> sample %r" % (base, d[p:p + 40]))
