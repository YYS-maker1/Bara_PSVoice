# -*- coding: utf-8 -*-
"""看几条 pz 条目的 WAV 头：data 长度 vs 实际解码长度（data 决定 autowait 的等待）。"""
import io
import struct
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
FF = r"C:\Users\Cecil\AppData\Local\JianyingPro\Apps\11.1.0.14287\ffmpeg.exe"

for f in sys.argv[1:]:
    b = open(f, "rb").read(64)
    riff = struct.unpack_from("<I", b, 4)[0]
    rate = struct.unpack_from("<I", b, 24)[0]
    dsz = struct.unpack_from("<I", b, 40)[0]
    # 实际长度：用 wav 文件大小估（这是拆出来的整条 wav，含解码后的全部样本）
    import os
    real = (os.path.getsize(f) - 44) / 2.0 / rate
    print("%-26s data=%-8d (%.2fs)   实际解码=%.2fs   data/实际=%.2f"
          % (f.split("\\")[-1], dsz, dsz / 2.0 / rate, real, (dsz / 2.0 / rate) / max(real, 1e-9)))
