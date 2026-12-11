"""adx_search.py — 直接搜索整数系数，使 (c1*x1 + c2*x2) >> shift == x[n]-s[n] 全样本成立。"""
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

def nib_series(pay, n):
    out = np.zeros(n, dtype=np.int64); o = 0
    for fi in range(len(pay) // 18):
        base = fi * 18
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(16):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                if o < n: out[o] = s * sc
                o += 1
    return out

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
hsize = struct.unpack(">H", d[2:4])[0] + 4
nsamp = struct.unpack(">I", d[12:16])[0]
pay = d[hsize:]
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
n = min(nsamp, len(ref))
s = nib_series(pay, n)
x = ref[:n]

LO = 3000
hi = n - 2
x1 = x[LO:hi].astype(np.int64)
x2 = x[LO - 1:hi - 1].astype(np.int64)
r = (x[LO + 1:hi + 1] - s[LO + 1:hi + 1]).astype(np.int64)

best = []
for shift in (12, 13, 14):
    scale = float(1 << shift)
    c1c = int(round(1.80768326 * scale)); c2c = int(round(-0.81689745 * scale))
    span = max(3, int(round(scale * 0.01)))
    for c1 in range(c1c - span, c1c + span + 1):
        for c2 in range(c2c - span, c2c + span + 1):
            t = (c1 * x1 + c2 * x2) >> shift
            eq = int((t == r).sum())
            best.append((eq, shift, c1, c2))
best.sort(reverse=True)
print("samples compared:", len(r), " signal rms:", float(np.sqrt((x.astype(float) ** 2).mean())))
for b in best[:5]:
    print("eq=%d/%d (%.4f%%)  shift=%d c1=%d(0x%X) c2=%d" % (b[0], len(r), 100.0 * b[0] / len(r), b[1], b[2], b[2], b[3]))
