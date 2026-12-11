# -*- coding: utf-8 -*-
"""mk_quiz5_newlist.py — 把 quiz5 里"旧问卷没有的新增行"整理成一张清单。

对每一行给出：
  · 章 / 页面行号（和问卷页面右上角显示的行号一致）
  · 说话人、台词
  · 当前预填（编号 + 语音 ID + PS 原文）
  · PS 侧同文本的候选（编号 / 语音 / PS 原文），方便直接挑

输出：
  _analysis/quiz5/新增行清单.md   （人看）
  _analysis/quiz5/新增行清单.tsv  （表算/筛选）
"""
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


PUN = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")


def is_pure(s):
    """整句只有标点（「…………」「！！」这种）。"""
    b = "".join(ch for ch in (s or "") if not ch.isspace())
    return bool(b) and all(ch in PUN for ch in b)


def one_line(s, n=44):
    return (s or "").replace("\n", "⏎").replace("|", "／")[:n]


def main():
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    qb.spt_records = q5.spt_records_relaxed

    md = ["# quiz5 新增行清单（旧问卷没有的行）", "",
          "页面行号 = 问卷里左列显示的序号（`行` 那栏，从 1 起）。",
          "预填列有值的是自动补的，需要你确认；空白的就是要你填的。",
          "PS 候选 = 原版同文本的记录（编号/语音/原文），按顺序排。", ""]
    tsv = ["chapter\trow\tspeaker\tkind\ttext\tpre_n\tpre_vid\tpre_ps_text\tcands\tn_cands\tgroup"]
    total = filled = 0
    stat = []
    for ch in CHS:
        p = os.path.join(OUT, "%s.html" % ch)
        if not os.path.exists(p):
            continue
        d = json.loads(re.search(r"const DATA = (\{.*?\});", open(p, encoding="utf-8").read(), re.S).group(1))
        pc, pre = d["pc"], d["pre"]
        byn = {r["n"]: r for r in d["ps"] if r["n"]}
        ps_by_key = {}
        for r in d["ps"]:
            if r.get("n"):
                ps_by_key.setdefault(body(r["text"]), []).append(r)

        units = q5.chapter_units(ch, names)
        old = q5.old_units_of(ch, names)
        amap = q5.align_units(old, units)
        matched_new = set(amap.values())
        rows = []
        for i in range(len(units)):
            if i in matched_new:
                continue
            e = pc[i]
            if e["kind"] not in ("line", "psych"):
                continue
            v = pre.get(str(e["no"]))
            pn = v[0] if v else None
            r = byn.get(pn) or {}
            cands = [c for c in ps_by_key.get(body(e["text"]), [])]
            rows.append((e, pn, r, cands))
        if not rows:
            continue
        nf = sum(1 for _, pn, _, _ in rows if pn)
        total += len(rows)
        filled += nf
        words = [r for r in rows if not is_pure(r[0]["text"])]
        pures = [r for r in rows if is_pure(r[0]["text"])]
        stat.append((ch, len(rows), nf))
        md += ["## %s（新增 %d 行：文字行 %d、纯标点行 %d；已预填 %d）"
               % (ch, len(rows), len(words), len(pures), nf), ""]
        if words:
            md += ["### 文字行（%d 行，已预填 %d）" % (len(words), sum(1 for _, pn, _, _ in words if pn)), "",
                   "| 行 | 说话人 | 台词 | 预填 | 语音 | PS 候选 |", "|---|---|---|---|---|---|"]
            for e, pn, r, cands in words:
                ctxt = "；".join("#%d/%s %s" % (c["n"], c["vid"], one_line(c["text"].replace(c["spk"] or "", ""), 20))
                                for c in cands[:4]) or ""
                md.append("| %d | %s | `%s` | %s | %s | %s |"
                          % (e["no"] + 1, e["spk"] or "", one_line(e["text"]),
                             pn if pn else "**—**", r.get("vid", "") if pn else "",
                             ctxt))
            md.append("")
        if pures:
            md += ["### 纯标点行（%d 行，已预填 %d）" % (len(pures), sum(1 for _, pn, _, _ in pures if pn)), "",
                   "| 行 | 台词 | 预填 | 语音 |", "|---|---|---|---|"]
            for e, pn, r, cands in pures:
                md.append("| %d | `%s` | %s | %s |"
                          % (e["no"] + 1, one_line(e["text"], 16),
                             pn if pn else "**—**", r.get("vid", "") if pn else ""))
            md.append("")
        for e, pn, r, cands in rows:
            tsv.append("\t".join(str(x) for x in [
                ch, e["no"] + 1, e["spk"] or "", e["kind"],
                (e["text"] or "").replace("\n", "⏎").replace("\t", " "),
                pn or "", r.get("vid", "") if pn else "",
                (r.get("text") or "").replace("\n", "⏎").replace("\t", " ") if pn else "",
                " ; ".join("%d/%s" % (c["n"], c["vid"]) for c in cands[:6]),
                len(cands), "pure" if is_pure(e["text"]) else "word"]))
        md.append("")
    md += ["---", "",
           "合计新增 **%d** 行：已预填 **%d**、待填 **%d**。" % (total, filled, total - filled), ""]
    open(os.path.join(OUT, "新增行清单.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md))
    open(os.path.join(OUT, "新增行清单.tsv"), "w", encoding="utf-8", newline="\n").write("\n".join(tsv) + "\n")
    print("新增 %d 行（已预填 %d / 待填 %d）" % (total, filled, total - filled))
    for ch, n, nf in stat:
        print("  %s  %3d 行（预填 %2d）" % (ch, n, nf))
    return 0


if __name__ == "__main__":
    sys.exit(main())
