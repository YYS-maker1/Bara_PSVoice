"""adx_dec.py — 原型：ADX(CRI) 4-bit ADPCM 解码，并与已有 PCM WAV 逐样本比对。

用法: adx_dec.py <afs_entry_index>
"""
import sys, os, struct
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
VOICES = r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices"

COEF1, COEF2 = 0x7298, 0x3350

def afs_entry(idx):
    with open(AFS, "rb") as f:
        f.read(4)
        n = struct.unpack("<I", f.read(4))[0]
        assert idx < n, (idx, n)
        f.seek(8 + idx * 8)
        off, size = struct.unpack("<II", f.read(8))
        f.seek(off)
        return f.read(size)

def parse(d):
    assert struct.unpack(">H", d[0:2])[0] == 0x8000, "not ADX"
    hsize = struct.unpack(">H", d[2:4])[0] + 4
    enc = d[4]; block = d[5]; bits = d[6]; ch = d[7]
    rate = struct.unpack(">I", d[8:12])[0]
    nsamp = struct.unpack(">I", d[12:16])[0]
    ver = d[18]
    return dict(hsize=hsize, enc=enc, block=block, bits=bits, ch=ch,
                rate=rate, nsamp=nsamp, ver=ver), d[hsize:]

def decode_4bit(payload, frames, ch=1):
    """frames: number of 36-sample blocks per channel."""
    out = np.zeros(frames * 36, dtype=np.int32)
    hist1 = hist2 = 0
    o = 0
    for fi in range(frames):
        base = fi * (2 + 18 * ch)
        if base + 2 > len(payload):
            break
        scale = struct.unpack(">H", payload[base:base + 2])[0]
        p = base + 2
        for bi in range(18):
            if p >= len(payload):
                break
            b = payload[p]; p += 1
            for nib in (b >> 4, b & 15):
                s = nib - 16 if nib >= 8 else nib
                x = (s * scale << 12) + COEF1 * hist1 + COEF2 * hist2
                x >>= 12
                if x > 32767: x = 32767
                elif x < -32768: x = -32768
                hist2, hist1 = hist1, x
                if o < len(out):
                    out[o] = x
                o += 1
    return out[:o]

def read_wav(path):
    d = open(path, "rb").read()
    assert d[:4] == b"RIFF" and d[8:12] == b"WAVE"
    pos = 12
    fmt = None
    while pos + 8 <= len(d):
        cid = d[pos:pos + 4]; sz = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + sz]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif cid == b"data":
            return fmt, np.frombuffer(body, dtype="<i2").copy()
        pos += 8 + sz + (sz & 1)
    raise SystemExit("no data chunk")

def main():
    idx = int(sys.argv[1])
    d = afs_entry(idx)
    h, payload = parse(d)
    print("header:", h, "payload", len(payload))

    # 先按 nsamp 推帧数
    frames = (h["nsamp"] + 35) // 36
    pcm = decode_4bit(payload, frames)
    print("decoded samples:", len(pcm))

    wpath = os.path.join(VOICES, "%05d.ogg" % idx)
    if not os.path.exists(wpath):
        print("no wav to compare")
        return
    fmt, ref = read_wav(wpath)
    print("wav fmt:", fmt, "samples:", len(ref))

    n = min(len(pcm), len(ref))
    a = pcm[:n].astype(np.int32); b = ref[:n].astype(np.int32)
    eq = int((a == b).sum())
    print("identical: %d / %d (%.2f%%)" % (eq, n, 100.0 * eq / max(n, 1)))
    if eq != n:
        d_ = a - b
        print("max abs diff", int(np.abs(d_).max()), "mean", float(np.abs(d_).mean()))
        bad = np.nonzero(a != b)[0][:12]
        for i in bad:
            print("  [%d] dec=%d ref=%d" % (i, a[i], b[i]))

main()
