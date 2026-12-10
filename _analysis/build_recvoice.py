#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由问卷答案 + JPVoice.recs 生成 JPVoice.recvoice —— (章, 条号) → 语音 ID。

问卷答案里的 pc_text 就是 PC 剧本原句、ps_vid 是原版语音。把 pc_text 归一化后
到 JPVoice.recs（每章按 spt 顺序编号的整句表）里找，命中就把 (章, 条号) 和语音
配起来 —— 运行时就不用按屏幕碎字猜了。

两版对齐方式（第二版更准，默认用第二版）：

  1. 「文本 → recs 里第一次出现的条号」：同一句在一章出现多次时，全塞给第一条，
     后面的条号永远是空的（0104「やあ、要君」「はい」就是这么丢的）。
  2. **按顺序单调配对**：答案按 pc_no 排序、recs 按条号排序，每一行从上次配到的
     位置往后找第一处同文本的记录。剧本两边都是顺序的，这样重复句各归各位。

用法：python _analysis/build_recvoice.py [答案目录]
      默认读 _answer/scene_<章>.tsv；quiz5 传 _scene5_answer（scene5_<章>.tsv）
"""
import bisect
import glob
import os
import re
import sys
from collections import Counter

ROOT = r"D:\Cyc Rose\Bara_re"
RECS = ROOT + r"\JPVoice.recs"
OUT = ROOT + r"\JPVoice.recvoice"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)")
CUT = re.compile(r"[\u23ce\u21b5]")


def norm(s):
    s = CUT.sub("", s)
    return "".join(c for c in s if c not in DROP)


def load_recs_seq():
    """{章: [(条号, {归一化文本, ...}), ...]}，按条号升序；一条记录可能有多个变体文本。"""
    by = {}
    with open(RECS, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 3:
                continue
            ch, no, txt = int(c[0]), int(c[1]), c[2]
            by.setdefault(ch, {}).setdefault(no, set()).add(txt)
    return {ch: sorted((no, ts) for no, ts in d.items()) for ch, d in by.items()}


def load_recs_first():
    """老的映射：文本 -> recs 里第一次出现的条号。"""
    idx = {}
    with open(RECS, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 3:
                continue
            idx.setdefault((int(c[0]), c[2]), int(c[1]))
    return idx


def load_answers(ansdir):
    pat = re.compile(r"^scene5?_?(\d{4})\.tsv$")
    out = {}
    for f in sorted(glob.glob(os.path.join(ansdir, "*.tsv"))):
        m = pat.match(os.path.basename(f))
        if not m:
            continue
        ch = int(m.group(1))
        lst = out.setdefault(ch, [])
        with open(f, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 9:
                    continue
                pc_text, ps_vid = c[4], c[7]
                if not pc_text or not ps_vid:
                    continue
                lst.append((int(c[3]), norm(pc_text), norm(NAME.sub("", pc_text)), ps_vid))
    for ch in out:
        out[ch].sort()
    return out


def main():
    ansdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_answer")
    seq = load_recs_seq()
    ans = load_answers(ansdir)

    rows = []
    tot = hit = 0
    for ch, lst in ans.items():
        recs = seq.get(ch, [])
        # 文本 -> 该文本在本章出现过的所有条号（升序）
        bytext = {}
        for no, ts in recs:
            for t in ts:
                bytext.setdefault(t, set()).add(no)
        for k in bytext:
            bytext[k] = sorted(bytext[k])
        last = -1                       # 上一行配到的条号
        for pc_no, k1, k2, vid in lst:
            tot += 1
            cands = None
            for k in (k1, k2):
                if k in bytext:
                    cands = bytext[k]
                    break
            if not cands:
                continue
            hit += 1
            # 同一句在本章出现多次 → 取"上一行之后最近的那一处"；
            # 已经在最后面了就取最后一处。这样重复句各归各位，
            # 而不是全塞给第一次出现（0104「やあ、要君」「はい」就是这么丢的）。
            i = bisect.bisect_left(cands, last)
            pick = cands[i] if i < len(cands) else cands[-1]
            rows.append((ch, pick, vid))
            last = pick

    byrec = {}
    for ch, no, vid in rows:
        byrec.setdefault((ch, no), Counter())[vid] += 1
    out = []
    amb = 0
    for (ch, no), cnt in byrec.items():
        vid, n = cnt.most_common(1)[0]
        if len(cnt) > 1:
            amb += 1
        out.append((ch, no, vid, n))
    out.sort()

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# JPVoice.recvoice —— 章<TAB>条号<TAB>语音ID（由 build_recvoice.py 生成）\n")
        for ch, no, vid, n in out:
            f.write("%d\t%d\t%s\n" % (ch, no, vid))
    print("答案里有语音的行 %d，在 recs 里命中 %d（%.1f%%）" % (tot, hit, 100.0 * hit / max(1, tot)))
    print("去重后 (章,条号) → 语音 %d 条（其中 %d 个条号有多个候选，取了最多的）" % (len(out), amb))
    print("写出 %s" % OUT)


if __name__ == "__main__":
    main()
