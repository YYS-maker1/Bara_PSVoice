"""adx_search2.py — 小范围精确搜索 shift=14 的整数系数（用真实样本验证递推关系）。"""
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
n = min(nsamp, len(ref), 60000)
s = nib_series(pay, n)
x = ref[:n]

LO = 500
x1 = x[LO:n - 1]
x2 = x[LO - 1:n - 2]
r = x[LO + 1:n] - s[LO + 1:n]

res = []
for c1 in range(29600, 29636):
    for c2 in range(-13400, -13364):
        t = (c1 * x1 + c2 * x2) >> 14
        eq = int((t == r).sum())
        res.append((eq, c1, c2))
res.sort(reverse=True)
print("samples", len(r))
for eq, c1, c2 in res[:6]:
    print("eq=%d (%.3f%%)  c1=%d 0x%X  c2=%d" % (eq, 100.0 * eq / len(r), c1, c1, c2))

# 用最优系数跑完整解码并与 WAV 比对
eq, c1, c2 = res[0]
def decode_all(c1, c2):
    out = np.zeros(nsamp, dtype=np.int64); h1 = h2 = 0; o = 0
    for fi in range(len(pay) // 18):
        base = fi * 18
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(16):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                sv = nib - 16 if nib >= 8 else nib
                v = sv * sc + ((c1 * h1 + c2 * h2) >> 14)
                if v > 32767: v = 32767
                elif v < -32768: v = -32768
                h2, h1 = h1, v
                if o < nsamp: out[o] = v
                o += 1
    return out
out = decode_all(c1, c2)
m = min(len(out), len(ref))
a = out[:m].astype(np.float64); b = ref[:m].astype(np.float64)
eqn = int((out[:m] == ref[:m]).sum())
err = a - b
snr = 10 * np.log10((b ** 2).sum() / max((err ** 2).sum(), 1e-9))
print("full decode: eq=%.4f%% maxdiff=%d snr=%.1fdB" % (100.0 * eqn / m, int(np.abs(err).max()), snr))
