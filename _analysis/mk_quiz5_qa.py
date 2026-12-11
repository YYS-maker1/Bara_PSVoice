# -*- coding: utf-8 -*-
"""mk_quiz5_qa.py — 给 quiz5（新问卷）出一份核对清单。

重点只有两件事：
  1. **新增行**：旧问卷里根本没有的（纯汉字台词等），逐条列出来 + 现在的预填是什么。
  2. **可疑预填**：预填指向的 PS 台词和 PC 台词文本相似度低的（可能配错）。

输出 _analysis/quiz5/QA.md
"""
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz5_build as q5

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = qb.A
OUT = os.path.join(A, "quiz5")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]


def body(s):
    k = (s or "").find("「")
    return qb.norm(s[k:] if k >= 0 else s)


def main():
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    qb.spt_records = q5.spt_records_relaxed
    lines = ["# 新问卷（quiz5）核对清单", "",
             "旧问卷 `quiz3/`、旧答案 `_answer/scene_*.tsv` **一个字节都没动**。",
             "这份是新编号的一套：旧问卷漏掉的纯汉字台词也进来了，所以行号比旧的多。",
             "预填 = 旧问卷的答案（按文本序列对齐搬到新行号）+ 少量自动补位。", ""]
    t_new = t_newpre = t_bad = 0
    for ch in CHS:
        p = os.path.join(OUT, "%s.html" % ch)
        if not os.path.exists(p):
            continue
        d = json.loads(re.search(r"const DATA = (\{.*?\});", open(p, encoding="utf-8").read(), re.S).group(1))
        pc, pre = d["pc"], d["pre"]
        bynum = {r["n"]: r for r in d["ps"] if r["n"]}
        units = q5.chapter_units(ch, names)        # 新编号
        old = q5.old_units_of(ch, names)           # 旧编号
        amap = q5.align_units(old, units)
        matched_new = set(amap.values())           # amap: 旧下标 -> 新下标
        new_idx = [i for i in range(len(units))
                   if i not in matched_new and units[i]["kind"] in ("line", "psych")]
        rows_new = []
        for i in new_idx:
            e = pc[i]
            v = pre.get(str(e["no"]))
            if v:
                r = bynum.get(v[0]) or {}
                rows_new.append((e, v[0], r.get("vid", ""), (r.get("text") or "").replace("\n", "⏎"), v[1]))
            else:
                rows_new.append((e, None, "", "", 0))
        bad = []
        for e in pc:
            if e["kind"] not in ("line", "psych"):
                continue
            v = pre.get(str(e["no"]))
            if not v:
                continue
            r = bynum.get(v[0]) or {}
            sim = difflib.SequenceMatcher(None, body(e["text"]), body(r.get("text", ""))).ratio()
            if sim < 0.55:
                bad.append((e, v[0], r.get("vid", ""), (r.get("text") or "").replace("\n", "⏎"), sim))
        t_new += len(rows_new)
        t_newpre += sum(1 for x in rows_new if x[1])
        t_bad += len(bad)
        lines += ["## %s" % ch, "",
                  "- PC 行 %d（旧 %d，**新增 %d**）｜预填 %d 条"
                  % (len(pc), len(old), len(rows_new), len(pre)),
                  "- 新增行里已预填 %d、仍需人工看 %d" % (sum(1 for x in rows_new if x[1]), sum(1 for x in rows_new if not x[1])),
                  "- 可疑预填（文本相似度 < 0.55）%d 条" % len(bad), ""]
        if rows_new:
            lines += ["### 新增行（旧问卷没有的）", "",
                      "| 行 | 文本 | 预填编号 | 语音 | PS 文本 |", "|---|---|---|---|---|"]
            for e, n, vid, pstext, score in rows_new:
                lines.append("| %d | `%s` | %s | %s | %s |"
                             % (e["no"] + 1, e["text"].replace("\n", "⏎")[:36],
                                n if n else "—", vid or "", pstext[:36]))
            lines.append("")
        if bad:
            lines += ["### 可疑预填", "",
                      "| 行 | 文本 | 预填编号 | 语音 | PS 文本 | 相似 |", "|---|---|---|---|---|---|"]
            for e, n, vid, pstext, sim in bad[:50]:
                lines.append("| %d | `%s` | %d | %s | %s | %.2f |"
                             % (e["no"] + 1, e["text"].replace("\n", "⏎")[:36], n,
                                vid or "", pstext[:36], sim))
            lines.append("")
    lines += ["---", "",
              "合计：新增行 **%d**（其中已预填 %d），可疑预填 **%d**。"
              % (t_new, t_newpre, t_bad), ""]
    open(os.path.join(OUT, "QA.md"), "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("新增行 %d（已预填 %d）／可疑预填 %d" % (t_new, t_newpre, t_bad))
    print("写出 %s" % os.path.join(OUT, "QA.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
