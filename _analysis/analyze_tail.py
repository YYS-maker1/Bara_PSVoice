"""analyze_tail.py — 在录屏音轨里定位我们播过的语音，看它结尾之后多出来的声音。

用法: python _analysis/analyze_tail.py
"""
import io
import os
import struct
import sys

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REC = os.path.join(ROOT, "_dist", "rec.wav")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
PACK = os.path.join(ROOT, "cdvaw", "pz.vpk")
VTB = os.path.join(ROOT, "cdvaw", "pz.vtb")
TAIL_SIL_MS = 200          # 打包时加的尾部静音


def load_pack():
    vp = open(PACK, "rb").read()
    vt = open(VTB, "rb").read()
    recs = {}
    for k in range(len(vt) // 12):
        rid = vt[k * 12:k * 12 + 8].rstrip(b"\0").decode()
        recs[rid] = struct.unpack_from("<I", vt, k * 12 + 8)[0]
    offs = sorted(recs.values())

    def get(rid):
        if rid not in recs:
            return None
        off = 0x40 + recs[rid]
        nxt = [0x40 + v for v in offs if v > recs[rid]]
        ent = vp[off:(nxt[0] if nxt else len(vp))]
        p = ent.find(b"OggS")
        if p < 0:
            return None
        y, r = sf.read(io.BytesIO(ent[p:]), dtype="int16")
        return y.astype(np.float64), r

    return get


def last_played(n=12):
    seen = []
    for line in open(LOG, encoding="utf-8", errors="replace").read().splitlines():
        p = line.split("\t")
        if len(p) >= 4 and p[1] == "AV-PLAY":
            try:
                e = int(p[2])
            except ValueError:
                continue
            if (e, p[3]) not in seen:
                seen.append((e, p[3]))
    return seen[-n:]


def main():
    rec, sr = sf.read(REC, dtype="int16", always_2d=False)
    if rec.ndim > 1:
        rec = rec[:, 0]
    rec = rec.astype(np.float64)
    print("录音 %.2fs @%d" % (len(rec) / sr, sr))
    get = load_pack()
    for e, vid in reversed(last_played(10)):
        got = get("pz%06d" % e)
        if not got:
            continue
        ent, er = got
        if er != sr:
            continue
        # FFT 互相关找位置
        n = len(ent)
        if n > len(rec):
            continue
        corr = np.fft.irfft(np.fft.rfft(rec, len(rec) + n)
                            * np.conj(np.fft.rfft(ent, len(rec) + n)))
        pos = int(np.argmax(corr[:len(rec)]))
        peak = corr[pos] / (np.linalg.norm(ent) + 1e-9)
        real_len = n - int(sr * TAIL_SIL_MS / 1000)
        end = pos + real_len
        after = rec[end:end + int(sr * 0.6)]
        before = rec[max(0, pos - int(sr * 0.3)):pos]
        def rms(x):
            return float(np.sqrt((x ** 2).mean())) if len(x) else 0.0
        print("\n条目 %05d (%s) 长度 %.2fs  互相关峰 %.2f  位置 %.2fs"
              % (e, vid, real_len / sr, peak, pos / sr))
        print("  之前 300ms RMS %.0f   语音本体 RMS %.0f   之后 600ms RMS %.0f"
              % (rms(before), rms(ent), rms(after)))
        # 之后 600ms 的能量包络（20ms 一格）
        win = int(sr * 0.02)
        env = [int(rms(after[i:i + win])) for i in range(0, max(0, len(after) - win), win)]
        print("  之后的能量（每 20ms）:", " ".join(str(v) for v in env[:24]))
        sf.write(os.path.join(ROOT, "_dist", "tail_%05d.wav" % e),
                 after.astype(np.int16), sr, subtype="PCM_16")
    print("\n把每条结尾之后的 600ms 存成了 _dist/tail_<条目>.wav")


main()
