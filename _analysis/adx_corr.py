"""adx_corr.py — 检查解码波形与 WAV 的关系：相关系数、最佳增益、频域比值。"""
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

def decode(d, c1, c2):
    hsize = struct.unpack(">H", d[2:4])[0] + 4
    nsamp = struct.unpack(">I", d[12:16])[0]
    pay = d[hsize:]
    out = np.zeros(nsamp); h1 = h2 = 0; o = 0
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

for idx in [int(a) for a in sys.argv[1:]] or [10411]:
    d = ent(idx)
    ref = read_wav(VOICES + "\\%05d.ogg" % idx)
    dec = decode(d, 29617, -13384)
    m = min(len(dec), len(ref))
    a, b = dec[:m], ref[:m]
    g = float(np.dot(a, b) / max(np.dot(a, a), 1e-9))
    c = float(np.corrcoef(a, b)[0, 1])
    err = a * g - b
    snr = 10 * np.log10((b ** 2).sum() / max((err ** 2).sum(), 1e-9))
    print("entry %5d  n=%d  gain=%.5f  corr=%.6f  snr(gain)=%.1fdB" % (idx, m, g, c, snr))
    # 频域比值（前 2^17 点）
    L = 1 << 17
    if m > L:
        X = np.fft.rfft(a[:L]); Y = np.fft.rfft(b[:L])
        H = np.abs(Y) / np.maximum(np.abs(X), 1e-9)
        freqs = np.fft.rfftfreq(L, 1 / 48000.0)
        for lo, hi in [(0, 200), (200, 500), (500, 1000), (1000, 4000), (4000, 12000), (12000, 20000)]:
            sel = (freqs >= lo) & (freqs < hi)
            print("    %5d-%5d Hz  |Y|/|X| median=%.4f" % (lo, hi, float(np.median(H[sel]))))
