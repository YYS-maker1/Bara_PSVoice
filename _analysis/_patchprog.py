import io, re
p="PROGRESS.md"
s=open(p,encoding="utf-8").read()
head = """> 最后更新：2026-12-09。**给下一个对话看的**：先读这一页的「0. 本轮进展」，再按需翻后面的章节。"""
new = """> 最后更新：2026-12-09。**给下一个对话看的**：先读这一页的「0. 本轮进展」，再按需翻后面的章节。
>
> ⚠ **正在进行的大工程：场景对齐 / 台词级配对** —— 详见 **`_analysis/场景对齐_交接.md`**
> （活动写真场景清单、问卷答案 `_answer\\scene_match.tsv`、场景锚定 `scene_anchor_rev.tsv`、
> 已经卡住的地方、以及要生成的 17 个 HTML 的完整规格）。续接工作先读那一份。"""
assert head in s
s = s.replace(head, new, 1)
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("PROGRESS.md 顶部已加指针")
