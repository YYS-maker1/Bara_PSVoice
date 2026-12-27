# -*- coding: utf-8 -*-
"""Probe: classify a stereo/two-channel wav using mid/side/left/right and custom window length."""
import os, sys, wave, numpy as np
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from bgm_chroma import load_feat, chroma, TARGET

def cen(f):
    f = f - f.mean(axis=1, keepdims=True)
    n = np.linalg.norm(f, axis=1, keepdims=True)
    n[n < 1e-9] = 1
    return f / n

def tracks(W):
    tr = {}
    for i in range(1, 31):
        f = cen(load_feat('%02d' % i, 'pc'))
        tr[i] = np.stack([f[s:s+W] for s in range(0, len(f)-W+1, 4)])
    return tr

def classify(f, W, tr):
    if len(f) < W:
        f = np.pad(f, ((0, W-len(f)), (0, 0)))
    w = cen(f[:W])
    sc = {i: float(np.einsum('kij,ij->k', t, w).max())/W for i, t in tr.items()}
    return sorted(((s, i) for i, s in sc.items()), reverse=True)[:5]

def read_audio(path, t0, dur, mode):
    with wave.open(path, 'rb') as w:
        sr = w.getframerate(); ch = w.getnchannels(); n = w.getnframes()
        w.setpos(min(n, int(t0*sr)))
        raw = w.readframes(int(dur*sr))
    a = np.frombuffer(raw, dtype='<i2').astype(np.float32)/32768.0
    if ch >= 2:
        a = a.reshape(-1, ch)
        if mode == 'mid':
            x = a.mean(axis=1)
        elif mode == 'side':
            x = (a[:, 0] - a[:, 1]) / 2
        elif mode == 'left':
            x = a[:, 0]
        else:
            x = a[:, 1]
    else:
        x = a
    x = x[np.arange(0, len(x)-1, sr/TARGET).astype(np.int64)]
    return x

if __name__ == '__main__':
    path = sys.argv[1]
    offs = [float(x) for x in sys.argv[2:]] if len(sys.argv) > 2 else [0, 3, 6, 9]
    for W in (27, 40, 54):
        tr = tracks(W)
        for mode in ('mid', 'side', 'left'):
            print('--- W=%d mode=%s' % (W, mode))
            for t in offs:
                x = read_audio(path, t, W*2048/TARGET + 1.0, mode)
                f = chroma(x)
                print(' t=%5.1f' % t, [(round(s, 2), i) for s, i in classify(f, W, tr)])
