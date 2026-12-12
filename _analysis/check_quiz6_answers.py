# -*- coding: utf-8 -*-
"""check_quiz6_answers.py — 体检 _answer\\quiz6\\scene6_*.tsv（新问卷导出的答案）。

检查项：
  1. 格式：表头、章号、列数；
  2. 覆盖：导出的行数 vs 当前页面里"要填"的行数；最大 pc_no vs 页面总行数；
  3. **行号是否对得上当前页面**：每一行的 pc_text 必须等于当前页面同一 pc_no 的正文
     （对不上 = 导出之后页面又重建过，行号移位，答案会挂错行）；
  4. 空值、非数字、PS 编号不存在、同一章里编号重复；
  5. ps_rec / ps_vid 与页面 DATA.ps 是否一致；
  6. 编号流向：倒退、跳号（漏号）各多少处。

用法：
    py _analysis\\check_quiz6_answers.py            # 全部章
    py _analysis\\check_quiz6_answers.py 0102       # 只查一章
"""
import collections
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ANS = os.path.join(ROOT, "_answer", "quiz6")
QUIZ = os.path.join(ROOT, "_analysis", "quiz6")

CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306", "0307",
       "0405", "0406", "0407", "0506", "0507", "0607"]


def load_page(ch):
    h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    return d


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    tot = collections.Counter()
    print("%-5s %6s %6s %6s %6s %6s %6s %6s %6s" %
          ("章", "导出行", "页面待填", "空值", "行号错", "号不存在", "号重复", "倒退", "漏号"))
    problems = []
    for ch in CHS:
        if only and ch != only:
            continue
        p = os.path.join(ANS, "scene6_%s.tsv" % ch)
        if not os.path.exists(p):
            print("%-5s 缺文件 %s" % (ch, p))
            continue
        d = load_page(ch)
        pc, ps = d["pc"], d["ps"]
        psnum = {str(r["n"]): r for r in ps if r.get("n")}
        want = sum(1 for r in pc if r["mapped"])
        rows = []
        head = None
        for i, line in enumerate(io.open(p, encoding="utf-8", errors="replace")):
            cells = line.rstrip("\n").split("\t")
            if i == 0:
                head = cells
                continue
            if len(cells) < 11:
                problems.append("%s 第%d行 列数不足（%d 列）" % (ch, i + 1, len(cells)))
                continue
            rows.append(cells)
        # 1) 表头
        if head[:6] != ["chapter", "scene", "pair", "pc_no", "pc_text", "ps_num"]:
            problems.append("%s 表头异常：%s" % (ch, head[:6]))
        # 2) 覆盖
        maxno = max(int(r[3]) for r in rows) if rows else 0
        # 3) 行号 ↔ 正文
        badrow = 0
        for r in rows:
            no = int(r[3])
            if not (1 <= no <= len(pc)):
                badrow += 1
                continue
            cur = pc[no - 1]["text"].replace("\n", "⏎")
            if r[4] != cur:
                badrow += 1
                if len(problems) < 40:
                    problems.append("%s 行%d 正文对不上\n     导出: %s\n     页面: %s"
                                    % (ch, no, r[4][:60], cur[:60]))
        # 4) 值
        empty = [r for r in rows if not r[5].strip()]
        nonnum = [r for r in rows if r[5].strip() and not r[5].strip().isdigit()]
        missing = [r for r in rows if r[5].strip().isdigit() and r[5].strip() not in psnum]
        nums = [int(r[5]) for r in rows if r[5].strip().isdigit()]
        cnt = collections.Counter(nums)
        dup = {n: c for n, c in cnt.items() if c > 1}
        # 5) rec/vid 一致
        mism = 0
        for r in rows:
            v = r[5].strip()
            if not v.isdigit():
                continue
            q = psnum.get(v)
            if q is None:
                continue
            if str(q.get("rec", "")) != r[6].strip() or (q.get("vid") or "") != r[7].strip():
                mism += 1
        # 6) 流向
        back = sum(1 for a, b in zip(nums, nums[1:]) if b <= a)
        gap = sum(1 for a, b in zip(nums, nums[1:]) if b > a + 1)
        print("%-5s %6d %7d %6d %6d %8d %7d %6d %6d"
              % (ch, len(rows), want, len(empty), badrow, len(missing), len(dup), back, gap))
        for k in ("rows", "want", "empty", "badrow", "missing", "dup", "back", "gap"):
            pass
        tot["rows"] += len(rows); tot["want"] += want; tot["empty"] += len(empty)
        tot["badrow"] += badrow; tot["missing"] += len(missing); tot["dup"] += len(dup)
        tot["back"] += back; tot["gap"] += gap
        if badrow:
            problems.append("%s：有 %d 行的行号/正文和当前页面对不上（导出之后页面重建过？）" % (ch, badrow))
        if mism:
            problems.append("%s：有 %d 行的 ps_rec/ps_vid 和页面 DATA.ps 不一致" % (ch, mism))
        if len(rows) < want:
            problems.append("%s：导出行数 %d < 页面待填 %d（少 %d 行＝没填的空行没导出？）"
                            % (ch, len(rows), want, want - len(rows)))
        if maxno and maxno > len(pc):
            problems.append("%s：最大 pc_no=%d > 页面总行数 %d" % (ch, maxno, len(pc)))
    print("-" * 72)
    print("合计：导出 %d 行 / 页面待填 %d；空值 %d；行号错 %d；编号不存在 %d；编号重复 %d；倒退 %d；漏号 %d"
          % (tot["rows"], tot["want"], tot["empty"], tot["badrow"], tot["missing"],
             tot["dup"], tot["back"], tot["gap"]))
    if problems:
        print("\n=== 问题 ===")
        for x in problems[:60]:
            print("  · " + x)


main()
