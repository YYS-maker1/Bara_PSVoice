"""_check_op_fill.py — 检查用户填好的 _answer/quiz6/scene6_op.tsv 有没有问题。

以 quiz6/op.html 里内嵌的 DATA 为准（= 页面上看到的那份），检查：
  1) 行数/覆盖：导出的 mapped 行是否齐全，pc_no 是否对得上；
  2) 编号合法性：ps_num 是否都在页面 PS 编号表里（1..305）；
  3) 重复：同一个 PS 编号/语音 ID 是否被两行占用；
  4) 顺序：按 PC 行顺序 ps_num 是否单调递增；缺口是否都能被"原生语音行占用的号"解释；
  5) 内容：pc_text 与 ps_text 归一化后是否相似、说话人是否一致；
  6) 汇总：1..305 里哪些号既没被填、也没被原生行占用。
"""
import io
import json
import os
import re
import sys
import collections
import difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PAGE = os.path.join(ROOT, "_analysis", "quiz6", "op.html")
TSV = os.path.join(ROOT, "_answer", "quiz6", "scene6_op.tsv")
OUT = os.path.join(ROOT, "_analysis", "_op_fill_report.txt")

PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★ \u3000\n\r\t")


def norm(s):
    return "".join(c for c in (s or "").replace("\n", "").replace("\u3000", "").replace(" ", "")
                   if c not in PUNCT)


