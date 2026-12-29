# -*- coding: utf-8 -*-
"""Regenerate 05_文档/06_文件清单.md for the v1.4.4 archive."""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ARC = r"D:\Cyc Rose\成果归档"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


dirs = ["00_版本", "01_素材", "02_问卷与答案", "03_运行产物", "04_代码",
        "05_文档", "06_quiz7_观测", "07_quiz10验证", "发布"]
rows = []
total_n = total_s = 0
for d in dirs:
    n = s = 0
    for root, ds, fs in os.walk(os.path.join(ARC, d)):
        for f in fs:
            p = os.path.join(root, f)
            try:
                s += os.path.getsize(p)
                n += 1
            except OSError:
                pass
    rows.append((d, n, s))
    total_n += n
    total_s += s
rp = os.path.join(ARC, "README.md")
total_n += 1
total_s += os.path.getsize(rp)

keys = [
    "00_版本/JPVoice.sha256", "00_版本/VERSION.md", "00_版本/部署与运行.md",
    "03_运行产物/JPVoice.dll", "03_运行产物/JPVoice.ini", "03_运行产物/JPVoice.recvoice",
    "03_运行产物/JPVoice.map", "03_运行产物/JPVoice.idx", "03_运行产物/JPVoice.recs",
    "03_运行产物/JPVoice.chara", "03_运行产物/JPVoice.sha256",
    "03_运行产物/StartJP.exe", "03_运行产物/StartJPNoLocale.exe", "03_运行产物/JPShim.dll",
    "03_运行产物/cdvaw/pz.vpk", "03_运行产物/cdvaw/pz.vtb",
    "03_运行产物/cdvaw/pzflac.vpk", "03_运行产物/cdvaw/pzflac.vtb",
    "03_运行产物/_analysis/bgm_runtime_chapters.tsv",
    "03_运行产物/_analysis/bgm_runtime_entry.tsv",
    "03_运行产物/_analysis/bgm_runtime_inject.tsv",
    "03_运行产物/_analysis/bgm_runtime_linepolicy.tsv",
    "03_运行产物/_analysis/bgm_runtime_override.tsv",
    "03_运行产物/_analysis/bgm_runtime_pc_remap.tsv",
    "03_运行产物/README.md", "04_代码/README.md", "05_文档/06_文件清单.md",
    "02_问卷与答案/quiz10/prefill.tsv",
    "02_问卷与答案/answers10/scene10_0102.tsv",
    "07_quiz10验证/报告_quiz10全量验证.md",
    "07_quiz10验证/install_report.json",
    "07_quiz10验证/报告_quiz10语音与原生策略.md",
    "07_quiz10验证/runs/quiz10_0307_nativefix/verify_10_11.tsv",
    "05_文档/quiz10_native修正验证/README.md",
    "发布/SHA256.txt",
]
out = []
out.append("# 06 文件清单\n")
out.append("归档根目录：`D:\\Cyc Rose\\成果归档`　｜　版本 `v1.4.4` + quiz10 全量版（2026-12-29 同步）\n")
out.append("共 **%d** 个文件，合计 **%.2f GB**（含 `发布/` 下的历史发布包）。\n" % (total_n, total_s / 1e9))
out.append("## 目录汇总\n")
out.append("| 目录 | 文件数 | 大小 |")
out.append("|---|---:|---:|")
for d, n, s in rows:
    if s >= 1024 ** 3:
        sz = "%.2f GB" % (s / 1024 ** 3)
    elif s >= 1024 ** 2:
        sz = "%.2f MB" % (s / 1024 ** 2)
    else:
        sz = "%.1f KB" % (s / 1024)
    out.append("| `%s/` | %d | %s |" % (d, n, sz))
out.append("| `README.md` | 1 | %.1f KB |" % (os.path.getsize(rp) / 1024))
out.append("")
out.append("## 校验文件\n")
out.append("| 文件 | 覆盖 |")
out.append("|---|---|")
out.append("| `00_版本/JPVoice.sha256` / `03_运行产物/JPVoice.sha256` | v1.4.4 运行时文件 + BGM 运行时表 |")
out.append("| `01_素材/BGM/SHA256.txt` | BGM 研究/运行期数据 |")
out.append("| `02_问卷与答案/quiz10.sha256` | `02_问卷与答案/quiz10/` + `answers10/` 全部文件 |")
out.append("| `07_quiz10验证/SHA256.txt` | 482 场验证报告、期望表、脚本与原始运行数据 |")
out.append("| `发布/SHA256.txt` | 发布目录除自身外的全部文件 |")
out.append("")
out.append("## 关键文件（v1.4.4）\n")
out.append("| 文件 | 大小 | SHA256（前 16 位） |")
out.append("|---|---:|---|")
for k in keys:
    p = os.path.join(ARC, k.replace("/", os.sep))
    if not os.path.exists(p):
        out.append("| `%s` | - | 缺失 |" % k)
        continue
    out.append("| `%s` | %.1f KB | `%s` |" % (k, os.path.getsize(p) / 1024, sha(p)[:16]))
out.append("")
out.append("> v1.4.4 的 BGM 事件策略依赖 `_analysis\\bgm_runtime_*.tsv`；它们已随 `03_运行产物` 与")
out.append("> `发布/voice_patch_v1.4.4.zip` 一起归档。\n")

outp = os.path.join(ARC, "05_文档", "06_文件清单.md")
open(outp, "w", encoding="utf-8", newline="\n").write("\n".join(out))
print("wrote", outp, "files", total_n, "GB", total_s / 1e9)
