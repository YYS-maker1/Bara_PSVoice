"""Align the 3625-entry u32 table in 0106.spt with the parsed message records."""
import struct, os

D = r"D:\Cyc Rose\Bara_re\spt"
raw = open(os.path.join(D, "0106.spt"), "rb").read()
d = bytes(x ^ 0xFF for x in raw)
END = 637324
starts = []
lens = []
pos = 0
while pos < END:
    k = d.find(b"\x0d\x0a\x00", pos, END)
    if k < 0:
        break
    starts.append(pos)
    lens.append(k + 3 - pos)
    pos = k + 3
print("parsed:", len(starts))

vals = [struct.unpack_from("<I", d, 413336 + 4 * k)[0] for k in range(3625)]
dl = [vals[k + 1] - vals[k] for k in range(3624)]

best = []
for j in range(len(lens) - 40):
    ok = sum(1 for i in range(40) if j + i < len(lens) and lens[j + i] == dl[i])
    if ok > 30:
        best.append((ok, j))
best.sort(reverse=True)
print("best alignments (score, msg index):", best[:6])
if best:
    j = best[0][1]
    base = starts[j] - vals[0]
    print("base =", base, " (msg start %d - vals[0] %d)" % (starts[j], vals[0]))
    ok = 0
    bad = []
    for i in range(len(vals)):
        p = base + vals[i]
        if p in starts:
            ok += 1
        elif len(bad) < 8:
            bad.append((i, p, d[p:p + 24]))
    print("table entries landing on a message start: %d / %d" % (ok, len(vals)))
    for b in bad:
        print("  miss i=%d off=%d %r" % (b[0], b[1], b[2]))
