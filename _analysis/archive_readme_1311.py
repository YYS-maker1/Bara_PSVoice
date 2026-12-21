# -*- coding: utf-8 -*-
"""Update D:\\Cyc Rose\\成果归档\\README.md for v1.3.11."""
import re

p = r"D:\Cyc Rose\成果归档\README.md"
s = open(p, encoding="utf-8").read()

header = """# 成果归档：薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植

> 归档版本 **v1.3.11**（2026-12-21 同步）｜ 源仓库 `D:\\Cyc Rose\\Bara_re`，分支 `master`，tag `v1.3.11`
> 这份归档是**自包含**的：素材、问卷、答案、映射表、运行时文件、源码、文档全部在里面，
> 拿到它 + 一份正版游戏，就能复现或继续这项工程。
>
> **同步状态（2026-12-21）**：
>
> - `00_版本/`、`03_运行产物/`：**v1.3.11**（`JPVoice.dll` SHA256 `7758550A…DC3DE03`；`JPVoice.recvoice` `22726C50…0C06125`）
> - `03_运行产物/cdvaw/pz.vpk`：v1.3.11 语音包（673.0 MB / 10,083 条，Ogg）
> - `03_运行产物/cdvaw/pzflac.vpk`：v1.3.11 无损语音包（1.1 GB / 9,553 条，FLAC）
> - `04_代码/`：`_jp` 17 个源文件 + `_analysis` 520 个顶层脚本 + `re/` 231 个脚本
> - `05_文档/`：文档已更新到源仓库最新；`进展记录/` 44 篇最新技术记录，`notes/` 含 v1.3.11 说明
> - `02_问卷与答案/quiz9/`：全量 17 页（16 组活动写真 482 场景 + 序章），已同步当前 HTML/prefill；
>   `answers9/` 含当前全部答案导出（含 checks/）
> - `发布/`：补齐到 v1.3.11 的全量发布包、源码包、locale 补丁、各版本说明与 `history.tsv`；含 v1.3.10 / v1.3.11
> - `发布/save_all_unlocked.zip`：含「月村手记」的更完整全开存档

"""
m = re.search(r"\n---\n", s)
assert m
s = header + s[m.start() + 1:]

new_result = """**结果（v1.3.11）**：16 章 + 序章全部接上；
`JPVoice.map` 38,632 行、`JPVoice.recs` 61,909 行、`JPVoice.recvoice` 19,045 条；
语音包 Ogg 10,083 条 / FLAC 9,553 条。
运行时默认 `native=0` + `oggplay=1` + `flacplay=1`；自动翻页等待只对补丁语音行跟随「自動送り速度」5 档
（`JPVoice.ini` 的 `speedwait1..5` 当前 500/400/350/300/200 ms），原生行保持引擎原样；
补丁语音放完后的等待按实际 48 kHz 采样率计算，不再多等一倍；原生语音切补丁语音时通过
`stopnative=1` 的 DS 缓冲跟踪先停掉上一条原生语音，不叠音。

问卷侧 quiz9 全量 17 页（活动写真 482 场景 + 序章）：PC 行 64,685（按段计数，跨段重复各算一行）= 原生 10,612 / 要填 23,256；PS 27,674 行；预填 23,256 行（10,720 填 / 12,536 空）；`answers9/` 已同步当前全部答案导出；「X陵辱X使用」61 个场景默认空白、不加语音。
"""
s = re.sub(r"\*\*结果（v1\.3\.\d+）\*\*：.*?(?=\n\n---)", lambda m: new_result.rstrip("\n"), s, flags=re.S)

old_bullet = """    - 播放（v1.3.9 默认 `native=0` + `oggplay=1`）：DLL 自己从 `cdvaw\\pz.vpk` 的条目直接解 48 kHz Ogg，
      用 waveOut 播放；`native=1` 时可回退到引擎原生通道"""
new_bullet = """    - 播放（v1.3.11 默认 `native=0` + `oggplay=1` + `flacplay=1`）：DLL 自己用 waveOut 播放；
      优先解 `cdvaw\\pzflac.vpk` 的 FLAC，缺失/失败自动回退到 `cdvaw\\pz.vpk` 的 48 kHz Ogg；
      `native=1` 时可回退到引擎原生通道"""
if old_bullet in s:
    s = s.replace(old_bullet, new_bullet)

s = s.replace("v1.3.9", "v1.3.11")
s = s.replace("├── cdvaw/pz.vpk + pz.vtb    v1.3.11 语音包（672.9 MB）",
              "├── cdvaw/pz.vpk + pz.vtb    v1.3.11 Ogg 语音包（673.0 MB / 10,083 条）\n"
              "│   ├── cdvaw/pzflac.vpk + pzflac.vtb  v1.3.11 无损 FLAC 语音包（1.1 GB / 9,553 条）")
s = s.replace("> → 从 `cdvaw\\pz.vpk` 取出 48k Ogg\n",
              "> → 优先从 `cdvaw\\pzflac.vpk` 取出无损 FLAC，缺失时回退 `cdvaw\\pz.vpk` 的 48k Ogg\n")
s = s.replace("`cdvaw\\pz.vpk` 是从原版语音转出的**运行时格式**",
              "`cdvaw\\pz.vpk` / `cdvaw\\pzflac.vpk` 是从原版语音转出的**运行时格式**")
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("updated", p, len(s))
