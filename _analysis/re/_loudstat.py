"""_loudstat.py — 统计整批 PS2 源录音的响度分布，看"偏轻"的条目有多少、是不是普遍现象。

用 ps2_voices/NNNNN.ogg（其实是 PCM WAV），只取峰值（快），并给出分位数与
"比中位数低 6dB 以上"的条目清单（前 40 条）。

用法：
    py _analysis\\re\\_loudstat.py
"""
import io
import struct
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
VOICES = ROOT + r"\_analysis\ps2_voices"
IDX = ROOT + r"\JPVoice.idx"


def load_idx():
    m = {}
    for line in io.open(IDX, encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and not p[0].startswith("#"):
            try:
                m[p[0]] = int(p[1])
            except ValueError:
                pass
    return m


def peak_of(n):
    try:
        d = open(VOICES + r"\%05d.ogg" % n, "rb").read()
    except OSError:
        return None
    if d[:4] != b"RIFF":
        return None
    ds = struct.unpack_from("<I", d, 40)[0]
    body = d[44:44 + (ds & ~1)]
    a = np.frombuffer(body, dtype="<i2")
    if not len(a):
        return None
    return int(np.abs(a.astype(np.int32)).max()), len(a) / 48000.0


def main():
    idx = load_idx()
    rows = []
    for vid, n in idx.items():
        r = peak_of(n)
        if r:
            rows.append((vid, n, r[0], r[1]))
    peaks = np.array([r[2] for r in rows], dtype=np.float64)
    med = float(np.median(peaks))
    print("条目 %d 条，峰值中位数 %d（%.1f dBFS）" % (len(rows), int(med), 20 * np.log10(med / 32768.0)))
    for p in (10, 25, 50, 75, 90):
        v = np.percentile(peaks, p)
        print("  P%-3d peak=%-6d (%.1f dBFS)" % (p, int(v), 20 * np.log10(v / 32768.0)))
    below = [r for r in rows if r[2] < med / 2.0]        # 比中位数低 6dB 以上
    print("\n比中位数低 6dB 以上的：%d 条（%.1f%%）" % (len(below), 100.0 * len(below) / len(rows)))
    below.sort(key=lambda r: r[2])
    print("最轻的 30 条：")
    for vid, n, pk, dur in below[:30]:
        print("  %-10s entry=%-6d peak=%-6d (%5.1f dBFS) dur=%.2fs"
              % (vid, n, pk, 20 * np.log10(pk / 32768.0), dur))


main()
