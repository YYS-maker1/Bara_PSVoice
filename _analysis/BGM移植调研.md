# PSP BGM 移植调研

- 分支：`feature/psp-bgm`（从 `master` `5478986` 开出；该点是 v1.3.11 之后、quiz9 追加 4 句语音的提交）
- 范围：只做调研与静态分析，本报告不修改游戏发布文件
- 结论时间：本轮

## 0. 先说结论

1. **PC 版并不是“少 BGM 文件”。**
   - `spt\bgmlist.xtx` 有 30 首标题；
   - `wgq\01.wgq` ～ `wgq\30.wgq` 有 30 个真实 BGM；
   - 但 `nya\listenbgmlist.xtx` 只列了 19 首，PC 剧情脚本也只调用了 1～19。
   - 所以 20～30 是“文件已经在 PC 里、但剧情和音盘选择没用/没列”的 11 首，不是要先从 PSP 补进来的缺失文件。

2. **PSP 的 30 首 BGM 与 PC 的 30 首是一一对应的。**
   - AFS02 中 30 个大条目按条目号排序后对应曲目 1～30；
   - PSP ADX 的**单次 loop 长度**与 PC `wgq` 长度几乎逐帧一致（PC 少 9～10 帧，Ogg granule 的差异）；
   - vgmstream 解出来的 PSP WAV 约是 PC 的两倍长，是因为 vgmstream 默认输出了两遍 loop，而不是 PSP 多了一首两倍长的曲子。
   - 映射和 loop 长度见 `_analysis/psp_bgm_map.tsv`。

3. **PC 剧情的 BGM 已经从台本里完整提取出来。**
   - 命令是 `0x66660007 / 0x33330007`，实际参数在命令后面的 args 区；
   - 静态扫描共 1024 条：734 条正常播放 + 290 条 stop，曲目只出现 1～19；
   - 20～30 在 PC 剧情中的调用次数是 **0**；
   - 目前生成了 `_analysis/pc_bgm_events.tsv`（1001 条带后续台词锚点）和 `_analysis/pc_bgm_ps2_matches.tsv`（其中能和 PS2 记录对上的 402 条）。

4. **PS2/PSP `.vmc` 的 BGM 命令还没定位。**
   - 现有 `.vmc` 解码已经能还原文本/语音记录，但 15 个 opcode 里没有直接对应 1～30 音轨号的参数；
   - 从 `op11`、`op16` 等候选里没有找到可靠的 BGM 号；
   - 因此“PS 台本 → BGM 播放信息”这一条目前**只完成了一半**：能确认引擎有 `CAdxCtrl::PlayBGM`，但命令/场景表的入口还没找到。
   - 下一步可以走 PS2 ELF 里 `CAdxCtrl::PlayBGM` 的调用链，或在 PS2/PSP 运行时抓 BGM 调用。

5. **现有 PC 日志里没有 BGM 信息。**
   - 之前日志只有 `LINE` / `VMIP` / `VMSTATE` / 语音事件；
   - `probe=1` 能抓到 BGM 的 DirectSound 调用栈，但没有 BGM 曲目号；
   - 要记录 BGM，需要在 JPVoice 里新增 BGM 钩子（或在外部运行时追踪）。

6. **“无损”需要先定义。**
   - PC `wgq` 是 Ogg（约 123 kbps）；
   - PSP ADX 约 397 kbps、44.1 kHz；
   - PS2 ADX 是 48 kHz，loop 时间与 PC/PSP 一致（例如曲目 20：PS2 6,830,824 帧 @48k = 142.309 s；PSP 6,275,820 帧 @44.1k = 142.309 s；PC 6,275,810 样本）；
   - 游戏内这三种来源都是有损压缩，没有真正的无损母带。若说“无损”，实际能做的只能是“把解码后的 PCM 用 FLAC 封装，不再二次有损压缩”；若要真正的无损源，需要另外的母带/CD 抓轨。

## 1. PC 侧：BGM 文件、列表和剧情用量

### 1.1 文件与列表

