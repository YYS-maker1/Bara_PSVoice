"""glyph_dbg.py — 逐帧按图层还原本行，定位为什么有的行还是花的。"""
import sys, os, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")


def load():
    frames = []          # [(layer, x, y, ch)]
    lines = []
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
            p = ident.split(",", 3)
            if len(p) == 4:
                cur.append((int(p[0]), int(p[1]), int(p[2]), p[3]))
        elif kind == "LINE":
            lines.append((arg, ident))
    return frames, lines


def build(g):
    s = sorted(g, key=lambda t: (t[2], t[1]))
    out = []
    i, n = 0, len(s)
    while i < n:
        y0 = s[i][2]
        end = i
        while end < n and (s[end][2] - y0) <= 3:
            end += 1
        band = sorted(s[i:end], key=lambda t: t[1])
        txt, last, lastx = [], None, -10000
        for (L, x, y, c) in band:
            dx = x - lastx
            if last is not None and c == last and -14 <= dx <= 14:
                continue
            txt.append(c)
            last, lastx = c, x
        if txt:
            out.append(("".join(txt), band))
        i = end
    return out


def main():
    frames, lines = load()
    print("帧 %d, LINE %d" % (len(frames), len(lines)))
    print("\n--- 日志里记下的 LINE（前 40）---")
    for a, s in lines[:40]:
        print("  L%s  %s" % (a, s[:64]))
    print("\n--- 逐帧还原（层号 / 行）---")
    for idx in range(min(len(frames), 24)):
        g = frames[idx]
        if not g:
            continue
        by = collections.defaultdict(list)
        for (L, x, y, c) in g:
            by[L].append((L, x, y, c))
        print("帧 %2d  %3d 字形 层=%s" % (idx, len(g), sorted(by)))
        for L in sorted(by):
            for txt, band in build(by[L]):
                print("    L%d: %s" % (L, txt[:70]))


main()
