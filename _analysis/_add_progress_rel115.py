# -*- coding: utf-8 -*-
"""PROGRESS.md：记一条 v1.1.5-beta 已打包/待上传。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()
if "v1.1.5-beta 已打包" in s:
    print("already")
    sys.exit(0)

anchor = "## ★ 2026-12-11（二）"
i = s.index(anchor)
block = """## ★ 2026-12-11（三）：v1.1.5-beta 打包完成（预览版，待上传）

用户拍板：履历回放这块"先发一版 Beta"（正文播放逻辑与 v1.1.4 相同，只多了履历相关的东西）。

**发布目录 `发布\\v1.1.5-beta\\`**（11 个运行时文件 + 3 份文档）：

- 与 v1.1.4 相比**只有两个文件变了**：`JPVoice.dll`（`D037F4BC…9980DAE`，551,936 B）和
  `JPVoice.ini`（加了 `blplay=1` / `blbtn=1` / `blopen=0`）。其余 9 个文件的哈希与 v1.1.4 完全一致。
- `cdvaw\\pz.vpk` / `pz.vtb` 用**硬链接**指向 v1.1.4 那套（10,025 条），不占双份空间、内容一致。
- 发布档 ini 自查通过（native=1 / voicedir 空 / verbose=0 / recprobe=0 / blplay=1）。
- `mk_release.py --version v1.1.5-beta --prev v1.1.4 --notes 发布\\notes\\v1.1.5-beta.md --write-history`
  生成 `VERSION.md` / `安装说明.md` / `JPVoice.sha256`，沿革表已追加；`--check` 三项全过。
- 包：`发布\\Bara_re_语音补丁_v1.1.5-beta.zip`（645.2 MB，tar 打包 12.8 s）、
  `发布\\source_v1.1.5-beta.zip`（11.3 MB，源码/文档 449 个条目）。

**注意两处坑**（发布流程里已记）：

1. `tar -a -c -f <绝对路径含中文>` 会失败（PowerShell 5.1 传给 tar 的路径被转码搞坏），
   要 `cd` 进目录用**相对文件名**；`Push-Location` 带中文路径在子 powershell 里同样可能失败。
2. `Add-Type -AssemblyName System.IO.Compression.FileSystem` 在 5.1 里不生效（`ZipFile` 类型找不到），
   所以打包改用 `tar.exe`（bsdtar 3.8.9 自带 zip 支持）。

**下一步（要人来做）**：把 zip 传到 GitHub Release（tag `v1.1.5-beta`，勾 **pre-release**），
正文用 `发布\\release_notes_v1.1.5-beta.md`。仓库本身没有 remote，`gh release create` 要先配 remote。

**归档**：`成果归档\\发布\\` 已放 `release_notes_v1.1.5-beta.md` / `VERSION_v1.1.5-beta.md` /
`安装说明_v1.1.5-beta.md` / 发布包（硬链接，不占双份）；`05_文档\\notes\\` 同步了版本说明与 `history.tsv`；
归档 README 的"同步状态"已改成 v1.1.5-beta。

---

"""
s = s[:i] + block + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s)
print("added")
