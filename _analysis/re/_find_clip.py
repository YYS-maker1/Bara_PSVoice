# -*- coding: utf-8 -*-
"""_find_clip.py — 在一段录音里用**原始波形**互相关定位某个片段，并打印它前后的能量包络。

用法： py _analysis\\re\\_find_clip.py <录音> <片段wav> [前置秒数] [后置秒数]
"""
import io
import os
import subprocess
import sys

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
FF = r"C:\Users\Cecil\AppData\Local\JianyingPro\Apps\11.1.0.14287\ffmpeg.exe"
SR = 16000


def pcm(path):
    r = subprocess.run([FF, "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                        "-f", "s16le", "-acodec", "pcm_s16le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768.0


rec = pcm(sys.argv[1])
clip = pcm(sys.argv[2])
pre = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
post = float(sys.argv[4]) if len(sys.argv) > 4 else 1.5

# 用片段里最"响"的一段做模板（避开静音/补白）
n = len(clip) // 100
if n < 1:
    n = len(clip)
e = np.array([np.abs(clip[i:i + n]).mean() for i in range(0, len(clip) - n, n)])
k = int(np.argmax(e))
tpl = clip[k * n:(k + 1) * n]
# 模板太短就整段用
if len(tpl) < SR // 20:
    tpl = clip
print("模板 %d 样本（片段内偏移 %.2fs）" % (len(tpl), k * n / SR))

a = rec - rec.mean()
b = tpl - tpl.mean()
N = 1 << int(np.ceil(np.log2(len(a) + len(b))))
cc = np.fft.irfft(np.fft.rfft(a, N) * np.fft.rfft(b[::-1], N), N)[len(b) - 1:len(b) - 1 + len(a) - len(b) + 1]
ccl = cc / ((np.linalg.norm(a[:len(cc)]) or 1) * (np.linalg.norm(b) or 1))
picks = np.argsort(ccl)[::-1][:5]
print("最佳匹配（录音时间 → 相关系数）：")
for p in picks:
    print("   %6.2fs   %.3f" % (p / SR, ccl[p]))

best = int(picks[0])
lo = max(0, best - int(pre * SR))
hi = min(len(rec), best + int(post * SR))
seg = rec[lo:hi]
HOP = 160
m = len(seg) // HOP
env = np.sqrt((seg[:m * HOP].reshape(m, HOP) ** 2).mean(axis=1))
print("\n匹配点附近包络（10ms 一格，最响 %.3f）：" % env.max())
for i in range(0, m, 5):
    t = (lo + i * HOP) / SR
    bar = "#" * int(env[i] / max(1e-6, env.max()) * 40)
    mark = "  <<< 片段起点" if abs((lo + i * HOP) - best) < HOP * 3 else ""
    print("  %6.2fs %-40s %s" % (t, bar, mark))
