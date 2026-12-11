# -*- coding: utf-8 -*-
"""归档 README：把"同步状态"那段更新成 v1.1.5-beta 已发布（预览版）。"""
import re
import sys

P = r"D:\Cyc Rose\成果归档\README.md"
s = open(P, encoding="utf-8", newline="").read()

new_note = """> **同步状态（2026-12-11）**：本归档里 `00_版本` / `03_运行产物` 仍是 **v1.1.3** 的完整快照；
> 源仓库已经到 **v1.1.5-beta**（预览版，见 `发布/`）。
>
> - `发布/Bara_re_语音补丁_v1.1.5-beta.zip` —— 最新发布包（645 MB，含语音包）
> - `发布/release_notes_v1.1.5-beta.md` / `发布/安装说明_v1.1.5-beta.md` / `发布/VERSION_v1.1.5-beta.md`
> - `05_文档/07_履历回放.md` —— v1.1.5-beta 的新功能（履历回放 + ♪ 按钮，机制/实测/限制）
> - `05_文档/08_发版流程.md` + `05_文档/notes/` —— 发布文档怎么生成、各版本说明 + `history.tsv`
>
> 运行产物（`03_运行产物/` 里的 DLL、`pz.vpk`）要等下次整包重归档才会更新到 v1.1.5-beta。

"""

s2 = re.sub(r"> \*\*同步状态（2026-12-11）\*\*：.*?（v1\.1\.4 的语音包是 10,025 条[^\n]*\n\n",
            new_note, s, count=1, flags=re.S)
if s2 == s:
    # 兜底：按标题块替换
    i = s.find("> **同步状态")
    if i >= 0:
        j = s.find("\n\n", i)
        s2 = s[:i] + new_note.rstrip("\n") + s[j:]

open(P, "w", encoding="utf-8", newline="").write(s2)
print("updated:", new_note.split("\n")[0] in open(P, encoding="utf-8").read())
