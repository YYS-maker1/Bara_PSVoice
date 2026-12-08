"""adx_exact.py — 用整数系数 (Q14) 解码，与 WAV 逐样本比对。"""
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

def decode(pay, nsamp, c1, c2, shift, h1=0, h2=0):
    out = np.zeros(nsamp, dtype=np.int64)
    fsize = 18
    nfr = len(pay) // fsize
    o = 0
    for fi in range(nfr):
        base = fi * fsize
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(16):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                x = s * sc + ((c1 * h1 + c2 * h2) >> shift)
                x = 32767 if x > 32767 else (-32768 if x < -32768 else x)
                h2, h1 = h1, x
                if o < nsamp: out[o] = x
                o += 1
    return out

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
hsize = struct.unpack(">H", d[2:4])[0] + 4
nsamp = struct.unpack(">I", d[12:16])[0]
pay = d[hsize:]
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
print("nsamp", nsamp, "ref", len(ref), "payload", len(pay), "frames", len(pay) // 18)

for name, c1, c2, sh in [("Q14 0x7298/-0x3350", 0x7298, -0x3350, 14),
                         ("Q14 0x7298/-0x3350 h=12", 0x7298, -0x3350, 14)]:
    h1 = h2 = 12 if "h=12" in name else 0
    out = decode(pay, nsamp, c1, c2, sh, h1, h2)
    m = min(len(out), len(ref))
    eq = int((out[:m] == ref[:m]).sum())
    print("%-28s eq=%d/%d (%.3f%%)  dec[:8]=%s ref[:8]=%s"
          % (name, eq, m, 100.0 * eq / m, out[:8].tolist(), ref[:8].tolist()))
    if eq != m:
        bad = np.nonzero(out[:m] != ref[:m])[0]
        print("   first bad idx", bad[:10].tolist(), "count", len(bad))
        for i in bad[:6]:
            print("     [%d] dec=%d ref=%d" % (i, out[i], ref[i]))
