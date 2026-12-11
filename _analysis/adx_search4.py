"""adx_search4.py — 检查残差分布，并试「分项右移」等取整变体。"""
import sys, struct
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
VOICES = r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices"

f = open(AFS, "rb"); f.read(4); N = struct.unpack("<I", f.read(4))[0]
tbl = f.read(N * 8)

def ent(i):
    off, size = struct.unpack("<II", tbl[i * 8:i * 8 + 8])
    f.seek(off); return f.read(size)

def read_wav(path):
    d = open(path, "rb").read(); pos = 12
    while pos + 8 <= len(d):
        cid = d[pos:pos + 4]; sz = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        if cid == b"data":
            return np.frombuffer(d[pos + 8:pos + 8 + sz], dtype="<i2").astype(np.int64)
        pos += 8 + sz + (sz & 1)
    raise SystemExit("no data")

def s_series(pay, n):
    out = np.zeros(n, dtype=np.int64); o = 0
    for fi in range(len(pay) // 18):
        base = fi * 18
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(16):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                v = nib - 16 if nib >= 8 else nib
                if o < n: out[o] = v * sc
                o += 1
    return out

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
hsize = struct.unpack(">H", d[2:4])[0] + 4
nsamp = struct.unpack(">I", d[12:16])[0]
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
NN = min(nsamp, len(ref), 40000)
s = s_series(d[hsize:], NN)
x = ref[:NN]
LO = 400
x1 = x[LO:NN - 1]; x2 = x[LO - 1:NN - 2]
r = x[LO + 1:NN] - s[LO + 1:NN]

for c1, c2 in [(29629, -13397), (29612, -13379), (0x7298, -0x3350)]:
    base = c1 * x1 + c2 * x2
    for name, t in [
        ("joint trunc", base >> 14),
        ("joint round ", (base + (1 << 13)) >> 14),
        ("split trunc ", (c1 * x1 >> 14) + (c2 * x2 >> 14)),
        ("split round ", ((c1 * x1 + (1 << 13)) >> 14) + ((c2 * x2 + (1 << 13)) >> 14)),
    ]:
        diff = t - r
        eq = int((diff == 0).sum())
        print("c1=%5d c2=%6d %-12s eq=%5.2f%%  |diff|<=1: %.2f%%  max=%d"
              % (c1, c2, name, 100.0 * eq / len(r),
                 100.0 * float((np.abs(diff) <= 1).sum()) / len(r), int(np.abs(diff).max())))