| 文件 | 数量 | 说明 |
|---|---:|---|
| `spt\bgmlist.xtx` | 30 | 曲目 01～30 的标题 |
| `wgq\NN.wgq` | 30 | 每首 64 字节头 + Ogg Vorbis |
| `nya\listenbgmlist.xtx` | 19 | 音盘选择实际列出的条目 |
| PC 剧情脚本使用 | 19 | 只使用 1～19 |
| PSP `bgmlist.txt` | 30 | 标题与 PC 一致 |

`listenbgmlist.xtx` 格式是：

```text
标题,曲目号,分钟,秒,@,@,@,@
```

它只列 19 首，是 PC 音盘选择和 PC 剧情只使用前 19 首的直接原因。`spt\bgmlist.xtx` 本身已经有 20～30 的标题，所以 20～30 的标题不需要从 PSP 补。

### 1.2 PC 剧情 BGM 命令

`.spt` 指令的基本结构：

```text
[指令长度(含本字)][opcode][subopcode][参数个数][参数1][参数2]...
```

BGM 命令：

```text
opcode    = 0x66660007
subopcode = 0x33330007
argc      = [IP+3]
args      = [IP+4 .. IP+3+argc]
```

实际语义（从 `Bara_re.exe` 反推）：

- `args[0]` 是曲目号，`1..19` 为正常曲目；
- `0xFFFFFFFF` 是 stop；
- `0xFFFFFFFE` 是特殊分支（疑似音量/淡出相关，未最终确认）；
- 有第二参数时，`args[1]` 是淡入淡出/附加参数（PC 剧情里大多为 0）。

找到的处理链：

| 地址 | 作用 |
|---|---|
| RVA `0x32475`（VA `0x432475`） | 脚本命令 `0x33330007` 的分发分支 |
| RVA `0x30EE0`（VA `0x430EE0`） | BGM 参数处理，最终调用 CGame 的虚函数 |
| `Bara_re.exe` 虚表 `0x59044c` | `CWaveMusic` |
| `CWaveMusic + 0xc` = `0x521780` | BGM play/stop |
| `CWaveMusic + 0x8` = `0x521560` | BGM 加载器，尝试 `wgq\%s.mml` 再尝试 `wgq\%s.wgq` |
| CGame `+0x2d8` | 2 个 `CWaveMusic*` 的数组 |

`0x521780` 里可以直接看到：

- `arg1 == 0`：停止，清 `+0xf4`、`+0x11c`；
- `arg1 != 0`：把 `arg1` 写入 `+0x100`，把可选淡入参数写入 `+0x110`，然后触发音频。

### 1.3 PC 剧情用量

静态扫描结果（1024 条 BGM 命令，含 stop）：

| 曲目 | 次数 |
|---|---:|
| 1 | 1 |
| 2 | 26 |
| 3 | 19 |
| 4 | 48 |
| 5 | 38 |
| 6 | 55 |
| 7 | 48 |
| 8 | 14 |
| 9 | 206 |
| 10 | 120 |
| 11 | 92 |
| 12 | 2 |
| 13 | 1 |
| 14 | 2 |
| 15 | 1 |
| 16 | 1 |
| 17 | 32 |
| 18 | 21 |
| 19 | 7 |
| stop(-1) | 290 |

**20～30：0 次。**

已导出的表：

- `_analysis/pc_bgm_events.tsv`：`chapter, IP, track, fade, argc, next_msg_idx, next_text`
- `_analysis/pc_bgm_ps2_matches.tsv`：能按文本对上 PS2 记录的子集
- `_analysis/pc_bgm_anchors2.tsv`：原始锚点（含匹配列表，供继续研究）

## 2. PSP/PS2 侧：BGM 文件与脚本现状

### 2.1 PSP 的 30 个 BGM

`_analysis/psp/afs02.afs` 里大于 5 MB 的 30 个条目，按条目号排序后正好对应曲目 1～30：

