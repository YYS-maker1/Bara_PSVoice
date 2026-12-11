# -*- coding: utf-8 -*-
"""_blrows.py — 从履历截图里量出每个文字行的 y 范围（用来标定 compose 的 a4 → 屏幕 y）。

用法: python _analysis\\_blrows.py <png> [x起点] [x终点] [亮度阈值]
"""
import sys

from PIL import Image

p = sys.argv[1] if len(sys.argv) > 1 else r"D:\Cyc Rose\Bara_re\_analysis\_btn1.png"
x0 = int(sys.argv[2]) if len(sys.argv) > 2 else 60
x1 = int(sys.argv[3]) if len(sys.argv) > 3 else 760
thr = int(sys.argv[4]) if len(sys.argv) > 4 else 150

im = Image.open(p).convert("L")
w, h = im.size
px = im.load()

rows = []
for y in range(h):
    m = 0
    for x in range(x0, min(x1, w), 2):
        v = px[x, y]
        if v > m:
            m = v
    rows.append(m)

runs = []
cur = None
for y, m in enumerate(rows):
    if m >= thr:
        if cur is None:
            cur = [y, y]
        else:
            cur[1] = y
    else:
        if cur is not None:
            runs.append(tuple(cur))
            cur = None
if cur:
    runs.append(tuple(cur))

print("图片 %dx%d，阈值 %d，x∈[%d,%d]" % (w, h, thr, x0, x1))
prev = None
for a, b in runs:
    if b - a < 3:
        continue
    c = (a + b) / 2
    d = "" if prev is None else ("  Δ=%.0f" % (c - prev))
    print("  行 y=%3d..%3d  中心 %.0f%s" % (a, b, c, d))
    prev = c
