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

4. **PS2/PSP `.vmc` 的 BGM 命令已定位。**
   - 不是单独 opcode，而是系统命令 `op18(1,3,2)` + `argc` + 参数；参数是 `[0, mode, track]`（`mode` 0=播放、1=淡入、2=停止）；
   - PS2/PSP 的 17 正章 + 序章共 18 个剧情文件各有 826 条 BGM 命令，序列逐条完全相同；曲目 20～27 在这 18 个文件里使用 102 条；28～30 在这 18 个文件里未出现（但 PS2/PSP 的额外脚本 `0102_2` 使用 28、29）；
   - 运行时已在 `op.vmc` 0x6340 验证：`[0,0,24]` → CGame BGM 字段 24；
   - 抽取脚本 `_analysis/re/vmc_bgm_extract.py`，产物 `_analysis/ps2_bgm_events.tsv` / `psp_bgm_events.tsv`。
   - **注意**：PC 与 PS2/PSP 的配乐安排并非只差 20～27；旧曲（1～19）的分配也不同。要在 PC 剧情里使用 PS 曲目，需要先选择“只覆盖新曲点”还是“全量覆盖”（见 §2.3、§5）。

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

### 2.3 PS2/PSP `.vmc` 的 BGM 命令（已定位）

**结论：BGM 不是“带一个曲目号参数的 opcode”，而是 VMC 的系统命令 #2。** PS2 与 PSP 的脚本里，形式完全相同：

```text
op18(1, 3, 2)      # 系统命令，表索引 2 → CGame 高层命令 0x33330007
op0
op3(argc)          # 参数个数（实际总是 3）
op0
op3(arg0)          # 始终 0
op0
op3(arg1)          # 0=播放；1=淡入；2=停止
op0
op3(arg2)          # 曲目 1..30；停止时为 0
op0                # 执行
```

- `0x33330007` 正是 PC/PS2 共用的 BGM 高层命令号。PS2 的 CGame 命令执行器（vtable+8）收到的是 `argc=3, argv=[0, mode, track]`。
- 判断“这是 BGM 命令”的关键是 `op18` 的第三个参数 = 2；后面固定跟 `argc` 个 `op3` 参数，而不是单个 1～30 的 opcode 参数。
- 旧版 `vmc_pairs` 把 `op18(1,3,2)` 也当成台词记录开始（它只检查 `op18(1,...)`），所以 BGM 指令会混进“行记录”，导致上下文错位；抽取 BGM 时要单独按 `op18(?,3,2)` 识别。
- 之前“BGM 在背景切换时变化”是相邻命令造成的错觉：`bg`、`ta` 指令和 BGM 指令紧挨着，但 BGM 是独立命令，不是 `bg` 的附属字段。

运行时验证（PCSX2，CGame 对象基址 `0x40ba70`，BGM 字段 `+0x2188 = 0x40dbf8`）：

| VMC 位置 | 命令参数 | CGame BGM 字段 |
|---|---|---|
| `op` `0x3e56` | `[0, 0, 8]` | 8 |
| `op` `0x5273` | `[0, 0, 1]` | 1 |
| `op` `0x58fa` | `[0, 2, 0]` | -1（停止） |
| `op` `0x6340` | `[0, 0, 24]` | 24（新曲，PS2/PSP 剧情中实际使用） |
| `op` `0x89aa` | `[0, 0, 26]` | 26（静态抽取；未继续运行到这一处，未做实机确认） |

在 CGame 高层命令处加日志也能直接看到 `0x33330007, argc=3, argv=[0,0,24]` 和 `[0,2,0]`，与 VMC 参数一致。

**全量抽取（17 个正章 + 序章）**：`_analysis/re/vmc_bgm_extract.py` 按上述格式扫描了 PS2/PSP 的 17 个正章 + 序章（`op`）：

- PS2 VMC：**826** 条 BGM 命令；PSP VMC：**826** 条，且 18 个文件的 `(argc, args)` 序列逐条相同。
- 曲目 20～27 在这 17 章 + 序章里实际使用：20:6、21:12、22:5、23:15、24:28、25:20、26:9、27:7，合计 **102** 条；**在这 17 章 + 序章里** 28～30 未出现。
- 按章新曲命令数：0102 12、0103 10、0104 6、0105 11、0106 12、0107 8、0109 17、0304 5、0305 1、0306 1、0307 4、0405 0、0406 1、0407 2、0506 0、0507 1、0607 9、op 2。
- `0109` 是 PS2/PSP 有、PC `spt` 没有的正章；PC 侧只有 16 个正章。`0109` 中有 17 条新曲命令。
- 抽取结果：`_analysis/ps2_bgm_events.tsv`、`_analysis/psp_bgm_events.tsv`（按 `.gitignore` 不入库，可重跑脚本生成）。
- PS2 `AFS01.AFS` 的 #1257 里包含 `bgmlist.txt`、`scene.dat` 等；`bgmlist.txt` 与 PC 的 30 首曲目表完全一致，**曲目号 1～30 在 PC/PS2/PSP 间是同一套编号**。
- **注意**：PS2/PSP 还另有 PC 没有的 `0102_2`、`special` 等脚本（见 §2.4）；`0102_2` 中有曲目 28、29。因此“28～30 未使用”只对 PC 现有的 16 个正章 + 序章成立。

