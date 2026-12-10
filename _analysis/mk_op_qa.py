# -*- coding: utf-8 -*-
"""mk_op_qa.py — 生成 `_analysis/quiz_op/QA.md`：序章问卷的体检报告。"""
import collections
import io
import os
import re
import sys
import json

ROOT = r"D:\Cyc Rose\Bara_re"
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import quiz_build as qb
import quiz_full as qf
import quiz5_build as q5
import quiz_op_build as ob
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

A = qb.A
qb.spt_records = q5.spt_records_relaxed
h = open(os.path.join(A, "quiz_op", "op.html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
row = {r["n"]: r for r in d["ps"] if r["n"]}
ids = ob.pc_ids()

lines = []
lines.append("# 序章（オープニング）问卷体检\n")
lines.append("- PC 脚本：`spt/op.spt`（824 个单元：台词/心理 355、旁白 469）")
lines.append("- PSP 脚本：`psp_pairs.tsv` 的 `op` + `op_bg_test`（合并后 811 行，其中 310 行带语音 ID）")
lines.append("- 页面：`_analysis/quiz_op/op.html`；导出 `scene5_op.tsv`\n")

nat = [e for e in d["pc"] if e["state"] == "native"]
pre = []
for e in d["pc"]:
    if not e["mapped"]:
        continue
    v = d["pre"].get(str(e["no"]))
    if v:
        r = row.get(v[0])
        pre.append((e, v[0], r["vid"] if r else "?"))
empty = [e for e in d["pc"] if e["mapped"] and str(e["no"]) not in d["pre"]]
lines.append("## 统计\n")
lines.append("| 类别 | 行数 | 说明 |")
lines.append("|---|---:|---|")
lines.append("| PC 已有语音 | %d | 页面上是绿色、没有输入框；这些**不要**填，填了会双声 |" % len(nat))
lines.append("| 已按 PSP 预填、要核对 | %d | 橙色输入框，编号来自文本完全相同/高度相似的 PSP 行 |" % len(pre))
lines.append("| 完全没有对照 | %d | 空白输入框，PSP 脚本里也没有这句（多是「！！」「んっ！」这种极短行） |" % len(empty))
lines.append("")

lines.append("## 一、预填待核对（%d 行）\n" % len(pre))
lines.append("| 行号 | 说话人 | PSP 编号 | PSP 语音 ID | PC 台词 |")
lines.append("|---:|---|---:|---|---|")
for e, n, vid in pre:
    lines.append("| %d | %s | %d | `%s` | %s |" %
                 (e["no"] + 1, e["spk"] or "-", n, vid,
                  e["text"].replace("\n", "⏎").replace("|", "／")[:60]))
lines.append("")

lines.append("## 二、没有对照、要自己找的（%d 行）\n" % len(empty))
cnt = collections.Counter(e["spk"] or "-" for e in empty)
lines.append("按说话人：" + "、".join("%s %d" % (k, v) for k, v in cnt.most_common()) + "\n")
lines.append("| 行号 | 说话人 | PC 台词 |")
lines.append("|---:|---|---|")
for e in empty:
    lines.append("| %d | %s | %s |" % (e["no"] + 1, e["spk"] or "-",
                                      e["text"].replace("\n", "⏎").replace("|", "／")[:60]))
lines.append("")

gaps = sorted({r["vid"] for r in d["ps"] if r["vid"] and r["vid"] not in ids})
lines.append("## 三、PSP 录过、PC 没录的语音 ID（%d 个）\n" % len(gaps))
lines.append("```\n" + " ".join(gaps) + "\n```\n")
lines.append("这些 ID 在 `JPVoice.idx` 里都有（= `ps2_voices/<条目>.ogg` / `psp_voices/<条目>.wav` 都能取到），")
lines.append("所以按本问卷填完就能直接播。\n")

p = os.path.join(A, "quiz_op", "QA.md")
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("写出", p)
print("native %d / prefill %d / empty %d / gap ids %d" % (len(nat), len(pre), len(empty), len(gaps)))
