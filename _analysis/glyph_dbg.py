"""glyph_dbg.py — 逐帧还原：原始字形 -> 排版去重后的行（和 DLL 里 BuildLines 一致），
再和日志里真正记下来的 LINE 对照，看是哪一步把行弄花的。"""
import sys, os, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")


def load():
    frames, lines = [], []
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
            p = ident.split(",", 2)
            if len(p) == 3:
                cur.append((int(p[0]), int(p[1]), p[2]))
        elif kind == "LINE":
            lines.append(ident)
    return frames, lines


def build(g):
    """照 BuildLines 的规则重建（排序 + 3px 带 + 去重影）"""
    s = sorted(g, key=lambda t: (t[1], t[0]))
    out = []
    i = 0
    n = len(s)
    while i < n:
        y0 = s[i][1]
        end = i
        while end < n and (s[end][1] - y0) <= 3:
            end += 1
        band = sorted(s[i:end], key=lambda t: t[0])
        txt = []
        last = None
        lastx = -10000
        for (x, y, c) in band:
            dx = x - lastx
            if last is not None and c == last and -14 <= dx <= 14:
                continue
            txt.append(c)
            last = c
            lastx = x
        if txt:
            out.append(("".join(txt), band))
        i = end
    return out


def main():
    frames, lines = load()
    print("帧 %d，LINE %d 条" % (len(frames), len(lines)))
    sel = [int(x) for x in sys.argv[1:]] or range(len(frames))
    for idx in sel:
        if idx >= len(frames):
            continue
        g = frames[idx]
        if not g:
            continue
        built = build(g)
        print("\n=== 帧 %d  %d 字形  %d 行 ===" % (idx, len(g), len(built)))
        for txt, band in built:
            print("  还原: %s" % txt[:60])
            if len(txt) > 60 or True:
                xs = [(x, y, c) for (x, y, c) in band][:26]
                print("    x,y,字: %s" % " ".join("%d/%d/%s" % t for t in xs))


main()