| 曲目 | 条目 | PSP ADX loop 帧 | PC wgq 帧 | 说明 |
|---:|---|---:|---:|---|
| 1 | 00000 | 6,024,208 | 6,024,199 | 薔薇ノ木ニ薔薇ノ花咲ク |
| 2 | 00001 | 5,773,957 | 5,773,948 | 花 |
| … | … | … | … | 中间略 |
| 19 | 00194 | 5,248,590 | 5,248,580 | 時は流れて |
| 20 | 00236 | 6,275,820 | 6,275,810 | 邂逅（ＬｏｎｇＶｅｒ．） |
| 21 | 00305 | 3,386,734 | 3,386,725 | 昼寝 |
| 22 | 00313 | 2,599,511 | 2,599,501 | 拗ね犬のテエマ |
| 23 | 00350 | 3,342,321 | 3,342,311 | 自鳴琴 |
| 24 | 00379 | 5,026,951 | 5,026,941 | おもいわずらい |
| 25 | 00407 | 3,504,924 | 3,504,915 | 疲れたね |
| 26 | 00412 | 3,851,420 | 3,851,410 | 夜想 |
| 27 | 00551 | 2,713,531 | 2,713,522 | もつれた糸 |
| 28 | 00616 | 2,404,489 | 2,404,479 | 大丈夫 |
| 29 | 00637 | 5,723,813 | 5,723,803 | 永遠に |
| 30 | 00644 | 6,948,815 | 6,948,806 | ふれるからめる |

验证方法：把 PC `wgq` 去掉 64 字节头后用 vgmstream 解码，与 PSP ADX 用平均 chroma 指纹比较，30 首全部一一对应；上面的帧数差 9～10 帧是 Ogg 与 ADX 边界/解码尾部的差异。

完整表在 `_analysis/psp_bgm_map.tsv`。

**重要**：`_analysis/psp_voices/*.wav` 是 vgmstream 默认输出，默认播放了两遍 loop。例如曲目 20 的 PSP ADX：

- 单次 loop：2:22.309（6,275,820 帧 @44.1k）
- 默认 WAV：4:54.618（12,992,640 帧，约两遍）

所以如果以后把 PSP BGM 接到 PC，必须按 **单次 loop** 使用（或设置 loop 点），不能直接把两遍 WAV 当成一首曲子。

### 2.2 PS2 的对应关系

PS2 AFS02 同样有 30 个立体声 BGM。以曲目 20（条目 236）为例：

- PS2 ADX：48 kHz，6,830,824 帧 = 142.309 s
- PSP ADX：44.1 kHz，6,275,820 帧 = 142.309 s
- PC `wgq\20.wgq`：6,275,810 帧 @44.1 kHz = 142.309 s

三边 loop 时间一致，只是 PS2 是 48 kHz。若目标是最高音质，PS2 48 kHz ADX 比 PSP 44.1 kHz 更适合做素材；但二者都还是有损 ADX。

### 2.3 PS2/PSP `.vmc` 的 BGM 命令

现有 `.vmc` 解码器能精确解析 15 个 opcode：

```text
0,1,2,4,6,7,8,9,10,17,19  -> 0 参数
3,12,13,14,15              -> 1 参数
11,16                      -> 2 参数
18,20                      -> 3 参数
```

- `op18` / `op20` 是台词记录的起止；
- `op3` 是池指针/字面量；
- 目前没有发现“曲目号 1～30”的 BGM 命令参数。

初步检查过：

- `op11(3,0)`：出现很多，不是曲目号；
- `op16(3,0/6/25/26/...)`：看起来像场景/效果类，不像完整 BGM 号；
- `op3` 常量 1～30：大多是坐标、窗口宽度、变量值等，不能直接当曲目号。

PS2 ELF 里确实有 BGM 相关字符串，可作为下一步的入口：

```text
CAdxCtrl::PlayBGM() not found [%s]
CAdxCtrl::PlayVoice() not found [%s]
%02d.adx
bgmlist.txt
bgm_cur1 / bgm_cur2 / bgm_cur01
Bgmmenu.cpp
```

这说明 PS2 引擎有 `CAdxCtrl::PlayBGM`，但该函数是被脚本命令、场景表还是背景加载器调用，还没有定位。**从 PS 台本提取 BGM 目前不能直接完成**，需要继续反 PS2 ELF 或做 PS2/PSP 运行时追踪。

