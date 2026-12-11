"""mkvoicepack.py — 把 ps2_voices/*.ogg(PCM WAV) 里「PC 缺口」的语音打包成 voices.pak。

编码：IMA ADPCM 4bit，单声道，可选二阶预测器（默认开，语音上约 +3.5dB）。
格式（小端）:
    char  magic[8]   = "JPVPAK2\\0"
    u32   version    = 2
    u32   rate
    u32   order      (1 或 2)
    u32   n_entries
    u32   entry_no[n]
    u32   offset[n]
    u32   nbytes[n]
    数据区：每条语音一段 IMA 流，状态(pred=0,index=0)从每条开头重置

用法:
    python mkvoicepack.py build [--rate 24000] [--order 2] [--limit N]
    python mkvoicepack.py verify [entry ...]
"""
import sys, os, struct
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
VOICES = os.path.join(A, "ps2_voices")
OUT = os.path.join(ROOT, "_dist")

INDEX_TABLE = [-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8]
STEP_TABLE = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230,
    253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327,
    3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
    12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767]
C1, C2 = 0x7298, -0x3350            # 二阶预测器，Q14


def read_wav(path):
    d = open(path, "rb").read()
    pos = 12
    while pos + 8 <= len(d):
        cid = d[pos:pos + 4]
        sz = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        if cid == b"data":
            return np.frombuffer(d[pos + 8:pos + 8 + sz], dtype="<i2").astype(np.int32)
        pos += 8 + sz + (sz & 1)
    return None


def lowpass_decimate(x, rate_in, rate_out):
    """整数倍降采样：63 抽头 Hamming 窗 sinc，截止 0.35×新奈奎斯特（压掉超声的量化噪声）。"""
    if rate_in == rate_out:
        return x.astype(np.int32)
    assert rate_in % rate_out == 0, (rate_in, rate_out)
    f = rate_in // rate_out
    fc = 0.35 / f
    n = 63
    t = np.arange(n) - (n - 1) / 2.0
    h = np.sinc(2 * fc * t) * np.hamming(n)
    h /= h.sum()
    y = np.convolve(x.astype(np.float64), h, mode="same")
    return np.rint(y[::f]).astype(np.int32)


def ima_encode(samples, order=2):
    out = bytearray()
    pred = 0
    idx = 0
    h1 = h2 = 0
    n = len(samples)
    i = 0
    while i < n:
        byte = 0
        for half in (0, 1):
            if i >= n:
                nib = 0
            else:
                if order == 2:
                    pred = (C1 * h1 + C2 * h2) >> 14
                step = STEP_TABLE[idx]
                diff = int(samples[i]) - pred
                sign = 8 if diff < 0 else 0
                if diff < 0:
                    diff = -diff
                code = 0
                if diff >= step:
                    code |= 4; diff -= step
                if diff >= (step >> 1):
                    code |= 2; diff -= (step >> 1)
                if diff >= (step >> 2):
                    code |= 1
                vp = step >> 3
                if code & 4: vp += step
                if code & 2: vp += step >> 1
                if code & 1: vp += step >> 2
                p = pred - vp if sign else pred + vp
                p = -32768 if p < -32768 else (32767 if p > 32767 else p)
                idx = idx + INDEX_TABLE[code | sign]
                idx = 0 if idx < 0 else (88 if idx > 88 else idx)
                h2, h1 = h1, p
                nib = code | sign
            byte = (nib << 4) if half == 0 else (byte | nib)
            i += 1
        out.append(byte)
    return bytes(out)


def ima_decode(data, nsamples=None, order=2):
    out = np.zeros(len(data) * 2, dtype=np.int32)
    pred = 0
    idx = 0
    h1 = h2 = 0
    o = 0
    for b in data:
        for nib in (b >> 4, b & 15):
            if order == 2:
                pred = (C1 * h1 + C2 * h2) >> 14
            step = STEP_TABLE[idx]
            code = nib & 7
            sign = nib & 8
            vp = step >> 3
            if code & 4: vp += step
            if code & 2: vp += step >> 1
            if code & 1: vp += step >> 2
            p = pred - vp if sign else pred + vp
            p = -32768 if p < -32768 else (32767 if p > 32767 else p)
            idx = idx + INDEX_TABLE[nib]
            idx = 0 if idx < 0 else (88 if idx > 88 else idx)
            h2, h1 = h1, p
            if o < len(out):
                out[o] = p
            o += 1
    return out if nsamples is None else out[:nsamples]


