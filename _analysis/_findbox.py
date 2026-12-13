"""_findbox.py — 在截图里找「環境設定」页的小勾选框（14~20 像素见方的小方块）。

做法：把"粉色像素"做成掩码 → 连通域 → 只留外接框在 10..24 像素见方的块。
用法: python _analysis/_findbox.py [_analysis/_game.png]
"""
import sys
from collections import deque

import numpy as np
from PIL import Image

path = sys.argv[1] if len(sys.argv) > 1 else r"_analysis\_game.png"
im = Image.open(path).convert("RGB")
a = np.asarray(im).astype(int)
H, W, _ = a.shape
print("图片 %dx%d" % (W, H))

r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
# 粉色：红高、绿中低、蓝中；不要太宽松
mask = (r > 150) & (g < 150) & (b > 60) & (b < 200) & (r - g > 60)
# 只扫面板左半边（勾选框那一列附近）
mask[:, :280] = False
mask[:, 430:] = False

seen = np.zeros_like(mask, dtype=bool)
out = []
for y in range(H):
    for x in range(280, 430):
        if not mask[y, x] or seen[y, x]:
            continue
        q = deque([(x, y)])
        seen[y, x] = True
        xs, ys = [], []
        while q:
            cx, cy = q.popleft()
            xs.append(cx)
            ys.append(cy)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < W and 0 <= ny < H and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((nx, ny))
        w = max(xs) - min(xs) + 1
        h = max(ys) - min(ys) + 1
        if 10 <= w <= 24 and 10 <= h <= 24 and len(xs) > 80:
            out.append((min(xs), max(xs), min(ys), max(ys), len(xs)))

for (x0, x1, y0, y1, n) in out:
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    print("方块: 截图 x %d..%d y %d..%d  中心(截图)=(%d,%d)  客户区=(%d,%d)  n=%d"
          % (x0, x1, y0, y1, cx, cy, cx - 8, cy - 31, n))
if not out:
    print("没找到 14~24 像素见方的方块")
