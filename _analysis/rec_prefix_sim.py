# -*- coding: utf-8 -*-
"""离线重放 RecProbe —— 用 log 里的 CMPTXT 流复现 DLL 的记录号匹配，
   对比几种"前缀档"方案（固定 16/20/24 / 从 16 到 64 的逐长度前缀）。

用法：
    python _analysis\\rec_prefix_sim.py [日志路径]

判定（与 rec2_check.py 同口径，但用 compose 原文而不是屏幕行）：
    命中 (章,条号) 后，取 recs 里该 (章,条号) 的全部文本；
    拼接文本是其子串（或反过来）→ 对，否则 → 误配。
"""
import sys, os, io, importlib

ROOT = r"D:\Cyc Rose\Bara_re"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
ACCN = 3

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def norm(s):
    return "".join(c for c in s if c not in DROP)


def fnv(b):
    h = 2166136261
    for x in b:
        h ^= x
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def cp_offsets(nb):
    """每个字符边界在字节串里的偏移（UTF-8 判定与 C 的 HashChars 一致）"""
    off = [0]
    i, n = 0, len(nb)
    while i < n:
        b = nb[i]
        adv = 4 if b >= 0xF0 else 3 if b >= 0xE0 else 2 if b >= 0xC0 else 1
        i += adv
        off.append(min(i, n))
    return off


