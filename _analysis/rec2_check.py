# -*- coding: utf-8 -*-
"""判一次实机日志里"记录号识别"的准确率。

口径（2026-12-10 起，和 DLL 现在的匹配逻辑对齐）：
  · DLL 每次 compose 会把最近的 1~3 段原文拼起来去认记录号，
    所以这里也对每条 REC2 取它之前最近的 1~3 条 CMPTXT 拼成候选；
  · **严格**：候选文本必须是该 (章,条号) 在 recs 里某行文本的**子串**才算对
    （记录里找不到这段文字 = 认错了一条记录）；
  · 顺便再按老口径（拿相邻的屏幕 LINE、双向子串）算一遍，方便和以前的数对比。

用法：
    python _analysis\\rec2_check.py [日志路径]     （不给就用 %TEMP%\\JPVoice.log）
"""
import re, os, sys, bisect

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
KV = re.compile(r"(\w+)=(\S+)")


def norm(s):
    return "".join(c for c in s if c not in DROP)


def load_recs():
    recs = {}
    for line in open(ROOT + r"\JPVoice.recs", encoding="utf-8"):
        if line.startswith("#"):
            continue
        c = line.rstrip("\n").split("\t")
        if len(c) >= 3:
            t = norm(c[2])
            if t:
                recs.setdefault((int(c[0]), int(c[1])), set()).add(t)
    return recs


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("TEMP", "."), "JPVoice.log")
    recs = load_recs()
    ev = []
    for s in open(path, encoding="utf-8", errors="replace"):
        m = REC.match(s.rstrip("\n"))
        if m:
            ev.append((m.group(2), m.group(4)))
    lineidx = [i for i, (k, _) in enumerate(ev) if k == "LINE"]
    cmp_feed = []          # 喂给 DLL 的 compose 流（连续重复只算一次）
    cmp_at = {}            # ev 下标 -> 当时 cmp_feed 的长度
    total_cmp = 0
    for i, (k, rest) in enumerate(ev):
        if k == "CMPTXT":
            total_cmp += 1
            t = rest.strip()
            if not cmp_feed or cmp_feed[-1] != t:
                cmp_feed.append(t)
        cmp_at[i] = len(cmp_feed)

    ok = bad = novid = dup = rec2 = 0
    ok_old = bad_old = 0
    fresh = 0
    prev_hit = None
    badlist = []
    for i, (k, rest) in enumerate(ev):
        if k != "REC2":
            continue
        rec2 += 1
        d = dict(KV.findall(rest))
        chap, rec = int(d.get("chap", 0)), int(d.get("rec", -1))
        vid = d.get("vid", "-")
        if vid == "-":
            novid += 1
        if d.get("dup"):
            dup += 1
        if (chap, rec) != prev_hit:
            fresh += 1
        prev_hit = (chap, rec)
        # 严格判定：之前 1~3 段拼接，必须落在该记录的某行文本里
        pos = cmp_at.get(i, len(cmp_feed))
        exp = recs.get((chap, rec), set())
        good = False
        for kk in (3, 2, 1):
            if pos - kk < 0:
                continue
            buf = norm("".join(cmp_feed[pos - kk:pos]))
            if buf and any(buf in e for e in exp):
                good = True
                break
        if good:
            ok += 1
        else:
            bad += 1
            badlist.append((chap, rec, vid, cmp_feed[max(0, pos - 3):pos],
                            sorted(exp)[:2]))
        # 老口径：相邻屏幕行、双向子串
        li = bisect.bisect_left(lineidx, i)
        neigh = []
        for j in (li - 2, li - 1, li, li + 1):
            if 0 <= j < len(lineidx):
                neigh.append(ev[lineidx[j]][1])
        old = False
        for t in neigh:
            got = norm(t)
            if any(got and (e in got or got in e) for e in exp):
                old = True
                break
        if old:
            ok_old += 1
        else:
            bad_old += 1

    feed_n = len(cmp_feed)
    print("日志 %s" % path)
    print("CMPTXT %d 条（连续重复去重后 %d）· REC2 %d（其中重复 compose %d）· 无语音 %d"
          % (total_cmp, feed_n, rec2, dup, novid))
    print()
    print("严格口径：对 %d / 误 %d  → 准确率 %.1f%%" % (
        ok, bad, 100.0 * ok / max(1, rec2)))
    print("老口径　：对 %d / 误 %d  → 准确率 %.1f%%" % (
        ok_old, bad_old, 100.0 * ok_old / max(1, rec2)))
    print("识别率　：新决策 %d / 去重后片段 %d = %.1f%%（REC2 共 %d 条，含重复 compose %d）" % (
        fresh, feed_n, 100.0 * fresh / max(1, feed_n), rec2, dup))
    if badlist:
        print("\n== 严格口径判为误配的 ==")
        for chap, rec, vid, buf, exp in badlist:
            print("  ch%-4d rec%-5d %-9s 拼接:%s" % (
                chap, rec, vid, " | ".join(x[:14] for x in buf)))
            for e in exp:
                print("       recs:%s" % e[:44])


main()
