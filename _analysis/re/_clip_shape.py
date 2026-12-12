# -*- coding: utf-8 -*-
"""_clip_shape.py — 看一个语音片段的时间结构：几段话、每段多长、中间有没有停顿。

用法： py _analysis\\re\\_clip_shape.py <片段1> [片段2 ...]
"""
import io
import os
import subprocess
import sys

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
FF = r"C:\Users\Cecil\AppData\Local\JianyingPro\Apps\11.1.0.14287\ffmpeg.exe"
SR = 16000
HOP = int(SR * 0.01)


def pcm(path):
    cmd = [FF, "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
           "-f", "s16le", "-acodec", "pcm_s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        print("  ! 解码失败", os.path.basename(path)); return np.zeros(0, np.float32)
    return np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768.0


def segments(a, th_ratio=0.06, min_len=6):
    n = len(a) // HOP
    if n <= 0:
        return []
    e = np.sqrt((a[:n * HOP].reshape(n, HOP) ** 2).mean(axis=1))
    th = max(0.004, float(e.max()) * th_ratio)
    on = e > th
    segs, i = [], 0
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            if j - i >= min_len:
                segs.append((i * 0.01, j * 0.01, float(e[i:j].max())))
            i = j
        else:
            i += 1
    return segs


for p in sys.argv[1:]:
    a = pcm(p)
    segs = segments(a)
    print("%-40s 时长 %5.2fs  有声段 %d 个" % (os.path.basename(p), len(a) / SR, len(segs)))
    for s, e, m in segs:
        print("      %6.2f – %6.2f  (%.2fs) 峰值 %.3f" % (s, e, e - s, m))
