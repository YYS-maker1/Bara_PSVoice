"""adx_probe2.py — 打印头与首帧、并穷举 偏移/块大小/系数，找与 WAV 完全一致的解。"""
import sys, struct
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
VOICES = r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices"

f = open(AFS, "rb"); f.read(4); N = struct.unpack("<I", f.read(4))[0]
tbl = f.read(N * 8)

def ent(i):
    off, size = struct.unpack("<II", tbl[i * 8:i * 8 + 8])
    f.seek(off)
    return f.read(size)

def read_wav(path):
    d = open(path, "rb").read()
    pos = 12
    while pos + 8 <= len(d):
        cid = d[pos:pos + 4]; sz = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        if cid == b"data":
            return np.frombuffer(d[pos + 8:pos + 8 + sz], dtype="<i2").astype(np.int64)
        pos += 8 + sz + (sz & 1)
    raise SystemExit("no data")

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 10411
d = ent(idx)
print("entry", idx, "size", len(d))
print("header bytes:", d[:40].hex(" "))
hsize = struct.unpack(">H", d[2:4])[0] + 4
print("hsize", hsize, "enc", d[4], "block", d[5], "bits", d[6], "ch", d[7],
      "rate", struct.unpack(">I", d[8:12])[0],
      "nsamp", struct.unpack(">I", d[12:16])[0], "ver", d[18], "flags", d[19])
pay = d[hsize:]
print("payload", len(pay), "first 24:", pay[:24].hex(" "))
ref = read_wav(VOICES + "\\%05d.ogg" % idx)
print("ref", len(ref), "first 12", ref[:12].tolist())

def dec(pay, off, block, c1, c2, sign2, nframes):
    out = np.zeros(nframes * block * 2, dtype=np.int64)
    h1 = h2 = 0; o = 0
    fsz = 2 + block
    for fi in range(nframes):
        base = off + fi * fsz
        if base + fsz > len(pay): break
        sc = struct.unpack(">H", pay[base:base + 2])[0]
        for bi in range(block):
            b = pay[base + 2 + bi]
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                x = ((s * sc) << 12) + c1 * h1 + sign2 * c2 * h2
                x >>= 12
                x = 32767 if x > 32767 else (-32768 if x < -32768 else x)
                h2, h1 = h1, x
                out[o] = x; o += 1
    return out[:o]

best = []
for off in (0, 2, 4):
    for block in (16, 18, 20, 32):
        for c1, c2 in ((0x7298, 0x3350), (0x7298, -0x3350), (0x7298, 0x3350)):
            for sign2 in (1, -1):
                nframes = (len(pay) - off) // (2 + block)
                out = dec(pay, off, block, c1, c2, sign2, nframes)
                m = min(len(out), len(ref))
                if m < 1000: continue
                eq = int((out[:m] == ref[:m]).sum())
                frac = eq / m
                if frac > 0.5:
                    best.append((frac, off, block, hex(c1), hex(c2), sign2, len(out), out[:8].tolist()))
best.sort(reverse=True)
for b in best[:6]:
    print("MATCH %.4f off=%d block=%d c1=%s c2=%s sign2=%d len=%d head=%s" % b)
if not best:
    out = dec(pay, 2, 18, 0x7298, 0x3350, -1, (len(pay) - 2) // 20)
    print("no match; sample dec head", out[:16].tolist())
