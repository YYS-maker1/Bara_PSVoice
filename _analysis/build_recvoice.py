#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由问卷答案 + JPVoice.recs 生成 JPVoice.recvoice —— (章, 条号) → 语音 ID。

问卷答案 `_answer/scene_*.tsv` 里 pc_text 就是 PC 剧本原句、ps_vid 是原版语音。
把 pc_text 归一化后到 JPVoice.recs（每章按 spt 顺序编号的整句表）里找，
命中就把 (章, 条号) 和语音 ID 配起来 —— 运行时就不用按屏幕碎字猜了。

用法：python _analysis/build_recvoice.py
"""

import glob
import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
RECS = ROOT + r"\JPVoice.recs"
OUT = ROOT + r"\JPVoice.recvoice"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)")
# 问卷里的行内换行标记
CUT = re.compile(r"[\u23ce\u21b5]")


def norm(s):
    s = CUT.sub("", s)
    return "".join(c for c in s if c not in DROP)


def load_recs():
    idx = {}
    with open(RECS, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 3:
                continue
            ch, no, txt = int(c[0]), int(c[1]), c[2]
            idx.setdefault((ch, txt), no)
    return idx


def load_recs_all():
    """(章, 归一化文本) -> 该文本在 recs 里出现过的所有条号（升序）。"""
    idx = {}
    with open(RECS, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 3:
                continue
            ch, no, txt = int(c[0]), int(c[1]), c[2]
            idx.setdefault((ch, txt), set()).add(no)
    return {k: sorted(v) for k, v in idx.items()}


def main():
    idx = load_recs_all()
    print("JPVoice.recs 文本键 %d 条（含重复出现的文本）" % len(idx))

    # 可选：答案目录（默认 _answer，quiz5 用 _scene5_answer，文件名 scene5_*.tsv）
    ansdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_answer")
    pat = re.compile(r"^scene5?_?(\d{4})\.tsv$")

    tot = hit = 0
    groups = {}      # (章, key) -> [(pc_no, vid)]
    for f in sorted(glob.glob(os.path.join(ansdir, "*.tsv"))):
        m = pat.match(os.path.basename(f))
        if not m:
            continue
        ch = int(m.group(1))
        with open(f, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 9:
                    continue
                pc_text, ps_vid = c[4], c[7]
                if not pc_text or not ps_vid:
                    continue
                tot += 1
                got = None
                for k in (norm(pc_text), norm(NAME.sub("", pc_text))):
                    if (ch, k) in idx:
                        got = k
                        break
                if got is None:
                    continue
                hit += 1
                groups.setdefault((ch, got), []).append((int(c[3]), ps_vid))

    # 「同一句话在本章出现多次」：答案按 pc_no 排序、recs 那边按条号排序，
    # 数量一样就按顺序一一配对 —— 这样每一处都能拿到自己那条录音，
    # 而不是全都塞给第一次出现的位置（0104「やあ、要君」就是这么丢的）。
    rows = []
    paired = 0
    for (ch, key), lst in groups.items():
        recs_list = idx[(ch, key)]
        lst.sort()
        if len(lst) == len(recs_list) and len(lst) > 1:
            for (pc_no, vid), no in zip(lst, recs_list):
                rows.append((ch, no, vid))
            paired += 1
        else:
            for pc_no, vid in lst:                 # 老行为：塞给第一条
                rows.append((ch, recs_list[0], vid))

    from collections import Counter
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
    print("答案里有语音的行 %d，在 recs 里找到 %d（%.1f%%）" % (tot, hit, 100.0 * hit / max(1, tot)))
    print("按顺序一一配对的分组 %d 个" % paired)
    print("去重后 (章,条号) → 语音 %d 条（其中 %d 个条号有多个候选，取了最多的）" % (len(out), amb))
    print("写出 %s" % OUT)


if __name__ == "__main__":
    main()
