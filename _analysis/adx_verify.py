"""adx_verify.py — 用候选系数做整数解码，比对 WAV：统计逐样本相等率与 SNR。"""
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

def decode(d, c1, c2, shift, h1=0, h2=0, limit=None):
    hsize = struct.unpack(">H", d[2:4])[0] + 4
    nsamp = struct.unpack(">I", d[12:16])[0]
    pay = d[hsize:]
    if limit: nsamp = min(nsamp, limit)
    out = np.zeros(nsamp, dtype=np.int64)
    o = 0
    for fi in range(len(pay) // 18):
        base = fi * 18
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(16):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                x = s * sc + ((c1 * h1 + c2 * h2) >> shift)
                if x > 32767: x = 32767
                elif x < -32768: x = -32768
                h2, h1 = h1, x
                if o < nsamp: out[o] = x
                o += 1
                if o >= nsamp: break
            if o >= nsamp: break
        if o >= nsamp: break
    return out

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
ref = read_wav(VOICES + "\\%05d.ogg" % idx)

cands = [
    ("std 0x7298/-0x3350 sh14 h0", 0x7298, -0x3350, 14, 0, 0),
    ("fit 29617/-13384 sh14 h0", 29617, -13384, 14, 0, 0),
    ("fit 29617/-13384 sh14 h12", 29617, -13384, 14, 12, 12),
    ("fit 14808/-6692 sh13 h0", 14808, -6692, 13, 0, 0),
    ("fit 7404/-3346 sh12 h0", 7404, -3346, 12, 0, 0),
]
for name, c1, c2, sh, h1, h2 in cands:
    out = decode(d, c1, c2, sh, h1, h2)
    m = min(len(out), len(ref))
    a = out[:m].astype(np.float64); b = ref[:m].astype(np.float64)
    eq = int((out[:m] == ref[:m]).sum())
    err = a - b
    snr = 10 * np.log10((b ** 2).sum() / max((err ** 2).sum(), 1e-9))
    print("%-30s eq=%.4f%%  maxdiff=%d  snr=%.1fdB" % (name, 100.0 * eq / m, int(np.abs(err).max()), snr))
