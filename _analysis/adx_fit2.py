"""adx_fit2.py — 试不同的帧长(含 scale 与否)与 nibble 顺序，用最小二乘判定正确解析。"""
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

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
hsize = struct.unpack(">H", d[2:4])[0] + 4
pay = d[hsize:]
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
print("payload", len(pay), "hsize", hsize, "ref", len(ref), "rms", float(np.sqrt((ref**2).mean())))

def s_from(pay, fsize, hi_first, off=0):
    out = []
    nfr = (len(pay) - off) // fsize
    for fi in range(nfr):
        base = off + fi * fsize
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(fsize - 2):
            b = pay[base + 2 + bi]
            for nib in ((b >> 4, b & 15) if hi_first else (b & 15, b >> 4)):
                v = nib - 16 if nib >= 8 else nib
                out.append(v * sc)
    return np.array(out, dtype=np.float64), nfr

for fsize in (18, 20, 16, 24, 34):
    for hi in (True, False):
        s, nfr = s_from(pay, fsize, hi)
        n = min(len(s), len(ref))
        if n < 500: continue
        m = n - 2
        A = np.stack([ref[1:m + 1], ref[0:m]], axis=1)
        y = ref[2:m + 2] - s[2:m + 2]
        sol, *_ = np.linalg.lstsq(A, y, rcond=None)
        pred = A @ sol
        err = float(np.sqrt(((pred - y) ** 2).mean()))
        print("fsize=%2d hi=%d nfr=%4d samples=%6d  a=%.4f b=%.4f  rmse=%9.1f  (ref rms %.1f)"
              % (fsize, hi, nfr, len(s), sol[0], sol[1], err, float(np.sqrt((ref**2).mean()))))
