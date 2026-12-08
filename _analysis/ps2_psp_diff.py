"""ps2_psp_diff.py — 逐条比较 PS2 与 PSP 的同一号语音，输出差异清单。

两版是同一批录音：时长逐样本相同，但 PSP 是 CRI AHX（MPEG Layer II 40kbps），解码后
有一个固定延迟。所以每条都**自己找最佳滞后**（±2000 样本内做 FFT 互相关），再报
"最佳滞后下的波形相关" + "时长差"，不依赖任何先验偏移。

输出 `_dist/ps2_psp_diff.tsv`：
  entry  frames  dur_s  dur_diff_s  best_lag  corr  verdict
  verdict: same(>=0.85) / soft(0.5~0.85) / DIFF(<0.5) / LEN(时长差>10ms) / MISSING
"""
import io
import os
import sys

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = os.path.join(ROOT, "_dist", "ps2_psp_diff.tsv")
MAXLAG = 2000


def load(src, i):
    p = os.path.join(ROOT, "_tmp_pc", src, "%05d.bin" % i)
    if not os.path.exists(p):
        return None
    d = open(p, "rb").read()
    y, r = sf.read(io.BytesIO(d[44:]), dtype="int16", always_2d=False)
    if y.ndim > 1:
        y = y[:, 0]
    return y.astype(np.float64)


def best_lag_corr(a, b, maxlag=MAXLAG):
    a = a - a.mean()
    b = b - b.mean()
    n = len(a) + len(b)
    A = np.fft.rfft(a, n)
    B = np.fft.rfft(b, n)
    c = np.fft.irfft(A * np.conj(B), n)
    lags = np.arange(n)
    lags = np.where(lags > n // 2, lags - n, lags)
    m = np.abs(lags) <= maxlag
    c = c[m]
    lags = lags[m]
    k = int(np.argmax(np.abs(c)))
    den = np.linalg.norm(a) * np.linalg.norm(b)
    return (float(c[k] / den) if den > 1e-9 else 0.0), int(lags[k])


def main():
    rows = []
    n_max = 15204
    for i in range(n_max):
        a = load("ps2", i)
        b = load("psp", i)
        if a is None or b is None:
            rows.append((i, 0, 0.0, 0.0, 0, 0.0, "MISSING"))
            continue
        c, lag = best_lag_corr(a, b)
        dd = (len(b) - len(a)) / 22050.0
        if abs(dd) > 0.010:
            v = "LEN"
        elif c >= 0.85:
            v = "same"
        elif c >= 0.5:
            v = "soft"
        else:
            v = "DIFF"
        rows.append((i, len(b), len(b) / 22050.0, dd, lag, c, v))
        if (i + 1) % 1000 == 0:
            import collections
            cnt = collections.Counter(r[6] for r in rows)
            print("  ...%d/%d %s" % (i + 1, n_max, dict(cnt)), flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("entry\tframes\tdur_s\tdur_diff_s\tbest_lag\tcorr\tverdict\n")
        for r in rows:
            f.write("%d\t%d\t%.3f\t%+.4f\t%+d\t%+.4f\t%s\n" % r)
    import collections
    print("\n写出 %s" % OUT)
    print("  总计 %d 条：%s" % (len(rows), dict(collections.Counter(r[6] for r in rows))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
