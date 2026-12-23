import os, sys, wave, numpy as np
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
PC = os.path.join(ROOT, '_analysis', 'tmp_bgm_pc')
PSP = os.path.join(ROOT, '_analysis', 'psp_voices')
TARGET = 11025
NFFT = 4096
HOP = 2048

def read_wav_mono(path):
    with wave.open(path, 'rb') as w:
        sr = w.getframerate(); ch = w.getnchannels(); n = w.getnframes()
        raw = w.readframes(n)
    # 16-bit PCM little-endian
    a = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    # decimate to target
    if sr != TARGET:
        step = sr / TARGET
        idx = np.arange(0, len(a)-1, step).astype(np.int64)
        a = a[idx]
    return a

def chroma(a):
    # simple high-pass/mean removal
    a = a - a.mean()
    # frames
    if len(a) < NFFT:
        a = np.pad(a, (0, NFFT-len(a)))
    nfr = 1 + (len(a)-NFFT)//HOP
    win = np.hanning(NFFT).astype(np.float32)
    feats = np.empty((nfr, 12), dtype=np.float32)
    freqs = np.fft.rfftfreq(NFFT, 1.0/TARGET)
    # map freq to pitch class for bins in range
    valid = (freqs >= 55) & (freqs <= 5000)
    midi = 69 + 12*np.log2(freqs[valid]/440.0)
    pc = np.round(midi).astype(int) % 12
    for i in range(nfr):
        fr = a[i*HOP:i*HOP+NFFT] * win
        mag = np.abs(np.fft.rfft(fr))
        m = mag[valid]
        f = np.zeros(12, dtype=np.float32)
        np.add.at(f, pc, m)
        f = np.log1p(f)
        n = np.linalg.norm(f)
        if n > 1e-8:
            f /= n
        feats[i] = f
    return feats

def load_feat(name, kind):
    cache = os.path.join(ROOT, '_analysis', 'tmp_bgm_feat')
    os.makedirs(cache, exist_ok=True)
    p = os.path.join(cache, kind + '_' + name + '.npy')
    if os.path.exists(p):
        return np.load(p)
    if kind == 'pc':
        a = read_wav_mono(os.path.join(PC, name + '.wav'))
    else:
        a = read_wav_mono(os.path.join(PSP, name + '.wav'))
    f = chroma(a)
    np.save(p, f)
    return f

def sim_seq(x, y, maxlag=None, seg=None):
    # x, y normalized frame chroma. return best mean cosine over aligned overlapping frames for shifts.
    # align y over x with shifts: y shifted by lag relative to x
    if seg:
        x = x[:seg]
    nx, ny = len(x), len(y)
    if maxlag is None:
        maxlag = ny - 1
    best = (-1, 0, 0)
    # For speed, compare only if lengths manageable
    for lag in range(-maxlag, maxlag+1, 2):
        # x[i] vs y[i+lag]
        i0 = max(0, -lag); i1 = min(nx, ny - lag)
        if i1 - i0 < 10: continue
        xx = x[i0:i1]; yy = y[i0+lag:i1+lag]
        # cosine per frame = sum products; normalized
        s = np.mean(np.sum(xx*yy, axis=1))
        if s > best[0]:
            best = (s, lag, i1-i0)
    return best

if __name__ == '__main__':
    # load all
    pcs = {i: load_feat(f'{i:02d}', 'pc') for i in range(1, 31)}
    psps = {}
    for f in os.listdir(PSP):
        if f.endswith('.wav') and os.path.getsize(os.path.join(PSP, f)) > 5*1024*1024:
            psps[f[:-4]] = load_feat(f[:-4], 'psp')
    print('features', {k: v.shape for k,v in list(pcs.items())[:2]}, len(psps))
    # coarse: compare first 200 frames with shifts scan; print top matches for each PC track
    for i in range(1, 31):
        x = pcs[i]
        scores = []
        for name, y in psps.items():
            s, lag, ov = sim_seq(x, y, maxlag=min(len(y)-1, 3000), seg=min(len(x), 400))
            scores.append((s, name, lag, ov))
        scores.sort(reverse=True)
        print(i, [(round(s,3), n, lag) for s,n,lag,ov in scores[:5]])
