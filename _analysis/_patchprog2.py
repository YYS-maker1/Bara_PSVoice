p="PROGRESS.md"
lines=open(p,encoding="utf-8").read().split("\n")
note=[">",
      "> ⚠ **正在进行的大工程：场景对齐 / 台词级配对** —— 详见 **`_analysis/场景对齐_交接.md`**",
      "> （活动写真场景清单、问卷答案 `_answer\\scene_match.tsv`、场景锚定 `scene_anchor_rev.tsv`、",
      "> 卡住的地方、以及要生成的 17 个 HTML 的完整规格）。续接工作先读那一份。"]
idx=next((i for i,l in enumerate(lines[:6]) if l.startswith("> 最后更新")), None)
if idx is None:
    print("没找到更新行，前 3 行:", lines[:3])
else:
    lines[idx+1:idx+1]=note
    open(p,"w",encoding="utf-8",newline="\n").write("\n".join(lines))
    print("已插入，前 6 行:")
    for l in lines[:6]: print("   ", l)
