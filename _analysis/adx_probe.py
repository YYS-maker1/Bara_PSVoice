"""CRI ADX / PS2 voice probe: 尝试不同数据偏移解码，用平滑度指标判断正确性。"""
import sys, struct, os, math

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"

f = open(P, 'rb')
f.read(4)
n = struct.unpack('<I', f.read(4))[0]
tbl = f.read(n * 8)
ent = [struct.unpack('<II', tbl[i * 8:i * 8 + 8]) for i in range(n)]
print('entries', n)

# ADX 4bit ADPCM 解码
A1, A2 = 0x7298, -0x3350

def decode_adx(data, channels, nsamples, hdr_size):
    off = hdr_size
    out = [[] for _ in range(channels)]
    hist = [[0, 0] for _ in range(channels)]
    block = 18 * channels
    total = 0
    pos = off
    while total < nsamples and pos + block <= len(data):
        for ch in range(channels):
            base = pos + ch * 18
            scale = (data[base] << 8) | data[base + 1]
            h1, h2 = hist[ch]
            for i in range(16):
                b = data[base + 2 + i]
                for nib in (b >> 4, b & 0xF):
                    s = nib - 16 if nib >= 8 else nib
                    x = (s * scale + A1 * h1 + A2 * h2) >> 12
                    x = max(-32768, min(32767, x))
                    out[ch].append(x)
                    h2, h1 = h1, x
            hist[ch] = [h1, h2]
        total += 32
        pos += block
    return out

def score(sig):
    if len(sig) < 1000:
        return 1e9
    diffs = [abs(sig[i] - sig[i - 1]) for i in range(1, len(sig))]
    rms = math.sqrt(sum(s * s for s in sig[:20000]) / 20000)
    d = sum(diffs[:20000]) / 20000
    return (d / rms) if rms > 1 else 1e9, rms, d

for idx in (7602, 0):
    off, size = ent[idx]
    f.seek(off)
    data = f.read(min(size, 400000))
    magic, hsz = struct.unpack('>HH', data[0:4])
    enc, blk, bits, ch = data[4], data[5], data[6], data[7]
    rate = struct.unpack('>I', data[8:12])[0]
    nsamp = struct.unpack('>I', data[12:16])[0]
    print(f'\n=== entry[{idx}] size={size} magic={magic:#x} hsz={hsz} enc={enc} blk={blk} bits={bits} ch={ch} rate={rate} nsamp={nsamp}')
    for cand in (0x28, 4 + hsz, 0x2C, 0x30, 0x40, 0x800):
        if cand >= len(data):
            continue
        sigs = decode_adx(data, ch, 20000, cand)
        r = score(sigs[0])
        print(f'   offset {cand:#06x}: 平滑度={r[0]:.3f} rms={r[1]:.0f} 平均差分={r[2]:.1f}')
f.close()
