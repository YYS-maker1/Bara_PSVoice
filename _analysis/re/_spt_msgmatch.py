"""Compare message record lengths in 0106.spt with the u32 table at 413336."""
import struct, os

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)

END = 637324
msgs = []
pos = 0
while pos < END:
    k = d.find(b"\x0d\x0a\x00", pos, END)
    if k < 0:
        break
    msgs.append(d[pos:k + 3])
    pos = k + 3
print("messages parsed:", len(msgs))
print("first msg offset:", 0, "last end:", pos)

vals = [struct.unpack_from("<I", d, 413336 + 4 * k)[0] for k in range(3625)]
deltas = [vals[k + 1] - vals[k] for k in range(30)]
print("table deltas[:30]:", deltas)
print("msg lens[:30]:", [len(m) for m in msgs[:30]])
lens = [len(m) for m in msgs]
# how many msgs have length in table delta range
print("msg len stats: min %d max %d avg %.1f" % (min(lens), max(lens), sum(lens) / len(lens)))
from collections import Counter
c = Counter(lens)
print("common lens:", c.most_common(10))
# try to align deltas with msg lengths
dl = [vals[k + 1] - vals[k] for k in range(3624)]
hits = sum(1 for x in dl if x in c)
print("deltas that are also message lengths: %d / %d" % (hits, len(dl)))
