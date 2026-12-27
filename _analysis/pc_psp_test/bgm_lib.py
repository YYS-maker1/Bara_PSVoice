# -*- coding: utf-8 -*-
"""BGM chroma classification helpers for PSP recordings.

Templates come from _analysis/tmp_bgm_pc/01..30.wav (PC single-loop BGM),
via bgm_chroma.load_feat (already cached under _analysis/tmp_bgm_feat).
A centered, per-frame-mean-removed chroma window (~5s) is compared against
all sliding windows of each track; the best cosine similarity per track is
used as its score (same approach as bgm_templates_test_cen.py).
"""
import os
import sys
import wave
import numpy as np

sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from bgm_chroma import load_feat, chroma, TARGET

W = 27
WIN_SECONDS = W * 2048.0 / TARGET


def cen(f):
    f = f - f.mean(axis=1, keepdims=True)
    n = np.linalg.norm(f, axis=1, keepdims=True)
    n[n < 1e-9] = 1
    return f / n


class Templates:
    def __init__(self, W=W):
        self.W = W
        self.tracks = {}
        for i in range(1, 31):
            f = cen(load_feat('%02d' % i, 'pc'))
            if len(f) >= W:
                self.tracks[i] = np.stack([f[s:s + W] for s in range(0, len(f) - W + 1, 4)])

    def classify(self, a):
        f = chroma(a)
        W = self.W
        if len(f) < W:
            f = np.pad(f, ((0, W - len(f)), (0, 0)))
        w = cen(f[:W])
        sc = {i: float(np.einsum('kij,ij->k', t, w).max()) / W
              for i, t in self.tracks.items()}
        ranked = sorted(((s, i) for i, s in sc.items()), reverse=True)
        top = ranked[:5]
        margin = top[0][0] - top[1][0] if len(top) > 1 else 0.0
        return {"track": top[0][1], "score": round(top[0][0], 4),
                "margin": round(margin, 4),
                "top": [(round(s, 4), i) for s, i in top]}


def read_segment(path, t0, dur):
    """Read [t0,t0+dur] from a recording, downmix to mono, decimate to 11025."""
    with wave.open(path, 'rb') as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        n = w.getnframes()
        w.setpos(min(n, max(0, int(t0 * sr))))
        raw = w.readframes(max(0, int(dur * sr)))
    a = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    a = a[np.arange(0, len(a) - 1, sr / TARGET).astype(np.int64)]
    return a


def analyze(path, enter_offset, duration=None, step=1.0, threshold=0.55,
            margin=0.04, templates=None):
    if templates is None:
        templates = Templates()
    with wave.open(path, 'rb') as w:
        total = w.getnframes() / float(w.getframerate())
    end = total if duration is None else min(total, enter_offset + duration)
    out = []
    t = max(0.0, enter_offset)
    while t + WIN_SECONDS <= end + 0.05:
        a = read_segment(path, t, WIN_SECONDS + 0.05)
        c = templates.classify(a)
        c["t"] = round(t, 2)
        c["confident"] = (c["score"] >= threshold and c["margin"] >= margin)
        out.append(c)
        t += step
    return out


def runs(timeline, min_len=1):
    """Collapse confident windows into runs of the same track."""
    out = []
    for r in timeline:
        if not r["confident"]:
            continue
        if out and out[-1]["track"] == r["track"]:
            out[-1]["last_t"] = r["t"]
            out[-1]["n"] += 1
            out[-1]["score_sum"] += r["score"]
        else:
            out.append({"track": r["track"], "first_t": r["t"], "last_t": r["t"],
                        "n": 1, "score_sum": r["score"]})
    # merge tiny one-window runs sandwiched between the same track unless min_len
    changed = True
    while changed:
        changed = False
        for i in range(1, len(out) - 1):
            if (out[i]["n"] < min_len and out[i - 1]["track"] == out[i + 1]["track"]):
                out[i - 1]["last_t"] = out[i + 1]["last_t"]
                out[i - 1]["n"] += out[i]["n"] + out[i + 1]["n"]
                out[i - 1]["score_sum"] += out[i]["score_sum"] + out[i + 1]["score_sum"]
                del out[i:i + 2]
                changed = True
                break
    for r in out:
        r["avg_score"] = round(r["score_sum"] / max(1, r["n"]), 3)
        del r["score_sum"]
    return out


if __name__ == "__main__":
    import json
    sys.stdout.reconfigure(encoding='utf-8')
    path = sys.argv[1]
    off = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    tl = analyze(path, off)
    for r in tl:
        print(r["t"], r["top"][:3], "conf" if r["confident"] else "")
    print("runs", runs(tl))
