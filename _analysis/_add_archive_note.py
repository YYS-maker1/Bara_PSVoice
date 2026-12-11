# -*- coding: utf-8 -*-
"""往 成果归档/README.md 加一段"同步状态"说明（归档是 v1.1.3，工作区已到 v1.1.4 + 未发布功能）。"""
import sys

P = r"D:\Cyc Rose\成果归档\README.md"
s = open(P, encoding="utf-8", newline="").read()
if "同步状态" in s:
    print("already noted")
    sys.exit(0)

note = """> **同步状态（2026-12-11）**：本归档是 **v1.1.3** 的完整快照；源仓库已经到 **v1.1.4**
> （序章配音 + 记录号通道四处修复），`backlog-voice` 分支上还有一个**未发布**的
> 「履历（追憶）界面回放」。这几块的说明分别在：
>
> - `05_文档/07_履历回放.md` —— 未发布的新功能（机制 / 规则 / 已知限制）
> - `05_文档/08_发版流程.md` —— 发布文档怎么生成（`mk_release.py`，数字不再手打）
> - `05_文档/notes/` —— 各版本说明 + `history.tsv`（版本沿革）
>
> `03_运行产物/` 里的 DLL 与 `pz.vpk` 要等下次整包重归档才会更新
> （v1.1.4 的语音包是 10,025 条，这里还是 v1.1.3 的 9,292 条那套）。

"""

lines = s.split("\n")
i = next(k for k, l in enumerate(lines) if l.startswith("> 这份归档是"))
j = i
while j + 1 < len(lines) and lines[j + 1].startswith(">"):
    j += 1
lines.insert(j + 1, note.rstrip("\n"))
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("noted after line", j + 1)
