"""adx_fit3.py — 把增益也当未知数，联合拟合 ref[n] = g*s[n] + a*ref[n-1] + b*ref[n-2]。"""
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
            return np.frombuffer(d[pos + 8:pos + 8 + sz], dtype="<i2").astype(np.float64)
        pos += 8 + sz + (sz & 1)
    raise SystemExit("no data")

def s_series(pay, n):
    out = np.zeros(n); o = 0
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

for idx in [int(a) for a in sys.argv[1:]] or [10411]:
    d = ent(idx)
    hsize = struct.unpack(">H", d[2:4])[0] + 4
    nsamp = struct.unpack(">I", d[12:16])[0]
    ref = read_wav(VOICES + "\\%05d.ogg" % idx)
    n = min(nsamp, len(ref))
    s = s_series(d[hsize:], n)
    x = ref[:n]
    LO = 300
    A = np.stack([s[LO:n - 1], x[LO - 1:n - 2], x[LO - 2:n - 3]], axis=1)
    y = x[LO + 1:n]
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    g, aa, bb = sol
    pred = A @ sol
    err = pred - y
    print("entry %5d  g=%.6f  a=%.7f  b=%.7f  rmse=%.3f  -> c1=%.2f c2=%.2f"
          % (idx, g, aa, bb, float(np.sqrt((err ** 2).mean())), aa / g * 16384, bb / g * 16384))