**与 PC 的配乐差异（重要）**：

- PC 剧情只用到 1～19，但 PS2/PSP 并不是在 PC 曲目上“补 20～27”：整套配乐安排都与 PC 不同。
- PC 16 个正章共 1001 条 BGM 命令（含 275 条停止），PS2 17 个正章 + 序章共 826 条（含 248 条停止）。
- PC 全脚本（含序章等）大量使用 9/10/11（206/120/92 次），PS2 全部剧情脚本大量使用 8（152 次），另外 20～27 共 102 次。例如 PC `0102`（含序章外）开始是曲目 9，PS2 `0102` 开始是曲目 16。
- 所以“剧情里用 PSP BGM”有三条不同范围，必须选一条：
  1. **只让音盘选择列出/播放 20～30**（已完成；PC 原 Ogg）；
  2. **只覆盖 PS2/PSP 使用新曲的点**（PS2/PSP 与 PC 同名的 16 章 + 序章范围内有 85 个新曲点；不含 PC 没有的 `0109`、`0102_2`、`special`。混合配乐，需要处理旧曲/静音）；
  3. **完整按 PS2/PSP 的 BGM 序列覆盖 PC**（需要 PC BGM 命令→PS 事件的全量对齐，以及 DLL 运行时接管）。
- 目前只完成了 1 和“PS 侧 BGM 命令定位/全量抽取”；2/3 尚未实现。

### 2.4 章节/脚本对应：全量复刻会不会影响“PC 有而 PS 没有”的章节？

**结论：没有“PSP 没有、但 PC 有”的正章。**

- PC `spt\project.xtx`：`sys, op, 0102, 0103, 0104, 0105, 0106, 0107, 0304…0607, syuki, date, evcheck, kumi, kumi3, ed, ROSE_backscript`。
- PS2 `project.txt`：`sys, op, 0102, 0102_2, 0103, 0104, 0105, 0106, 0107, 0109, 0304…0607, special, syuki, date, evcheck, kumi, kumi3, ed`。
- PC 的 16 个正章（0102～0607）在 PS2/PSP 中全部存在。
- PC 独有的脚本只有 `ROSE_backscript.spt`（2 条 BGM，均为 stop；不是正章，也不含新曲），因此不存在“整章没有 PS 配乐可对”的情况。
- 反过来，PS2/PSP 有而 PC 没有的脚本是：`0102_2`、`0109`、`special`（`0102_2` 和 `special` 是独立脚本；`0109` 在 PS2/PSP 里是正章）。PC 的 `project.xtx` 没有这些独立脚本；`0102_2` 开头几句特征台词在 PC 全部 `.spt` 里也搜不到，目前判断为 PS2/PSP 额外内容。全量复刻 PC 现有剧情时它们没有直接对应点，除非另行移植内容。
- PS2/PSP 额外脚本的 BGM（已用同样的 `op18(1,3,2)` 规则解码）：
  - `0102_2`：63 条，10 条新曲（20、22、24、25、26、28、29）；PS2 与 PSP 的序列相同。
  - `special`：45 条，10 条新曲（20、22、23、25）；PS2 与 PSP 的序列相同。
  - `0109`：30 条，17 条新曲（已含在 826 条内）；PS2 与 PSP 的序列相同。
  - `syuki`：PS2 2 条 / PSP 1 条，无新曲。
  - 因此：在目前解码到的脚本中，**28、29 只出现在 `0102_2`**；30 仍未发现使用。PS2/PSP 与 PC 同名的 16 章 + 序章范围内，20～27 的 85 个新曲点不变。

**PC 章节内部仍有 PC 独有内容**：

- PC 正章 1001 条 BGM 命令，PS2 的 17 正章 + 序章只有 826 条，且曲目分配不同；PC 也有 PS2/PSP 没有的 `ROSE_backscript` 与章节内分支/台词。
- 所以全量复刻**不能按章节整包替换**，必须做 BGM 事件级对齐：
  - 双方都有的事件：按 PS 曲目/停止；
  - PC-only 事件：保留 PC 原曲（推荐），或保持上一首 PS 曲（需要单独定规则）；
  - PS-only 事件：PC 没有对应场景，跳过。
