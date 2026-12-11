#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 JPVoice.recs —— 每章"剧本第几条 = 什么文本"的表。

spt（XOR 0xFF）是 NUL 分隔的字符串表，一条记录一个字符串；
`_answer/scene_*.tsv` 的 pc_no 就是这个顺序上的行号。
表里每行：章<TAB>序号<TAB>归一化后的文本（去空白/…/破折号）。

用途：运行时不靠屏幕上的碎字，而是把 compose 的原文拼成整句后在这张表里查，
      命中就得到"第几条"，再按 (章, 条号) 取语音。

用法：python _analysis/build_recs.py [输出路径]
"""

import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
OUT = ROOT + r"\JPVoice.recs"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}\n")
CHAPTERS = ["0102", "0103", "0104", "0105", "0106", "0107", "0109",
            "0304", "0305", "0306", "0307",
            "0405", "0406", "0407",
            "0506", "0507", "0607"]


def norm(s):
    return "".join(c for c in s if c not in DROP)


def spt_records(path):
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out = []
    for raw in b.split(b"\x00"):
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        if "\ufffd" in s or not re.search(r"[\u3041-\u309f\u30a0-\u30ff]", s):
            continue
        s = s.replace("\r\n", "\n")
        s = re.sub(r"^[\x20-\x7e\uFF61-\uFF9F]+", "", s).lstrip("\n")
        if not s.strip():
            continue
        # 一个块出多个"可匹配的键"：整块、去掉首行(常是名字/垃圾)、从第一个「起
        variants = []
        for cand in (s, NAME.sub("", s)):
            k = norm(cand)
            if len(k) >= 2 and k not in variants:
                variants.append(k)
        lines = s.split("\n")
        if len(lines) >= 2:
            k2 = norm("\n".join(lines[1:]))
            if len(k2) >= 2 and k2 not in variants:
                variants.append(k2)
        q = s.find("「")
        if q > 0:
            k3 = norm(s[q:])
            if len(k3) >= 2 and k3 not in variants:
                variants.append(k3)
        out.append(variants)
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    total = 0
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# JPVoice.recs —— 章<TAB>条号<TAB>归一化文本（由 _analysis/build_recs.py 生成）\n")
        # 序章/回想这些"非章节脚本"也要收进来（用 1000+ 当伪章号），
        # 否则开场白那段一行都认不出来
        for ch, pseudo in [(c, int(c)) for c in CHAPTERS] + \
                          [("op", 1000), ("ROSE_backscript", 1001)]:
            p = os.path.join(ROOT, "spt", ch + ".spt")
            if not os.path.exists(p):
                continue
            recs = spt_records(p)
            for i, ks in enumerate(recs):
                for k in ks:
                    f.write("%d\t%d\t%s\n" % (pseudo, i, k))
            total += len(recs)
            print("  %s  %d 条" % (ch, len(recs)))
    print("共 %d 条 → %s（%.1f MB）" % (total, out, os.path.getsize(out) / 1048576))


if __name__ == "__main__":
    main()
