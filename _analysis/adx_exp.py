"""adx_exp.py — 试不同的 ADX 系数/公式，找出与 vgmstream 输出逐样本一致的那个。"""
import sys, struct
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
VOICES = r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices"

_f = open(AFS, "rb"); _f.read(4); _N = struct.unpack("<I", _f.read(4))[0]
_tbl = _f.read(_N * 8)

def afs_entry(i):
    off, size = struct.unpack("<II", _tbl[i * 8:i * 8 + 8])
    _f.seek(off)
    return _f.read(size)

def parse(d):
    hsize = struct.unpack(">H", d[2:4])[0] + 4
    return dict(hsize=hsize, enc=d[4], block=d[5], bits=d[6], ch=d[7],
                rate=struct.unpack(">I", d[8:12])[0],
                nsamp=struct.unpack(">I", d[12:16])[0], ver=d[18],
                coef1=struct.unpack(">H", d[20:22])[0] if d[18] < 4 else None), d[hsize:]

def read_wav(path):
    d = open(path, "rb").read()
    pos = 12
    while pos + 8 <= len(d):
        cid = d[pos:pos + 4]; sz = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + sz]
        if cid == b"data":
            return np.frombuffer(body, dtype="<i2").astype(np.int64)
        pos += 8 + sz + (sz & 1)
    raise SystemExit("no data")

def dec(pay, nsamp, block, c1, c2, c2sign=1, ch=1):
    frames = (nsamp + 35) // 36
    out = np.zeros(frames * 36, dtype=np.int64)
    h1 = h2 = 0
    o = 0
    fsz = 2 + block * ch
    for fi in range(frames):
        base = fi * fsz
        if base + 2 > len(pay):
            break
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        p = base + 2
        for bi in range(block):
            if p >= len(pay):
                break
            b = pay[p]; p += 1
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                x = ((s * sc) << 12) + c1 * h1 + c2sign * c2 * h2
                x >>= 12
                if x > 32767: x = 32767
                elif x < -32768: x = -32768
                h2, h1 = h1, x
                if o < len(out): out[o] = x
                o += 1
    return out[:nsamp]

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = afs_entry(idx)
h, pay = parse(d)
print("header", h, "payload", len(pay))
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
print("ref samples", len(ref))

variants = [
    ("7298/3350 both +", 0x7298, 0x3350, 1),
    ("7298/-3350", 0x7298, 0x3350, -1),
    ("7298/3350 swap hist", 0x3350, 0x7298, 1),
]
for name, c1, c2, s2 in variants:
    out = dec(pay, h["nsamp"], h["block"], c1, c2, s2)
    m = min(len(out), len(ref))
    eq = int((out[:m] == ref[:m]).sum())
    print("%-22s eq=%d/%d (%.2f%%)" % (name, eq, m, 100.0 * eq / max(m, 1)))
    print("    dec[:8]", out[:8].tolist())
    print("    ref[:8]", ref[:8].tolist())