def needed_entries():
    """从 JPVoice.map + JPVoice.idx 求「PC 缺口」的 AFS 条目号集合。"""
    ids = set()
    for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and p[2] == "1" and p[1]:
            ids.add(p[1])
    idx = {}
    for line in open(os.path.join(ROOT, "JPVoice.idx"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and p[0]:
            idx[p[0]] = int(p[1])
    entries = sorted({idx[i] for i in ids if i in idx})
    missing = sorted(i for i in ids if i not in idx)
    return ids, entries, missing


def build(rate=24000, order=2, limit=None):
    ids, entries, missing = needed_entries()
    print("map 可补唯一 ID %d 个；能在 idx 里定位 %d 个 -> %d 个 AFS 条目"
          % (len(ids), len(ids) - len(missing), len(entries)))
    if missing:
        print("  无 idx 的 ID 样例:", missing[:5])
    if limit:
        entries = entries[:limit]

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "voices.pak")
    total_raw = total_pcm = total_adp = 0
    kept = []
    with open(path, "wb") as f:
        f.write(b"JPVPAK2\0")
        f.write(struct.pack("<IIII", 2, rate, order, len(entries)))
        table_pos = f.tell()
        f.write(b"\0" * (12 * len(entries)))

        for n, e in enumerate(entries):
            src = os.path.join(VOICES, "%05d.ogg" % e)
            if not os.path.exists(src):
                continue
            pcm48 = read_wav(src)
            if pcm48 is None or len(pcm48) == 0:
                continue
            pcm = lowpass_decimate(pcm48, 48000, rate)
            adp = ima_encode(pcm, order)
            off = f.tell()
            f.write(adp)
            kept.append((e, off, len(adp)))
            total_raw += os.path.getsize(src)
            total_pcm += len(pcm) * 2
            total_adp += len(adp)
            if n and n % 1500 == 0:
                print("  %d/%d  已写 %.1f MB" % (n, len(entries), total_adp / 1e6), flush=True)

        f.seek(table_pos)
        for (e, off, nb) in kept:
            f.write(struct.pack("<I", e))
        for (e, off, nb) in kept:
            f.write(struct.pack("<I", off))
        for (e, off, nb) in kept:
            f.write(struct.pack("<I", nb))
        f.seek(0, 2)

    print("\n写出 %s" % path)
    print("  条目       %d" % len(kept))
    print("  原始 WAV   %.2f GB" % (total_raw / 1e9))
    print("  %dHz PCM   %.2f GB" % (rate, total_pcm / 1e9))
    print("  ADPCM      %.1f MB" % (total_adp / 1e6))
    print("  相对原始   缩小 %.1f 倍" % (total_raw / max(total_adp, 1)))
    return kept


def read_pack(path=None):
    path = path or os.path.join(OUT, "voices.pak")
    d = open(path, "rb").read()
    assert d[:8] == b"JPVPAK2\0", d[:8]
    ver, rate, order, n = struct.unpack("<IIII", d[8:24])
    off = 24
    entries = struct.unpack("<%dI" % n, d[off:off + 4 * n]); off += 4 * n
    offs = struct.unpack("<%dI" % n, d[off:off + 4 * n]); off += 4 * n
    nbs = struct.unpack("<%dI" % n, d[off:off + 4 * n]); off += 4 * n
    return d, dict(ver=ver, rate=rate, order=order, n=n), entries, offs, nbs


def verify(args):
    d, hdr, entries, offs, nbs = read_pack()
    print("pak: v%d rate=%d order=%d entries=%d size=%.1f MB"
          % (hdr["ver"], hdr["rate"], hdr["order"], hdr["n"], len(d) / 1e6))
    pos = {e: i for i, e in enumerate(entries)}
    picks = [int(x) for x in args] if args else list(entries[:5])
    for e in picks:
        if e not in pos:
            print("  entry %d 不在包里" % e)
            continue
        i = pos[e]
        pcm = ima_decode(d[offs[i]:offs[i] + nbs[i]], order=hdr["order"])
        src = os.path.join(VOICES, "%05d.ogg" % e)
        ref = lowpass_decimate(read_wav(src), 48000, hdr["rate"])
        m = min(len(pcm), len(ref))
        a = pcm[:m].astype(np.float64)
        b = ref[:m].astype(np.float64)
        err = a - b
        snr = 10 * np.log10((b ** 2).sum() / max((err ** 2).sum(), 1e-9))
        print("  entry %5d  %6d 采样  %7d 字节  SNR=%.1f dB" % (e, m, nbs[i], snr))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        rate, order, limit = 24000, 2, None
        i = 2
        while i < len(sys.argv):
            if sys.argv[i] == "--rate":
                rate = int(sys.argv[i + 1]); i += 2
            elif sys.argv[i] == "--order":
                order = int(sys.argv[i + 1]); i += 2
            elif sys.argv[i] == "--limit":
                limit = int(sys.argv[i + 1]); i += 2
            else:
                i += 1
        build(rate, order, limit)
    elif cmd == "verify":
        verify(sys.argv[2:])