- 采用运行时覆盖表（DLL 钩 `0x33330007` / `0x521780`）比直接改 SPT 更安全：可以只改对齐到的事件，PC 独有段落不会被动到。

### 2.5 BGM 事件对齐表（已生成）

- 生成脚本：`_analysis/re/bgm_align.py`；完整表：`_analysis/bgm_alignment.tsv`；摘要：`_analysis/BGM对齐摘要.md`。
- 锚点 = 事件之后的下一条 PC 单位（`_answer/scene_*.tsv` / `scene5_op.tsv` 的 `pc_no`）。同一锚点内按顺序配对；一方多出的命令用 play/stop、同曲目做保序最优配对；没有下一条对齐台词的（no-anchor）不硬配。
- 结果：PC BGM 事件 **1024**、PS2/PSP BGM 事件 **936**（含 PS2/PSP 额外脚本）、`both` **437**、`pc_only` **587**、`ps_only` **499**。no-anchor 事件：PC 83、PS 11（均标为单边，不配对）。
- 新曲（20～30）：PS 侧共 **122** 条；其中能落到 PC BGM 事件（`both`）的 **38** 条，可直接用 PS 曲替换；其余 **84** 条 `ps_only`，PC 在这些锚点没有 BGM 事件，按“PS-only 跳过”的约定不会发声。84 条中 37 条来自 PC 没有的 `0109`/`0102_2`/`special`，47 条来自 PC 共同章节/序章里没有 BGM 命令的锚点（含 op 2 条）。
- 因此按当前规则，真正能落到 PC 现有 BGM 事件上的 20～27 新曲只有 **38** 条；若要让 122 条全部发声，需要另加插入点/改 PC 脚本，这超出“只覆盖 PC 已有 BGM 事件”的范围。
- 完整表字段：`chapter, status, anchor_pc_no, anchor_text, pc_ip, pc_track, pc_fade, pc_argc, pc_next_text, ps_cmd_pos, ps_mode, ps_track, ps_argc, ps_next_text, ps_psp_same, note`。`both/pc_only/ps_only` 即“双方都有/PC 独有/PS 独有”。
- `syuki` 的 PS2/PSP BGM 序列略有差异（2 条 vs 1 条，均无新曲），表中以 PS2 为准；其他共同章节、`op` 和额外脚本的序列在 PS2/PSP 间一致。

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

1. ~~在游戏副本里追加 `listenbgmlist.xtx` 的 20～30，实测音盘选择能否列出、能否播放；同时确认 `MUSICFLAG` 是否要补。~~ 已完成：用户实机确认 20～30 可列出、可播放，`MUSICFLAG` 未阻挡。
2. 明确“无损”定义：
   - 接受 PC Ogg（最小改动），
   - 接受 PSP ADX→FLAC / PS2 ADX→FLAC（需要自定义播放器），
   - 还是有额外无损母带。
3. ~~PS 侧 BGM 提取~~ 已完成：
   - 命令格式 = `op18(1,3,2)` + `argc` + 3 个参数（`[0,mode,track]`）；
   - PS2 与 PSP 的 17 正章 + 序章 18 个文件序列完全一致；`vmc_bgm_extract.py` 已导出 826 条；
   - 曲目 20～27 在这 18 个文件里使用 102 条；PS2/PSP 额外脚本还有 `0102_2`（用 28/29）、`special`、`0109`，PC 没有这些脚本；
   - PC 同名 16 章 + 序章范围内，20～27 的新曲点为 85 个；PC 没有 `0109`/`0102_2`/`special`，也没有“PSP 没有但 PC 有”的整章。
4. 事件级对齐已完成（§2.5 / `_analysis/bgm_alignment.tsv`）：按当前规则，PS 新曲 122 条中只有 38 条 `both` 可直接落到 PC 事件，84 条 `ps_only` 会被跳过；若要把 122 条全部用上，需要另加插入点/改 PC 脚本，需再定。
5. 若走自定义 BGM 播放：先在 JPVoice 里加一个“只记录不播放”的 BGM 钩子（`0x521780` / `0x33330007`），跑一段 PC 剧情验证静态提取结果，再做接管。

## 7. 相关文件

