# -*- coding: utf-8 -*-
"""往 PROGRESS.md 顶部追加 2026-12-11 的第二段进展（发版脚本参数化）。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "发版脚本参数化（mk_release.py）" in s:
    print("already inserted")
    sys.exit(0)

anchor = "## 0. 本轮"
i = s.index(anchor)
block = """## ★ 2026-12-11（二）：发版脚本参数化 —— 文档里的数字全部算出来

**问题**：`_analysis\\mk_release_114.py` 把 `v1.1.4`、`10,025`、`9,496`、`30,348`、`15,193`、
`11,717` 全写死在模板里，换个版本要改十几处，而且**已经写错过三个数**（见下）。

**新脚本 `_analysis\\mk_release.py`**（旧脚本保留、不再用）：

```
python _analysis\\mk_release.py --version v1.1.5 --date 2026-12-11 \\
       --prev v1.1.4 --notes 发布\\notes\\v1.1.5.md [--dir 发布\\v1.1.5] [--dry-run 目录]
python _analysis\\mk_release.py --version v1.1.4 --check     # 自查 sha256 + 文档数字
```

- 版本号/日期/分支 = 参数；大小与 SHA256 = 发布目录里的文件；
- map 行数与 key 数、idx/recs/recvoice/chara 条数 = 数文件的数据行（跳过 `#`）；
- 语音包条数 = `pz.vtb` 大小 ÷ 12；章节清单 = `recs` 里出现过的章号；
- "比上一版多 N 条" = 直接数上一版发布目录的 `pz.vtb`；
- 版本说明（这一版写了什么 / 沿革那一行 / 安装说明要点 / 已知限制）来自
  `发布\\notes\\<版本>.md`，一节一个 `# 标题`；
- **发布档 ini 自查**：native≠1、voicedir 非空、verbose≠0、recprobe≠0、没有 blplay=1 都会当场喊出来；
- 历史表读 `发布\\history.tsv`（已按 v1.1.4 文档生成，10 行）。

**验证方法 = 用它重放 v1.1.4 再逐行比对**（`_analysis\\发版流程.md` §6 有命令）：
除下面三个数字与有意新增的内容（伪章行、`blplay` 两行、"履历里没声音"排错行）外，
与已发布的 `发布\\v1.1.4\\{VERSION.md,安装说明.md}` **逐字节一致**。

**顺带查出三个手打错的数字**（已发版的不改，下一版自动修正）：

| 项 | 文档写的 | 实际 |
|---|---|---|
| `JPVoice.map` 行数 | 38,631 | **38,632**（旧脚本"行数−1"想跳过注释，但 map 没有注释行） |
| `JPVoice.chara` 条数 | 11,717 | **11,715**（旧脚本把 2 行 `#` 注释也算了） |
| v1.1.3 语音包条数 | 9,496 | **9,292**（口头数字，没跟 `pz.vtb` 对过；所以"多 529 条"实际是"多 733 条"） |

**下一版草稿**：`发布\\notes\\next.md`（履历回放那一版），试算产物在 `_tmp\\rel115\\`
（`--dry-run` 生成，`_tmp` 已加进 .gitignore）。

**注意**：`发布\\` 整个目录在 .gitignore 里，所以 `发布\\notes\\`、`history.tsv` 不入库 ——
已同步一份到 `成果归档\\05_文档\\notes\\`。

**⚠ 工作树的 `cdvaw\\pz.vpk/.vtb` 还是 v1.1.3 的 9,292 条那套**（`pz.vtb` 111,504 B），
发布包里的是 10,025 条（`pz.vtb` 120,300 B）。用 `native=1` 在**工作树**里试玩时，
序章那 529 条新语音会缺；要按发布档行为测，得把发布包的 `pz.vpk/.vtb` 拷进工作树
（或先把 `native=0` 用 `voicedir` 那套）。

---

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("inserted")