## 3. 现有 PC 日志有没有 BGM

没有曲目号/曲名信息。

- 原有 `JPVoice.log` 的 `LINE` / `VMIP` / `VMSTATE` / `AV-*` / `REC2` 都只围绕文本和语音；
- `probe=1` 时能抓到 DirectSound 的 `DSPLAY` 栈（BGM / 按钮音 / 语音三条路径），其中 BGM 路径的栈帧已在 `_analysis/引擎语音机制.md` 6.7 节记录，但没有 BGM 曲目号；
- 所以 BGM 曲目号不能从旧日志恢复，只能在 DLL 里加新的 BGM 钩子，或另做运行时追踪。

## 4. PC 侧可用的内存/钩子入口

已经确认的 BGM 对象和路径：

```text
CWaveMusic vtable              = 0x59044c
  +0x00 = 0x5212c0
  +0x04 = 0x521320
  +0x08 = 0x521560  (加载器)
  +0x0c = 0x521780  (play/stop)
  +0x10 = 0x521830
  +0x14 = 0x5226a0

CGame +0x2d8                   = CWaveMusic* [2]
脚本 BGM 命令                   = 0x66660007 / 0x33330007
脚本 BGM 处理链                 = 0x432475 -> 0x430ee0 -> CGame vtable +0x35c
```

可做的实验：

- 钩 `0x521780`：记录 `arg1`（曲目号）、`arg2`（淡入参数）、是否 stop；
- 钩 `0x521560`：记录加载的 `%s`（`wgq\NN`）；
- 钩脚本命令 `0x33330007`：把 BGM 事件和当前 `(chapter, IP)` 绑定；
- 在 `CWaveMusic` 上设置/修改音量，或在加载后接管播放。

**风险点**：PC 的 engine BGM 是 Ogg，若要在不改引擎的情况下播放 FLAC，必须解决“引擎自身仍然会播 Ogg”的叠音问题；仅仅在 DLL 里额外播 FLAC 会双轨。

## 5. 建议的实现路线

### A. 第一阶段：音盘选择先列出 20～30（最小改动）

在 `nya\listenbgmlist.xtx` 末尾追加 11 行。按 PC `wgq` 的**单次 loop**时长，建议如下（文件需要按原编码保存，通常是 cp932/CRLF）：

```text
邂逅（ＬｏｎｇＶｅｒ．）,20,2,22,@,@,@,@
昼寝,21,1,16,@,@,@,@
拗ね犬のテエマ,22,0,58,@,@,@,@
自鳴琴,23,1,15,@,@,@,@
おもいわずらい,24,1,53,@,@,@,@
疲れたね,25,1,19,@,@,@,@
夜想,26,1,27,@,@,@,@
もつれた糸,27,1,01,@,@,@,@
大丈夫,28,0,54,@,@,@,@
永遠に,29,2,09,@,@,@,@
ふれるからめる,30,2,37,@,@,@,@
```

- 优：极小改动，不改 DLL/脚本；能让 PC 原引擎播放 20～30；
- 疑点：需要实测 `MUSICFLAG` 是否影响显示/解锁。当前存档的 `MUSICFLAG` 区域前 19 个 32 位字有数据，20～30 对应的字为 0 看起来是“每首一个 32 位字”的布局（尚未确认）。若音盘选择会按 `MUSICFLAG` 过滤/锁定，可能还需要改存档或补丁逻辑。
- 这一步播放的是 PC Ogg，**不是 FLAC**。

### B. 第二阶段：音盘选择播放“无损 FLAC”

如果必须 FLAC：

1. 用 PSP ADX（44.1k）或 PS2 ADX（48k，音质上限更高）的**单次 loop**解码成 PCM；
2. 用 FLAC 封装（不再有损转码）；
3. 在 JPVoice 里加 BGM 播放分支，复用现有 `dr_flac` / waveOut 能力；
4. 在音盘选择/剧情 BGM 入口拦截曲目 20～30，静音/停掉 engine BGM，改播我们的 FLAC；
5. 保留 loop 点，不要在 jukebox 里播放两遍。

