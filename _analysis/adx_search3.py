"""adx_search3.py — 截断 vs 四舍五入两种取整下，搜索 Q14 整数系数。"""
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
NMAX = min(nsamp, len(ref), 40000)
s = s_series(d[hsize:], NMAX)
x = ref[:NMAX]
LO = 400
x1 = x[LO:NMAX - 1]
x2 = x[LO - 1:NMAX - 2]
r = x[LO + 1:NMAX] - s[LO + 1:NMAX]

best = []
for c1 in range(29590, 29641):
    for c2 in range(-13400, -13359):
        base = c1 * x1 + c2 * x2
        for name, add in (("trunc", 0), ("round", 1 << 13)):
            t = (base + add) >> 14
            eq = int((t == r).sum())
            best.append((eq, name, c1, c2))
best.sort(reverse=True)
print("samples", len(r))
for eq, name, c1, c2 in best[:8]:
    print("%s c1=%d c2=%d  eq=%d (%.2f%%)" % (name, c1, c2, eq, 100.0 * eq / len(r)))
