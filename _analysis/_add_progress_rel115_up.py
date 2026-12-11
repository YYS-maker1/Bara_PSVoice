# -*- coding: utf-8 -*-
"""PROGRESS.md：记一条 v1.1.5-beta 已上传 GitHub。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "v1.1.5-beta 已上传 GitHub" in s:
    print("already")
    sys.exit(0)

anchor = "## ★ 2026-12-11（四）"
i = s.index(anchor)
block = """## ★ 2026-12-11（五）：v1.1.5-beta 已上传 GitHub（pre-release）

**https://github.com/YYS-maker1/Bara_PSVoice/releases/tag/v1.1.5-beta**

- tag `v1.1.5-beta`（target `main`，远端 commit `011c3e4`），勾了 **pre-release**（Latest 仍是 v1.1.4）
- 标题：`语音补丁 v1.1.5-beta（履历回放 + ♪ 按钮）`；正文 = `发布\\release_notes_v1.1.5-beta.md`
- 附件（哈希已核对，与本地一致）：

| 附件 | 大小 | SHA256 |
|---|---|---|
| `voice_patch_v1.1.5-beta.zip` | 645.2 MB | `e3581f57…8fbce34` |
| `source_v1.1.5-beta.zip` | 11.3 MB | `a83b42de…216cf158` |

顺手把附件命名对齐了历次约定（`voice_patch_vX.zip` / `source_vX.zip`），
所以本地那个 `Bara_re_语音补丁_v1.1.5-beta.zip` 已改名为 `voice_patch_v1.1.5-beta.zip`
（`成果归档\\发布\\` 里的硬链接仍指同一份数据，只是名字还带旧前缀）。

---

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("added")
