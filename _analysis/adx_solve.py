"""adx_solve.py — 用最小二乘精确求解 ADX 的两个整数预测系数与移位。"""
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
    out = np.zeros(n, dtype=np.int64)
    o = 0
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

# r[n] = (c1*x[n-1] + c2*x[n-2]) >> shift
r = x - s
lo = 2000
m = n - 2
x1 = x[lo:m + 1].astype(np.float64)
x2 = x[lo - 1:m].astype(np.float64)
y = r[lo + 1:m + 2].astype(np.float64) + 0.5   # 取区间中点

A = np.stack([x1, x2], axis=1)
sol, *_ = np.linalg.lstsq(A, y, rcond=None)
print("lsq raw coefs (shift=14):", sol)   # y 已是 r*..., 需要再乘 2^14

for shift in (12, 13, 14, 15, 16):
    a, b = sol[0] * (1 << shift), sol[1] * (1 << shift)
    print("shift=%2d -> c1=%.1f (0x%X)  c2=%.1f (0x%X)" % (shift, a, int(round(a)), b, int(round(b))))
