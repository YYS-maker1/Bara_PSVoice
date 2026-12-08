"""parse_glyphs.py — 看 JPVoice 转储的原始字形流（glyphs=N）。

输出每帧的字形按 (y,x) 排序后的样子，并给出 x 间距统计，用来判断
"同一行被画了几次、每次偏移多少"。
"""
import sys, os, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")


def load():
    frames = []
    cur = None
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if not line or line[0] == "#":
            continue
        f = line.rstrip("\r\n").split("\t")
        if len(f) < 4:
            continue
        kind, arg, ident = f[1], f[2], f[3]
        if kind == "GFRAME":
            cur = []
            frames.append(cur)
        elif kind == "G" and cur is not None:
            parts = ident.split(",", 2)
            if len(parts) == 3:
                cur.append((int(parts[0]), int(parts[1]), parts[2]))
    return frames


def main():
    frames = load()
    print("帧数 %d" % len(frames))
    want = [int(x) for x in sys.argv[1:]] or list(range(min(6, len(frames))))
    for idx in want:
        if idx >= len(frames):
            continue
        g = frames[idx]
        if not g:
            continue
        ys = collections.Counter(y for _, y, _ in g)
        print("\n=== 帧 %d：%d 个字形，y 分布 %s ===" % (idx, len(g), ys.most_common(6)))
        s = sorted(g, key=lambda t: (t[1], t[0]))
        # 每个 y 带一行
        band = []
        lasty = None
        for x, y, c in s:
            if lasty is None or abs(y - lasty) <= 3:
                band.append((x, y, c))
            else:
                if band:
                    print("  y~%-4d x%s  %s" % (band[0][1], [b[0] for b in band][:14],
                                                "".join(b[2] for b in band)))
                band = [(x, y, c)]
            lasty = y
        if band:
            print("  y~%-4d x%s  %s" % (band[0][1], [b[0] for b in band][:14],
                                        "".join(b[2] for b in band)))
        dx = [s[i + 1][0] - s[i][0] for i in range(len(s) - 1) if s[i + 1][1] == s[i][1]]
        if dx:
            print("  x 间距统计 %s" % collections.Counter(dx).most_common(8))


main()