def main():
    html = io.open(PAGE, encoding="utf-8").read()
    data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
    ps = data["ps"]
    pc = data["pc"]
    pcn = {p["no"]: p for p in pc}
    num = {r["n"]: r for r in ps if r["n"]}
    vid2n = {}
    for r in ps:
        if r["n"] and r["vid"] and r["vid"] not in vid2n:
            vid2n[r["vid"]] = r["n"]

    rows = []
    for line in io.open(TSV, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if not p or p[0] == "chapter":
            continue
        if len(p) < 11:
            rows.append({"bad": True, "raw": p})
            continue
        rows.append({"ch": p[0], "scene": p[1], "pair": p[2], "pc_no": int(p[3]), "pc_text": p[4],
                     "ps_num": p[5].strip(), "ps_rec": p[6], "ps_vid": p[7], "ps_text": p[8],
                     "score": p[9], "spk": p[10]})

    L = []
    A = L.append
    A("检查 %s" % TSV)
    A("页面数据：PS 行 %d（编号 %d 个，最大 %d）｜PC 行 %d｜mapped %d"
      % (len(ps), len(num), max(num), len(pc), sum(1 for p in pc if p["mapped"])))
    A("导出数据行：%d" % len(rows))
    bad = [r for r in rows if r.get("bad")]
    if bad:
        A("!! 有 %d 行列数不对：%s" % (len(bad), bad[:3]))

    # mapped 行是否齐全
    mapped_nos = [p["no"] for p in pc if p["mapped"]]
    got_nos = [r["pc_no"] - 1 for r in rows if not r.get("bad")]
    A("")
    A("== 1) 覆盖")
    A("mapped 行 %d，导出 %d，缺 %d，多 %d"
      % (len(mapped_nos), len(got_nos),
         len(set(mapped_nos) - set(got_nos)), len(set(got_nos) - set(mapped_nos))))
    if set(mapped_nos) - set(got_nos):
        A("   缺的行：%s" % sorted(n + 1 for n in set(mapped_nos) - set(got_nos))[:20])
    if set(got_nos) - set(mapped_nos):
        A("   多的行：%s" % sorted(n + 1 for n in set(got_nos) - set(mapped_nos))[:20])
    order_ok = got_nos == sorted(got_nos)
    A("pc_no 是否递增：%s" % ("是" if order_ok else "否"))

    # 编号合法性
    A("")
    A("== 2) 编号合法性")
    empty = [r for r in rows if not r.get("bad") and not r["ps_num"]]
    A("没填编号的行：%d %s" % (len(empty), [(r["pc_no"], r["pc_text"][:14]) for r in empty][:10]))
    outside = [r for r in rows if r.get("bad") is not True and r["ps_num"] and
               not (r["ps_num"].isdigit() and int(r["ps_num"]) in num)]
    A("编号不在页面表里的行：%d %s" % (len(outside), [(r["pc_no"], r["ps_num"]) for r in outside][:10]))
    # 编号 ↔ 行记录是否自洽（ps_rec/ps_vid/ps_text 是否等于页面里那个编号的内容）
    mism = []
    for r in rows:
        if r.get("bad") or not r["ps_num"] or not r["ps_num"].isdigit():
            continue
        n = int(r["ps_num"])
        if n not in num:
            continue
        t = num[n]
        if str(t["rec"]) != r["ps_rec"] or t["vid"] != r["ps_vid"]:
            mism.append((r["pc_no"], r["ps_num"], (r["ps_rec"], r["ps_vid"]),
                         (t["rec"], t["vid"])))
    A("编号与 rec/vid 对不上的行：%d %s" % (len(mism), mism[:5]))

    # 重复
    A("")
    A("== 3) 重复")
    cn = collections.Counter(r["ps_num"] for r in rows if r.get("bad") is not True and r["ps_num"])
    dupn = {k: v for k, v in cn.items() if v > 1}
    A("同一个编号被多行使用：%d 个 %s" % (len(dupn), sorted(dupn.items())[:10]))
    cv = collections.Counter(r["ps_vid"] for r in rows if not r.get("bad") and r["ps_vid"])
    dupv = {k: v for k, v in cv.items() if v > 1}
    A("同一个语音 ID 被多行使用：%d 个 %s" % (len(dupv), sorted(dupv.items())[:10]))
    if dupn:
        for k in sorted(dupn)[:10]:
            rs = [r for r in rows if r["ps_num"] == k]
            A("   编号 %s（%s）：%s" % (k, rs[0]["ps_vid"],
                                     " / ".join("第%d行 %r" % (r["pc_no"], r["pc_text"][:24]) for r in rs)))

    # 顺序 / 缺口
    A("")
    A("== 4) 顺序与缺口")
    seq = [(r["pc_no"], int(r["ps_num"]), r["ps_vid"]) for r in rows
           if r.get("bad") is not True and r["ps_num"].isdigit()]
    back = []
    for (a, na, va), (b, nb, vb) in zip(seq, seq[1:]):
        if nb < na:
            back.append((a, na, b, nb))
    A("倒退（后一行编号 < 前一行）：%d 处 %s" % (len(back), back[:6]))
    # 原生行占用的号
    nat_nos = {}
    for p in pc:
        if p["state"] == "native" and p.get("nvid") and p["nvid"] in vid2n:
            nat_nos[vid2n[p["nvid"]]] = p["no"]
    A("原生语音行占用的编号：%d 个" % len(nat_nos))
    used = set(n for _, n, _ in seq)
    # 缺口：相邻两行之间跳过的号，看能不能被原生行解释
    unexplained = []
    for (a, na, _), (b, nb, _) in zip(seq, seq[1:]):
        if nb - na <= 1:
            continue
        gap = list(range(na + 1, nb))
        who = [(g, nat_nos.get(g)) for g in gap]
        free = [g for g, pn in who if pn is None]
        if free:
            unexplained.append((a, na, b, nb, free[:6]))
    A("跳号且无法用原生行解释：%d 处 %s" % (len(unexplained), unexplained[:6]))
    # 全局：哪些号既没填也没被原生占用
    unused = sorted(set(num) - used - set(nat_nos))
    A("既没填、也没被原生行占用的编号：%d 个 %s" % (len(unused), unused[:20]))
    # 被两方同时占用＝双声
    both = sorted(used & set(nat_nos))
    A("既填了、又被原生行占用（会双声）：%d 个 %s" % (len(both), both[:20]))
    if both:
        for g in both[:10]:
            A("   编号 %d（%s）：原生行 no=%d，填写行 %s"
              % (g, num[g]["vid"], nat_nos[g],
                 [(r["pc_no"], r["pc_text"][:18]) for r in rows if r["ps_num"] == str(g)]))

    # 内容 / 说话人
    A("")
    A("== 5) 内容与说话人")
    low = []
    spkdiff = []
    for r in rows:
        if r.get("bad") or not r["ps_num"] or not r["ps_num"].isdigit():
            continue
        n = int(r["ps_num"])
        if n not in num:
            continue
        t = num[n]
        a, b = norm(r["pc_text"]), norm(t["text"])
        sim = difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0
        if sim < 0.8:
            low.append((r["pc_no"], round(sim, 3), r["pc_text"][:26], t["text"][:26],
                        r["ps_num"], t["vid"]))
        sa = (r["spk"] or "").strip()
        sb = (t["spk"] or "").strip()
        if sa and sb and sa != sb:
            spkdiff.append((r["pc_no"], r["ps_num"], sa, sb, r["pc_text"][:20], t["text"][:20]))
    A("正文相似度 < 0.8 的行：%d" % len(low))
    for x in low:
        A("   行%d sim=%.2f 填%s(%s)  PC=%r  PS=%r" % (x[0], x[1], x[4], x[5], x[2], x[3]))
    A("说话人不一致的行：%d" % len(spkdiff))
    for x in spkdiff[:15]:
        A("   行%d 编号%s PC=%r PS=%r  PC=%r  PS=%r" % x)

    # 未被 mapped 的行里还漏了语音吗（原生之外）
    A("")
    A("== 6) 其他")
    A("页面里 todo（mapped 且没预填）行数：%d" % sum(1 for p in pc if p["mapped"]))
    filled_now = [r for r in rows if not r.get("bad") and r["ps_num"] and not r["score"]]
    A("导出里没有预填分数（= 手填）的行：%d" % len(filled_now))
    txt = "\n".join(L)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(txt)
    print("报告写到 %s（%d 行）" % (OUT, len(L)))


main()
