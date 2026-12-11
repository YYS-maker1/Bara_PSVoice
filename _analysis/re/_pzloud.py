"""_pzloud.py — 解码 pz.vpk 里的若干条目，量响度（判断"这句很轻"是音频本身还是音量算错）。

pz.vpk 的条目 = 假 RIFF 头 + 真 Ogg Vorbis（48kHz）。这里按 pz.vtb 定位、
跳过 RIFF 头取 Ogg 流，用 soundfile 解码后统计：
    时长 / 峰值 / 整体 RMS / 最响 0.5 秒的 RMS

用法：
    py _analysis\\re\\_pzloud.py 6992 6993 6994 6995
    py _analysis\\re\\_pzloud.py --id kn070032 kn070033      # 也可以直接给语音 ID
"""
import io
import os
import struct
import sys

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
VPK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
IDX = os.path.join(ROOT, "JPVoice.idx")


def db(x):
    return 20.0 * np.log10(max(float(x), 1e-9) / 32768.0)


def load_vpk():
    vt = open(VTB, "rb").read()
    recs = {}
    for k in range(len(vt) // 12):
        name = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode("ascii", "replace")
        recs[name] = struct.unpack_from("<I", vt, k * 12 + 8)[0]
    vp = open(VPK, "rb").read()
    return recs, vp


def load_idx():
    m = {}
    for line in io.open(IDX, encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and not p[0].startswith("#"):
            m[p[0]] = int(p[1])
    return m


def entry_bytes(recs, vp, ent):
    name = "pz%06d" % ent
    if name not in recs:
        return None
    o = recs[name]
    s = 0x40 + o
    offs = sorted(recs.values())
    nxt = [0x40 + v for v in offs if v > o]
    e = vp[s:(nxt[0] if nxt else len(vp))]
    p = e.find(b"OggS")
    return e[p:] if p >= 0 else None


def measure(ogg):
    y, r = sf.read(io.BytesIO(ogg), dtype="float64", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    pcm = y * 32768.0
    dur = len(pcm) / float(r)
    peak = float(np.abs(pcm).max()) if len(pcm) else 0.0
    rms = float(np.sqrt((pcm ** 2).mean())) if len(pcm) else 0.0
    seg = int(r * 0.5)
    best = 0.0
    for i in range(0, max(1, len(pcm) - seg), max(1, seg // 2)):
        v = float(np.sqrt((pcm[i:i + seg] ** 2).mean()))
        if v > best:
            best = v
    # 末 0.2s（引擎没写满/我们清零那段的判断用）
    tail = pcm[-int(r * 0.2):] if len(pcm) > r * 0.2 else pcm
    trms = float(np.sqrt((tail ** 2).mean())) if len(tail) else 0.0
    return dur, r, peak, rms, best, trms


def main():
    args = sys.argv[1:]
    recs, vp = load_vpk()
    idx = None
    items = []
    if args and args[0] == "--id":
        idx = load_idx()
        for vid in args[1:]:
            if vid not in idx:
                print("%-10s 不在 JPVoice.idx" % vid)
                continue
            items.append((vid, idx[vid]))
    else:
        for a in args:
            items.append(("pz%06d" % int(a, 0), int(a, 0)))

    print("%-10s %-7s %6s %7s %8s %8s %8s %8s" %
          ("id", "entry", "rate", "dur", "peak", "rms", "loud0.5s", "tail0.2s"))
    for label, ent in items:
        e = entry_bytes(recs, vp, ent)
        if e is None:
            print("%-10s %-7d 缺失" % (label, ent))
            continue
        try:
            dur, r, peak, rms, best, trms = measure(e)
        except Exception as ex:
            print("%-10s %-7d 解码失败: %s" % (label, ent, ex))
            continue
        print("%-10s %-7d %6d %6.2fs %7.1f %6.1fdB %6.1fdB %6.1fdB"
              % (label, ent, r, dur, peak, db(rms), db(best), db(trms)))


main()
