"""_pink.py — 在截图里找"粉色 ♪"（引擎原生音符）的位置，输出客户区坐标。

用法：
    python _pink.py [_game.png]

客户区 = image 坐标 - (0,0)（shot_game.ps1 截的就是客户区，宽高 816x639）。
"""
import sys

from PIL import Image

PNG = sys.argv[1] if len(sys.argv) > 1 else r"D:\Cyc Rose\Bara_re\_analysis\_game.png"
im = Image.open(PNG).convert("RGB")
w, h = im.size
px = im.load()

rows = {}
for y in range(40, h):
    for x in range(30, 220):
        r, g, b = px[x, y]
        if r > 140 and g < 110 and 30 < b < 170:
            lo, hi = rows.get(y, (9999, -1))
            rows[y] = (min(lo, x), max(hi, x))

keys = sorted(rows)
clusters = []
cur = None
for y in keys:
    if cur is None or y > cur[1] + 3:
        if cur:
            clusters.append(cur)
        cur = [y, y, rows[y][0], rows[y][1]]
    else:
        cur[1] = y
        cur[2] = min(cur[2], rows[y][0])
        cur[3] = max(cur[3], rows[y][1])
if cur:
    clusters.append(cur)

print("粉色簇（image = 客户区坐标）:")
for y0, y1, x0, x1 in clusters:
    if y1 - y0 < 4:
        continue
    print("  (%d,%d) .. (%d,%d)  中心 (%d,%d)" %
          (x0, y0, x1, y1, (x0 + x1) // 2, (y0 + y1) // 2))
