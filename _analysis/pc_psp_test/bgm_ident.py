# -*- coding: utf-8 -*-
"""Classify BGM from an arbitrary wav using the PC track chroma templates.

Usage: python bgm_ident.py <wav> [offset_seconds ...]
Prints RMS per requested offset and top-5 track matches of a centered 54-frame window.
"""
import os, sys, wave, numpy as np
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from bgm_chroma import load_feat, chroma, TARGET
W = 54
ROOT = r'D:\Cyc Rose\Bara_re\_analysis'

def cen(f):
    f = f - f.mean(axis=1, keepdims=True)
    n = np.linalg.norm(f, axis=1, keepdims=True)
    n[n < 1e-9] = 1
    return f / n

_tracks = None
def load_tracks():
    global _tracks
    if _tracks is None:
        _tracks = {}
        for i in range(1, 31):
            f = cen(load_feat('%02d' % i, 'pc'))
            _tracks[i] = np.stack([f[s:s+W] for s in range(0, len(f)-W+1, 4)])
    return _tracks

def classify(f):
    if len(f) < W:
        f = np.pad(f, ((0, W-len(f)), (0, 0)))
    w = cen(f[:W])
    tr = load_tracks()
    sc = {i: float(np.einsum('kij,ij->k', t, w).max())/W for i, t in tr.items()}
    return sorted(((s, i) for i, s in sc.items()), reverse=True)[:5]

def readwav(path, t0=0, dur=10):
    with wave.open(path, 'rb') as w:
        sr = w.getframerate(); ch = w.getnchannels(); n = w.getnframes()
        w.setpos(min(n, int(t0*sr)))
        raw = w.readframes(int(dur*sr))
    a = np.frombuffer(raw, dtype='<i2').astype(np.float32)/32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    a = a[np.arange(0, len(a)-1, sr/TARGET).astype(np.int64)]
    return a

if __name__ == '__main__':
    path = sys.argv[1]
    offs = [float(x) for x in sys.argv[2:]]
    if not offs:
        offs = list(range(0, max(1, int(wave.open(path, 'rb').getnframes() / wave.open(path, 'rb').getframerate()) - 9), 2))
    for t in offs:
        a = readwav(path, t, 10.0)
        rms = float(np.sqrt((a*a).mean())) if len(a) else 0.0
        print('t=%6.1f rms=%.4f' % (t, rms), [(round(s, 3), i) for s, i in classify(chroma(a))])
