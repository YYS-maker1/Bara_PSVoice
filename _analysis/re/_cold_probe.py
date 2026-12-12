# -*- coding: utf-8 -*-
"""看"冷场"场景在 PS 侧到底有没有可填的行（PS 区间里有编号的行数 vs PC 待填行数）。"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306", "0307",
       "0405", "0406", "0407", "0506", "0507", "0607"]
COLD = {"0102": ["PC33 夜 水×日"], "0103": ["PC43 告白 火×日"],
        "0106": ["PC39 夜 日×金", "PC38 夜 金×日"], "0304": ["PC19 お願い 火×水", "PC20 エンディング"],
        "0305": ["PC14 事実 火×木"], "0306": ["PC09 不愉快 憲実監禁中"],
        "0307": ["PC22 初めての… 土×火", "PC25 エンディング 要誰かと、他"],
        "0405": ["PC15 最後の謎 水×木"], "0406": ["PC17 エンディング"],
        "0407": ["PC16 幹彦 岐路以降 土×水"], "0506": ["PC24 無理強い 木×金", "PC26 その後の二人 木×金", "PC27 エンディング"],
        "0507": ["PC17 教えて 木×土", "PC16 教えて 土×木", "PC18 その後"],
        "0607": ["PC18 後日談"]}
print("%-5s %-28s %8s %8s %8s %8s" % ("章", "场景", "PS编号行", "PC待填", "PS空闲号", "填写"))
for ch in CHS:
    if ch not in COLD:
        continue
    h = io.open(os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    ps, pc = d["ps"], d["pc"]
    for s in d["scenes"]:
        if s["title"] not in COLD[ch]:
            continue
        a, b = s.get("ps_at", 0), s.get("ps_end", 0)
        seg = [r for r in ps[a:b] if r.get("n")]
        pa, pb = s.get("pc_at", 0), s.get("pc_end", len(pc))
        todo = [i + 1 for i in range(pa, min(len(pc), pb)) if pc[i]["mapped"]]
        ans = {}
        for line in io.open(os.path.join(AN, "..", "_answer", "quiz6", "scene6_%s.tsv" % ch), encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
                ans[int(c[3])] = int(c[5])
        filled = sum(1 for no in todo if no in ans)
        print("%-5s %-28s %8d %8d %8d %5d/%d"
              % (ch, s["title"][:28], len(seg), len(todo),
                 sum(1 for r in seg if r["n"] not in ans.values()), filled, len(todo)))
