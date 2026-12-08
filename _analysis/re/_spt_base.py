"""Test base=427836 for the 3625-entry offset table in 0106.spt."""
import struct, os, io

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
N = len(d)
BASE = 427836
vals = [struct.unpack_from("<I", d, 413336 + 4 * k)[0] for k in range(3625)]

# record-start set: position right after 0x00, with \r\n within 60 bytes
starts = set()
for p in range(1, N):
    if d[p - 1] == 0 and d.find(b"\x0d\x0a", p, p + 60) > 0:
        starts.add(p)

hit = sum(1 for v in vals if BASE + v in starts)
print("hits: %d / %d" % (hit, len(vals)))
print("first 12 table vals -> pos:", [(v, BASE + v, (BASE + v) in starts) for v in vals[:12]])
for v in vals[:8]:
    p = BASE + v
    print("  off=%d pos=%d %r" % (v, p, d[p:p + 30]))
print("max val", max(vals), "-> pos", BASE + max(vals))