- 本报告：`_analysis/BGM移植调研.md`
- 说明：下面的 `.tsv` 分析产物被仓库 `.gitignore` 忽略；需要时重跑上面的脚本即可生成（不进入发布包）。
- PC BGM 事件：`_analysis/pc_bgm_events.tsv`
- PC→PS2 锚点匹配：`_analysis/pc_bgm_ps2_matches.tsv`
- PS2 BGM 事件：`_analysis/ps2_bgm_events.tsv`
- PSP BGM 事件：`_analysis/psp_bgm_events.tsv`
- PC×PS BGM 对齐全表：`_analysis/bgm_alignment.tsv`（被 .gitignore 忽略）
- 对齐摘要：`_analysis/BGM对齐摘要.md`
- PSP→PC 曲目映射：`_analysis/psp_bgm_map.tsv`
- 旧语音/引擎记录：`_analysis/引擎语音机制.md`（6.7 节有 BGM DirectSound 栈）
- 存档 `MUSICFLAG` 说明：`_analysis/交接_2026-12-10.md`

本轮用于复现的脚本（均在 `_analysis/re/`）：

- `spt_parse.py`：`.spt` 变长指令流解析
- `pc_bgm_events.py`：提取 PC 剧情 BGM 命令和曲目统计
- `pc_bgm_anchors2.py`：把 BGM 命令关联到后续台词，并按文本匹配 PS2 记录
- `pc_bgm_export.py`：导出干净的 `pc_bgm_events.tsv` / `pc_bgm_ps2_matches.tsv`
- `vmc_bgm_extract.py`：按 `op18(1,3,2)` 抽取 PS2/PSP 的 BGM 命令（本报告 §2.3 的命令格式）
- `bgm_align.py`：生成 §2.5 的 PC×PS2/PSP BGM 事件对齐表与摘要（依赖 `_analysis/vmc_extra/` 中已解包的 `0102_2`/`special`/`syuki`）
- `decode_pc_bgm.py`、`bgm_chroma.py`、`bgm_cmp_avg.py`：PC/PSP BGM 解码与指纹对应
- `psp_bgm_map.py`：生成 PSP AFS 条目 ↔ 曲目 ↔ loop 长度表
- `vmc_cmdstats.py`、`vmc_constnext.py`、`vmc_around_rec.py`：PS `.vmc` 的 BGM 候选排查

## 8. 2026-12-24：事件级政策与运行期

- 事件级离线表：`_analysis/event_bgm_policy.tsv`（生成脚本 `_analysis/re/bgm_event_policy.py`，摘要 `_analysis/BGM事件级策略摘要.md`）。
  - 以用户填好的 `_answer/scene_match.tsv` 作事件级真值：331 个活动写真有 PS 对应，151 个 PC 独有。
  - 16 正章内 PC BGM cue 1001 条：common 737（`SUPPRESS_PC`）、PC-only 247（`PASS_PC`）、mixed 5、unresolved 12；
    PS cue 779 条：common 742（`INJECT_PS`）、PC-only 20（`SKIP_PS_PC_ONLY`）、mixed 6、unresolved 11。
  - 20～30 新曲：事件范围内共 83 条，common 74 条可注入，PC-only 8 条跳过，mixed 1 条待消歧。
  - 事件入口表 `_analysis/event_bgm_entry.tsv`：345 个入口组，256 个 `SYNC_PS`、88 个 `SYNC_PC`、1 个冲突；
    `お願い` / `雨` 等已作验收。
- 运行期实现（`_jp/jpvoice.c`）：
  - `JPVoice.ini` 的 `bgm=1` 打开、`bgm=0` 关闭（默认源码关闭；测试配置已打开）。
  - 钩 PC 脚本 BGM 高级处理器 `RVA 0x30EE0`；PC BGM 命令先入队，在**下一句台词**的 compose
    时按 `_analysis/bgm_runtime_linepolicy.tsv` 的逐行事件归属处理（common 丢弃、PC-only/无事件放行）。
    因此静态 SPT 线性抽取未覆盖的分支 BGM 命令也能按事件处理。
  - PS BGM cue 按 `(章, 旧条号)` 注入；事件入口用 `ENTRY_SYNC` 同步 PS/PC 目标曲目。
  - 已实测：`rec=84` 入口把 track 9 切到 PS 的 track 25；0105 主线分支 BGM 在 common 事件内被丢弃；
    PC-only 活动写真 `g04_s024` 的排队 PC BGM 正常放行；PS mode 0/2 注入生效。
  - 运行期表：`_analysis/bgm_runtime_override.tsv`、`bgm_runtime_inject.tsv`、`bgm_runtime_entry.tsv`、
    `bgm_runtime_linepolicy.tsv`、`bgm_runtime_chapters.tsv`。
- 当前未解决：34 个 mixed/unresolved 点（事件路径/flag 消歧）、`op`/`ROSE_backscript`/`syuki`/PS-only 额外脚本范围、
  以及实际 FLAC 音源替换（当前仍用 PC 自带 Ogg/原引擎播放）。
