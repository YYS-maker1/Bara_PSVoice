# -*- coding: utf-8 -*-
"""_audio_cmp.py — 把视频里的声音和语音包/PS2 原始片段做比对（不靠耳朵，靠波形）。

用法：
    py _analysis\\re\\_audio_cmp.py <视频> <候选片段1> [候选片段2 ...]

做法：ffmpeg 统一转成 16k 单声道 16bit PCM，算能量包络（每 10ms 一格），
再用归一化互相关找"这段候选出现在视频的哪个位置"，并报出时长/起点。
"""
import io
import os
import subprocess
import sys
import wave

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
FF = r"C:\Users\Cecil\AppData\Local\JianyingPro\Apps\11.1.0.14287\ffmpeg.exe"
SR = 16000
HOP = int(SR * 0.01)          # 10ms


def pcm(path):
    cmd = [FF, "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
           "-f", "s16le", "-acodec", "pcm_s16le", "-"]
    out = subprocess.run(cmd, capture_output=True)
    if out.returncode != 0 or not out.stdout:
        print("  ! 解码失败 %s: %s" % (os.path.basename(path),
                                       (out.stderr or b"")[:200].decode("utf-8", "replace")))
        return np.zeros(0, dtype=np.float32)
    a = np.frombuffer(out.stdout, dtype="<i2").astype(np.float32) / 32768.0
    return a


def env(a):
    """每 10ms 一个 RMS 能量。"""
    n = len(a) // HOP
    if n <= 0:
        return np.zeros(0, dtype=np.float32)
    r = a[:n * HOP].reshape(n, HOP)
    return np.sqrt((r ** 2).mean(axis=1))


def xcorr(video_env, clip_env):
    """归一化互相关（用 FFT），返回 (最佳 lag, 相似度[-1,1])。"""
    if len(clip_env) < 5 or len(video_env) < len(clip_env):
        return -1, 0.0
    a = video_env - video_env.mean()
    b = clip_env - clip_env.mean()
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    fa = np.fft.rfft(a, n)
    fb = np.fft.rfft(b[::-1], n)
    cc = np.fft.irfft(fa * fb, n)[len(b) - 1:len(b) - 1 + len(a) - len(b) + 1]
    denom = (np.linalg.norm(a[:len(cc)]) * np.linalg.norm(b)) or 1e-9
    cc = cc / denom
    k = int(np.argmax(cc))
    return k, float(cc[k])


def main():
    video = sys.argv[1]
    clips = sys.argv[2:]
    va = pcm(video)
    ve = env(va)
    print("视频：%s  时长 %.2f 秒（包络 %d 格）" % (os.path.basename(video), len(va) / SR, len(ve)))
    # 打印视频里的"有声段"，方便对照点击时刻
    th = max(0.01, float(ve.max()) * 0.08)
    on = ve > th
    segs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            if j - i >= 8:                     # ≥80ms 才算一段
                segs.append((i * 0.01, j * 0.01, float(ve[i:j].max())))
            i = j
        else:
            i += 1
    print("视频里的有声段（秒）：")
    for s, e, m in segs:
        print("   %6.2f – %6.2f  (%.2fs)  峰值 %.3f" % (s, e, e - s, m))
    print()
    for c in clips:
        ca = pcm(c)
        ce = env(ca)
        lag, score = xcorr(ve, ce)
        print("候选 %-28s 时长 %5.2fs  最强匹配 @%6.2fs 相似度 %.3f %s"
              % (os.path.basename(c), len(ca) / SR, lag * 0.01 if lag >= 0 else -1, score,
                 "✓" if score > 0.55 else ""))


main()
