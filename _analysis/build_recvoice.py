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


def main():
    idx = load_recs()
    print("JPVoice.recs 索引 %d 条" % len(idx))

    # 可选：答案目录（默认 _answer，quiz5 用 _scene5_answer，文件名 scene5_*.tsv）
    ansdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_answer")
    pat = re.compile(r"^scene5?_?(\d{4})\.tsv$")

    rows = []
    tot = hit = amb = 0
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
                keys = {norm(pc_text), norm(NAME.sub("", pc_text))}
                got = None
                for k in keys:
                    if (ch, k) in idx:
                        got = idx[(ch, k)]
                        break
                if got is None:
                    continue
                hit += 1
                rows.append((ch, got, ps_vid))

    # 同一个 (章,条号) 被配成不同语音 = 冲突，取多数
    from collections import Counter
    byrec = {}
    for ch, no, vid in rows:
        byrec.setdefault((ch, no), Counter())[vid] += 1
    out = []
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
    print("去重后 (章,条号) → 语音 %d 条（其中 %d 个条号有多个候选，取了最多的）" % (len(out), amb))
    print("写出 %s" % OUT)


if __name__ == "__main__":
    main()
