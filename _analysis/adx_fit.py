"""adx_fit.py — 从已解出的 PCM 反推 ADX 帧布局与滤波系数（最小二乘）。"""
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
block = d[5]
pay = d[hsize:]
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
print("payload", len(pay), "block", block, "ref", len(ref))
print("ref max abs", np.abs(ref).max(), "ref[:16]", ref[:16].astype(int).tolist())

def nibbles(pay, off, block, nframes, hi_first=True):
    s = []
    for fi in range(nframes):
        base = off + fi * (2 + block)
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(block):
            b = pay[base + 2 + bi]
            for nib in ((b >> 4, b & 15) if hi_first else (b & 15, b >> 4)):
                v = nib - 16 if nib >= 8 else nib
                s.append(v * sc)
    return np.array(s, dtype=np.float64)

for off in (0, 2, 4):
    for hi in (True, False):
        nfr = (len(pay) - off) // (2 + block)
        s = nibbles(pay, off, block, nfr, hi)
        n = min(len(s), len(ref))
        # 拟合 ref[n] = s[n] + a*ref[n-1] + b*ref[n-2]
        m = n - 2
        A = np.stack([ref[1:m + 1], ref[0:m]], axis=1)
        b_ = ref[2:m + 2] - s[2:m + 2]
        sol, res, *_ = np.linalg.lstsq(A, b_, rcond=None)
        pred = A @ sol
        err = np.sqrt(np.mean((pred - b_) ** 2))
        print("off=%d hi=%s n=%d  a=%.4f b=%.4f rmserr=%.2f" % (off, hi, n, sol[0], sol[1], err))
