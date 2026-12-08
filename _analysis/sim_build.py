"""sim_build.py — 用录下来的字形流验证新的「按 x 回落切分」排版算法。"""
import sys, os, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")


def load():
    frames, cur = [], None
    for line in open(LOG, encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 4:
            continue
        if f[1] == "GFRAME":
            cur = []
            frames.append(cur)
        elif f[1] == "G" and cur is not None:
            p = f[3].split(",", 3)
            if len(p) == 4:
                cur.append((int(p[0]), int(p[1]), int(p[2]), p[3]))
    return frames


def build_run(g):
    s = sorted(g, key=lambda t: (t[2], t[1]))
    out, i, n = [], 0, len(s)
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
            out.append("".join(txt))
        i = end
    return out


def build_lines(g):
    """新的：x 回落 > 20 就切成新的一段"""
    out, start, n = [], 0, len(g)
    while start < n:
        end = start + 1
        while end < n:
            dx = g[end][1] - g[end - 1][1]
            if dx < -20:
                break
            if dx < 0 and g[end][3] != g[end - 1][3]:
                break
            end += 1
        out.extend(build_run(list(g[start:end])))
        start = end
    return out


def name_like(s):
    return len(s.encode()) <= 9 and not any(ch in s for ch in "「（『")


def main():
    frames = load()
    bad = good = 0
    for idx, g in enumerate(frames):
        by = collections.defaultdict(list)
        for (L, x, y, c) in g:
            by[L].append((L, x, y, c))
        for L in sorted(by):
            lines = build_lines(by[L])
            # 丢掉开头的"说话人名"行
            i0 = 0
            while len(lines) >= 2 and i0 < len(lines) - 1 and name_like(lines[i0]):
                i0 += 1
            for s in lines[i0:]:
                if len(s) >= 6 and s[0:2] == s[2:4]:
                    bad += 1
                    print("  花 帧%d L%d: %s" % (idx, L, s[:60]))
                else:
                    good += 1
    print("\n新算法：干净 %d / 花 %d" % (good, bad))


main()
