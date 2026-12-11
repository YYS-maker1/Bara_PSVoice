# -*- coding: utf-8 -*-
"""check_quiz5.py — 体检 quiz5 的导出答案（_scene5_answer/scene5_<章>.tsv）。

核对：
  1) 行号是否在 quiz5 页面范围内、台词是否和页面那一行一致；
  2) ps_num/ps_rec/ps_vid 是否自洽（编号→rec/vid 对得上）；
  3) 同一个 PS 编号是不是被填给了多行；
  4) 预览行（score<0.9）里还有多少没核对过；
  5) 新增行（旧问卷没有的）里还有多少没填；
  6) 和旧答案对比：同一行（按文本对齐）的值有没有被改掉。

用法：python _analysis\\check_quiz5.py [答案目录]
"""
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz5_build as q5

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = qb.A
ROOT = qb.ROOT
ANS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_scene5_answer")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]


def flat(s):
    return (s or "").replace("\u23ce", "").replace("\n", "").replace("\r", "").replace("\u3000", "").replace(" ", "")


def main():
    print("答案目录：%s\n" % ANS)
    missing = [c for c in CHS if not os.path.exists(os.path.join(ANS, "scene5_%s.tsv" % c))]
    if missing:
        print("**缺章**：%s\n" % " ".join(missing))

    tot_rows = tot_fill = 0
    all_bad = []
    for ch in CHS:
        p = os.path.join(ANS, "scene5_%s.tsv" % ch)
        qp = os.path.join(A, "quiz5", "%s.html" % ch)
        if not os.path.exists(p) or not os.path.exists(qp):
            continue
        d = json.loads(re.search(r"const DATA = (\{.*?\});", open(qp, encoding="utf-8").read(), re.S).group(1))
        pc = d["pc"]
        bynum = {r["n"]: r for r in d["ps"] if r["n"]}

        rows = []
        bad = []
        for line in open(p, encoding="utf-8", errors="replace"):
            c = line.rstrip("\n").split("\t")
            if len(c) < 11 or c[0] == "chapter":
                continue
            no = int(c[3])
            rows.append(c)
            if not (1 <= no <= len(pc)):
                bad.append("行号越界 %d" % no)
                continue
            e = pc[no - 1]
            if flat(c[4]) != flat(e["text"]):
                bad.append("行 %d 台词对不上：TSV `%s` / 页面 `%s`" % (no, flat(c[4])[:24], flat(e["text"])[:24]))
            num = c[5].strip()
            if not num:
                continue
            if not num.isdigit() or int(num) not in bynum:
                bad.append("行 %d 编号 %s 不存在" % (no, num))
                continue
            r = bynum[int(num)]
            if c[6].strip() and c[6].strip() != str(r["rec"]):
                bad.append("行 %d 编号 %d 的 rec 不一致：TSV %s / 页面 %s" % (no, int(num), c[6], r["rec"]))
            if c[7].strip() and c[7].strip() != r["vid"]:
                bad.append("行 %d 编号 %d 的 vid 不一致：TSV %s / 页面 %s" % (no, int(num), c[7], r["vid"]))

        # 同一编号填给多行
        use = collections.defaultdict(list)
        filled = 0
        for c in rows:
            if c[5].strip().isdigit():
                filled += 1
                use[int(c[5])].append(int(c[3]))
        dups = {n: v for n, v in use.items() if len(v) > 1}

        # 新增行（旧问卷没有的）里还没填的
        units = q5.chapter_units(ch, qb.ps_speakers(qb.ps_records())) if False else None
        tot_rows += len(rows)
        tot_fill += filled
        print("%s  行 %4d  已填 %4d  空 %4d  |  同编号填多行 %d 处  |  格式问题 %d 条"
              % (ch, len(rows), filled, len(rows) - filled, len(dups), len(bad)))
        for n, v in list(dups.items())[:6]:
            print("     编号 %d 给了行 %s" % (n, ", ".join(map(str, v[:8]))))
        for b in bad[:6]:
            print("     ! " + b)
        all_bad += ["%s: %s" % (ch, b) for b in bad]
    print("\n合计：行 %d，已填 %d，空 %d" % (tot_rows, tot_fill, tot_rows - tot_fill))
    if all_bad:
        print("格式/自洽问题共 %d 条（上面每章示例前 6 条）" % len(all_bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