class Recs:
    def __init__(self, path, plens):
        self.plens = plens
        self.idx = {}      # hash -> [(chap, rec, kind, text)]
        self.texts = {}
        self.keys = 0
        self.rows = 0
        for line in open(path, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            c = line.split("\t")
            if len(c) < 3:
                continue
            chap, rec = int(c[0]), int(c[1])
            t = norm(c[2])
            if not t:
                continue
            self.rows += 1
            self.texts.setdefault((chap, rec), set()).add(t)
            nb = t.encode("utf-8")
            self._add(fnv(nb), chap, rec, "F", t)
            off = cp_offsets(nb)
            for L in plens:
                if L < len(off) - 1:
                    self._add(fnv(nb[:off[L]]), chap, rec, "P", t)

    def _add(self, h, chap, rec, kind, t):
        if h:
            self.keys += 1
            self.idx.setdefault(h, []).append((chap, rec, kind, t))


class Voice:
    def __init__(self, path):
        self.v = {}
        if not os.path.exists(path):
            return
        for line in open(path, encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and not c[0].startswith("#") and c[2]:
                self.v[(int(c[0]), int(c[1]))] = c[2]

    def has(self, chap, rec):
        return (chap, rec) in self.v


def lookup(recs, voice, h, prefer, kind):
    cand = recs.idx.get(h)
    if not cand:
        return None
    cand = [x for x in cand if x[2] == kind]
    if not cand:
        return None
    distinct = {(c, r) for c, r, _, _ in cand}
    for c, r, k, t in cand:
        if prefer > 0 and c == prefer and voice.has(c, r):
            return (c, r, k, len(distinct))
    for c, r, k, t in cand:
        if voice.has(c, r):
            return (c, r, k, len(distinct))
    for c, r, k, t in cand:
        if prefer > 0 and c == prefer:
            return (c, r, k, len(distinct))
    c, r, k, t = cand[0]
    return (c, r, k, len(distinct))


def replay(recs, voice, frags, cfg):
    minlen = cfg["minlen"]
    amb = cfg["amb"]
    maxk = cfg["maxk"]
    acc = [""] * ACCN
    accn = 0
    lastchap = 0
    out = []
    events = 0
    for src in frags:
        events += 1
        hit = None
        used = None
        ks = range(ACCN, 0, -1) if cfg["long_first"] else range(1, ACCN + 1)
        for k in ks:
            base = accn - (k - 1)
            if base < 0:
                continue
            buf = "".join([acc[(base + j) % ACCN] for j in range(k - 1)] + [src])
            nb = buf.encode("utf-8")
            r = lookup(recs, voice, fnv(nb), lastchap, "F")
            if r and not (amb and r[3] > 1):
                hit, used = r, buf
                break
            L = len(buf)
            if L < minlen:
                continue
            if L > maxk:
                L = maxk
            off = cp_offsets(nb)
            if L >= len(off) - 1:
                continue            # 片段本身不足 L 个字：没有这个长度的键
            r = lookup(recs, voice, fnv(nb[:off[L]]), lastchap, "P")
            if r and not (amb and r[3] > 1):
                hit, used = r, buf
                break
        if hit:
            chap, rec, kind, nd = hit
            texts = recs.texts.get((chap, rec), set())
            u = norm(used)
            ok = any(u in t or t in u for t in texts)
            out.append(dict(chap=chap, rec=rec, vid=voice.v.get((chap, rec)),
                            kind=kind, nd=nd, buf=u, ok=ok,
                            texts=sorted(texts)[:3]))
            lastchap = chap
        acc[accn % ACCN] = src
        accn += 1
    return out


def run(name, recs, voice, frags, cfg):
    res = replay(recs, voice, frags, cfg)
    ok = sum(1 for r in res if r["ok"])
    bad = len(res) - ok
    print("%-38s %5d %5d %5d %7.1f%% %7.1f%%" % (
        name, len(res), ok, bad, 100.0 * len(res) / len(frags),
        100.0 * ok / max(1, len(res))))
    return res


def main():
    log = os.path.join(ROOT, "_analysis", "记录号_用户正章日志3_20261210.log")
    args = [a for a in sys.argv[1:] if a.endswith(".log")]
    if args:
        log = args[0]
    frags = []
    for line in open(log, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[1] == "CMPTXT" and c[3]:
            frags.append(c[3])
    print("日志 %s" % os.path.basename(log))
    print("CMPTXT 片段 %d\n" % len(frags))
    print("%-38s %5s %5s %5s %8s %8s" % ("方案", "命中", "对", "误", "识别率", "准确率"))

    voice = Voice(os.path.join(ROOT, "JPVoice.recvoice"))
    schemes = [
        ("固定16 现状", [16], dict(minlen=0, amb=False, maxk=16, long_first=False)),
        ("固定16 +两闸", [16], dict(minlen=16, amb=True, maxk=16, long_first=False)),
        ("固定20 +两闸", [20], dict(minlen=16, amb=True, maxk=20, long_first=False)),
        ("固定24 +两闸", [24], dict(minlen=16, amb=True, maxk=24, long_first=False)),
        ("逐长16..40 +两闸", list(range(16, 41)),
         dict(minlen=16, amb=True, maxk=40, long_first=False)),
        ("逐长16..64 +两闸", list(range(16, 65)),
         dict(minlen=16, amb=True, maxk=64, long_first=False)),
        ("逐长16..64 长优先+两闸", list(range(16, 65)),
         dict(minlen=16, amb=True, maxk=64, long_first=True)),
        ("逐长16..64 长优先+唯一", list(range(16, 65)),
         dict(minlen=16, amb=True, maxk=64, long_first=True)),
    ]
    cache = {}
    details = {}
    for name, plens, cfg in schemes:
        key = tuple(plens)
        if key not in cache:
            cache[key] = Recs(os.path.join(ROOT, "JPVoice.recs"), plens)
        res = run(name, cache[key], voice, frags, cfg)
        bad = [r for r in res if not r["ok"]]
        if bad:
            details[name] = bad
        else:
            details[name] = []
    print()
    for name, bad in details.items():
        if not bad:
            print("== %s：误配 0 条 ==" % name)
            continue
        print("== %s：误 %d 条 ==" % (name, len(bad)))
        for r in bad:
            print("  ch%-4d rec%-5d %s %-9s nd=%d buf=%s" % (
                r["chap"], r["rec"], r["kind"], r["vid"] or "-", r["nd"],
                r["buf"][:36]))
            for t in r["texts"]:
                print("        recs:%s" % t[:46])
        print()


if __name__ == "__main__":
    main()