难点：静音/接管 engine BGM、与游戏音量设置联动、循环点、以及是否会把 30 首全部替换而不仅是 20～30。建议先用 **20～30 曲目**做最小闭环，别一次改全部 BGM。

### C. 第三阶段：剧情里用 PSP BGM

用户提的“只找新曲的进出点、旧 BGM 交给引擎”可以作为一个思路，但需要解决：

- 新曲播放期间，engine 必须静音/停播，否则会叠音；
- 新曲结束点如果 PSP 要回到某首旧曲，而 PC 当时 engine 正在播的旧曲不同，必须有明确的切回指令；
- 因此“进/出锚点”仍然需要知道 PSP 的 BGM 序列，不能只靠 PC 的 engine 状态。

更稳的方案是：

> 把 PC 的整个 BGM 命令序列按 `(chapter, IP/record)` 做覆盖表；PC 走到某个 BGM 命令时，查覆盖表决定播放原曲还是 PSP 曲目；如果需要“PC 没有对应命令”的插入点，也在该锚点强制切换，并同时记录 engine 当前曲目。

这样 engine 只负责原 BGM，覆盖表负责差异，避免“底下还压着旧 BGM”的状态问题。前提是先拿到 PS 的 BGM 序列。

## 6. 下一步清单

1. 在游戏副本里追加 `listenbgmlist.xtx` 的 20～30，实测音盘选择能否列出、能否播放；同时确认 `MUSICFLAG` 是否要补。
2. 明确“无损”定义：
   - 接受 PC Ogg（最小改动），
   - 接受 PSP ADX→FLAC / PS2 ADX→FLAC（需要自定义播放器），
   - 还是有额外无损母带。
3. PS 侧 BGM 提取：
   - 从 PS2 ELF 的 `CAdxCtrl::PlayBGM` 调用链反推脚本命令/场景表；
   - 或对 PS2/PSP 做运行时 BGM 调用抓取；
   - 确认后再生成 PS 曲目序列，并与 PC 的 `pc_bgm_events.tsv` 对齐。
4. 若走自定义 BGM 播放：先在 JPVoice 里加一个“只记录不播放”的 BGM 钩子（`0x521780` / `0x33330007`），跑一段 PC 剧情验证静态提取结果，再做接管。

## 7. 相关文件

- 本报告：`_analysis/BGM移植调研.md`
- 说明：下面的 `.tsv` 分析产物被仓库 `.gitignore` 忽略；需要时重跑上面的脚本即可生成（不进入发布包）。
- PC BGM 事件：`_analysis/pc_bgm_events.tsv`
- PC→PS2 锚点匹配：`_analysis/pc_bgm_ps2_matches.tsv`
- PSP→PC 曲目映射：`_analysis/psp_bgm_map.tsv`
- 旧语音/引擎记录：`_analysis/引擎语音机制.md`（6.7 节有 BGM DirectSound 栈）
- 存档 `MUSICFLAG` 说明：`_analysis/交接_2026-12-10.md`

本轮用于复现的脚本（均在 `_analysis/re/`）：

- `spt_parse.py`：`.spt` 变长指令流解析
- `pc_bgm_events.py`：提取 PC 剧情 BGM 命令和曲目统计
- `pc_bgm_anchors2.py`：把 BGM 命令关联到后续台词，并按文本匹配 PS2 记录
- `pc_bgm_export.py`：导出干净的 `pc_bgm_events.tsv` / `pc_bgm_ps2_matches.tsv`
- `decode_pc_bgm.py`、`bgm_chroma.py`、`bgm_cmp_avg.py`：PC/PSP BGM 解码与指纹对应
- `psp_bgm_map.py`：生成 PSP AFS 条目 ↔ 曲目 ↔ loop 长度表
- `vmc_cmdstats.py`、`vmc_constnext.py`、`vmc_around_rec.py`：PS `.vmc` 的 BGM 候选排查
