#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B1：验证"用整条记录匹配"是否可行。

做法：把 spt（XOR 0xFF，NUL 分隔的字符串表）解析成"一条记录 = 一个字符串"，
按出现顺序编号（这就是 PC 侧的行号 pc_no 的来源）；
再把日志里 compose 的原文片段去重、拼成整句，去这张表里找。

用法：
    python _analysis/rec_b1_check.py <章号> <日志> [--list N]
"""

import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}\n")


def norm(s):
    return "".join(c for c in s if c not in DROP)


def spt_records(chapter):
    """返回 [(序号, 原文)]。只保留含假名、长度合理的块。"""
    b = bytes(v ^ 0xFF for v in open(os.path.join(ROOT, "spt", chapter + ".spt"), "rb").read())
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
        out.append(s)
    return list(enumerate(out))


def main():
    chapter = sys.argv[1] if len(sys.argv) > 1 else "0405"
    log = sys.argv[2] if len(sys.argv) > 2 else ROOT + r"\_analysis\记录号_VM日志_run3.log"
    recs = spt_records(chapter)
    print("spt\\%s.spt 解析出 %d 条记录" % (chapter, len(recs)))

    idx = {}
    for no, s in recs:
        for k in {norm(s), norm(NAME.sub("", s))}:
            if len(k) >= 2:
                idx.setdefault(k, []).append(no)
    print("索引 key %d 个" % len(idx))

    # 日志里 compose 的原文
    raw = []
    for line in open(log, encoding="utf-8", errors="replace"):
        m = REC.match(line.rstrip("\n"))
        if m and m.group(2) == "CMPTXT":
            raw.append(m.group(4))
    RECENT = 6
    frags = []
    for t in raw:
        n = norm(t)
        if any(norm(p) == n for p in frags[-RECENT:]):
            continue
        frags.append(t)
    body = [t for t in frags if len(norm(t)) >= 5]
    print("日志：CMPTXT %d → 去重 %d（正文 %d）" % (len(raw), len(frags), len(body)))

    hit = used = 0
    i = 0
    while i < len(body):
        got = None
        # 从短到长试：整条记录往往就是 1~3 段拼起来的，
        # 先试短的能避免把下一条记录也吞进来
        for n in (1, 2, 3, 4):
            if i + n > len(body):
                break
            joined = "".join(body[i:i + n])
            for cand in (joined, joined.lstrip("「『"), joined.strip("「」『』")):
                c = idx.get(norm(cand))
                if c:
                    got = (n, c, joined)
                    break
            if got:
                break
        if got:
            n, c, joined = got
            hit += 1
            used += n
            print("  OK  记录#%-5d %-34s%s" % (
                c[0], joined[:34], "" if len(c) == 1 else " (同文%d条: %s)" % (len(c), c[:4])))
            i += n
        else:
            print("  --  %s" % body[i][:44])
            i += 1
    print("\n命中 %d 段（吃掉 %d 片段，共 %d）" % (hit, used, len(body)))


if __name__ == "__main__":
    main()
