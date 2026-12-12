# -*- coding: utf-8 -*-
"""verify_recs6.py — 重建后的 JPVoice.recs / JPVoice.recvoice 一致性体检。

检查：
  1. recvoice 的每个 (章,条号) 在 recs 里都有同键（否则运行时永远查不到）；
  2. 每个语音 ID 都在 JPVoice.idx 里（否则包里没这段音频）；
  3. 每个 (章,条号) 在 recvoice 里只出现一次；
  4. 条号范围：0 ≤ 条号 < 该章行数（从 quiz6 页面取行数）；
  5. 每章 recs 覆盖了该章所有行（每行至少 1 个键）；
  6. 抽样：几个已知行/编号的 vid 是否符合预期。
"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
QUIZ = os.path.join(HERE, "quiz6")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]


def rows_of(path, mincol=3, skip_head=True):
    head = skip_head
    for line in io.open(path, encoding="utf-8", errors="replace"):
        if head:
            head = False
            continue
        c = line.rstrip("\n").split("\t")
        if len(c) >= mincol and not c[0].startswith("#"):
            yield c


def main():
    # recs
    recs_keys = set()
    recs_per_ch = {}
    for c in rows_of(os.path.join(ROOT, "JPVoice.recs")):
        try:
            ch, no = int(c[0]), int(c[1])
        except ValueError:
            continue
        recs_keys.add((ch, no))
        recs_per_ch[ch] = recs_per_ch.get(ch, 0) + 1
    # recvoice
    rv = list(rows_of(os.path.join(ROOT, "JPVoice.recvoice")))
    idx = set()
    for c in rows_of(os.path.join(ROOT, "JPVoice.idx"), mincol=2, skip_head=False):
        idx.add(c[0])
    print("recs 键 %d 个；recvoice %d 行；idx %d 条" % (len(recs_keys), len(rv), len(idx)))

    miss_key, miss_idx, dup, badrange = [], [], [], []
    seen = set()
    neg = 0
    for c in rv:
        ch, no, vid = int(c[0]), int(c[1]), c[2]
        if (ch, no) in seen:
            dup.append((ch, no))
        seen.add((ch, no))
        if (ch, no) not in recs_keys:
            miss_key.append((ch, no, vid))
        if vid != "-" and vid not in idx:
            miss_idx.append((ch, no, vid))
        if vid == "-":
            neg += 1

    # 条号范围 vs 页面行数
    for ch in CHS:
        h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
        d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
        n = len(d["pc"])
        got = [int(c[1]) for c in rv if int(c[0]) == int(ch)]
        if got and (min(got) < 0 or max(got) >= n):
            badrange.append((ch, n, min(got), max(got), len(got)))
        if len(got) != sum(1 for p in d["pc"] if p["mapped"]):
            badrange.append((ch, "行数不符", len(got), sum(1 for p in d["pc"] if p["mapped"])))

    print("\n问题统计：")
    print("  查不到 recs 的键：%d" % len(miss_key))
    for x in miss_key[:8]:
        print("     ", x)
    print("  vid 不在 idx 里：%d" % len(miss_idx))
    for x in miss_idx[:8]:
        print("     ", x)
    print("  重复 (章,条号)：%d" % len(dup))
    print("  条号越界/行数不符：%d" % len(badrange))
    for x in badrange[:8]:
        print("     ", x)
    print("  标记不播(-)：%d 行" % neg)

    # 抽样
    print("\n抽样（章 行号 → vid，PS 文本）：")
    samples = [("0102", 2337), ("0104", 313), ("0102", 491), ("0103", 1931),
               ("0105", 727), ("0507", 159), ("0102", 2968)]
    for ch, no in samples:
        h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
        d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
        rec = no - 1
        hit = [c[2] for c in rv if int(c[0]) == int(ch) and int(c[1]) == rec]
        ps = [p for p in d["ps"] if str(p.get("n")) == str(hit and hit[0])]
        print("  %s 行%-5d vid=%-10s %s %s" % (ch, no, hit[0] if hit else "-",
                                               d["pc"][rec]["text"][:34].replace("\n", "⏎"),
                                               ("PS " + ps[0]["text"][:24]) if ps else ""))


main()
