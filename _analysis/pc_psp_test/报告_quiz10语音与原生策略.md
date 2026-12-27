# quiz10 语音映射与 PC 原生语音策略

日期：2026-12-26

## 1. 这次改了什么

- quiz10 的 PS 侧全部改为 **PSP VMC**（`_analysis/psp_pairs.tsv`）的实际台词和
  `voice_id`，不再沿用 quiz9 的 PS2 voice id。
- quiz10 的 PC 侧仍使用当前 quiz9 问卷 HTML 中的完整 PC 行（逐章 64,685 行），
  不是只取实机观测到 REC2 的子集。
- **PC 原生语音策略**：任何在 PC 版或 482 场实机运行中已有原版语音的行，一律标记
  native；这些行不填 PSP 目标，recvoice 写 `-`，map 写 `play=0`。原版语音不被我们的
  补丁语音覆盖。
- 旧 quiz9 的 37 条“PS2 有目标、但 PSP 文本对不上”答案中，有 5 条仍然找不到 PSP
  目标；现在用 **同 voice id** 回退把它们补回，见第 3 节。
- 0102 的手写 prefill 表原本存的是 PS2 行号，且包含旁白行；quiz10 现在只保留
  spoken（`line`/`psych`）目标，旁白行不再误配。
- quiz10 没有再出现旁白行预填目标。
- **2026-12-26 matcher 修复（新 `JPVoice.dll`，SHA-256
  `723A6AF94740D2AD09388F030BDC54A812D718C60CF67A3E5D164C42130B0E30`）**：
  短纯标点若正好是本章游标的下一条记录也放行；另外加入“k>1 命中退回到本行游标
  之前时，尝试本行独立文本的向前候选”的保险。见第 6 节复测。

## 2. 最终数据

| 项目 | 数量 |
|---|---:|
| PC 场景行（全部） | 64,685 |
| PSP 台词行 | 27,388 |
| PSP 有声行 | 14,067 |
| quiz10 预填目标（全部，含 op） | 10,856 |
| quiz10 预填目标（活动写真，不含 op） | 10,801 |
| 其中 `line` / `psych` | 10,842 / 14 |
| PC 原生行（不补音） | 10,816 |
| PC 原生唯一 `(chapter, rec)` 键 | 6,908 |
| 留空的行 | 12,196 |
| 无对应 PS 行的行 | 30,817 |
| op 目标（单独列出） | 55 |

旧答案对账：

- quiz9 旧预填目标 **10,724**；
- 其中 **147** 条是实机确认的 PC 原生行，quiz10 已删除；
- 剩余 **10,577** 条旧答案现在全部能映射到 PSP（`old_hit=10,577`、`old_miss=0`）；
- 新增 **279** 条 quiz9 没有目标、但 PSP 有实际 voice 的目标；
- 10,724 - 147 + 279 = **10,856**。

## 3. 补回的 5 条旧答案

这 5 条在旧 quiz9 中有 PS2 目标，但 PSP 文本被改写（`僕`→`ぼく`、标点/助词变化），
严格的文本对齐失败。改用同 voice id 对齐后：

| 章 | pc_no | PC rec | PSP 行 | PSP voice |
|---|---:|---:|---:|---|
| 0103 | 654 | 515 | 448 | a1040110 |
| 0103 | 667 | 528 | 460 | a1040116 |
| 0103 | 3804 | 2689 | 121 | a1040356 |
| 0103 | 3927 | 2695 | 116 | a1040359 |
| 0103 | 4049 | 2700 | 102 | a1040362 |

实机验证（最终 recvoice/map）：

| 目标 | 场景 | 结果 |
|---|---|---|
| pc654 / pc667 | group1 scene10 | 实际 `AV-PLAY a1040110` / `a1040116` |
| pc3804 | group1 scene40 | 实际 `AV-PLAY a1040356`；该场 73/73 目标一致 |
| pc3927 | group1 scene41 | 实际 `AV-PLAY a1040359`；该场 72/73 |
| pc4049 | group1 scene42 | 实际 `AV-PLAY a1040362`；该场 72/72 |

## 4. recvoice / map 的覆盖

最终 `JPVoice.recvoice` 22,389 行，6,908 个 native 键全部为 `-`；`JPVoice.map`
54,846 行。活动写真 10,801 条目标中：

- **10,736** 条可通过 recvoice 正常播放；
- **52** 条因 recvoice 冲突写 `-`：
  - `rec_conflict`（同一 `(chapter,rec)` 有不同 PSP voice）：32 条；
  - `native_key`（同一 rec 同时存在原生行）：12 条；
  - `x_shared`（X 陵辱场景与非 X 场景共用 rec）：8 条；
- **13** 条目标没有 PC rec，recvoice 无法使用；它们只存在于 quiz10 预填。
- **9 个 mixed rec 键**：同一 `(chapter,rec)` 既有 PSP 目标行、也有留空行（分支/场景
  复用同一 PC rec）。recvoice 只能写目标 voice，于是留空分支会多播一次（全量对比会
  表现为 `extra_patch_rec`/`unexpected_patch`）。例如 `(0103,360)`（pc452 blank 与
  pc497/549 目标共用）和 `(0103,650)`（pc1088 blank 与 pc844 目标共用）。

详见：

- `_analysis/quiz10/no_rec_targets.tsv`
- `_analysis/quiz10/recvoice_blocked_targets.tsv`
- `_analysis/quiz10/mixed_rec_keys.tsv`（9 个 target/blank 共用 rec，12 个目标行 + 11 个留空行）
- `_analysis/quiz10/coverage_summary.tsv`

## 5. 预填完整性审计

使用“PC/PSP 全文规范化后仅出现一次”的严格条件复查：

- **1,961** 条 native 行满足唯一文本；它们不应填目标，已正确保持 native；
- **2** 条非原生唯一文本行留空，均位于 PSP 没有对应场景的 PC-only 场景：
  - `0102 pc1030`（`淫夢壱`）
  - `0106 pc2948`（`服従`）
- 在 **PSP 有对应场景**的范围内，没有发现“唯一文本且非原生、但仍留空”的行。

也就是说，严格唯一文本路径下，quiz10 的预填已经完整；重复文本/短行的归属仍由
quiz10 HTML 供人工复核。

## 6. 实机验证

### 6.1 group13 scene8（duplicate ellipsis / 8 章后 last-rec 表）

- 旧日志：`rec146` 之后跳到 `rec0`，播放 `nz150001`（`all_pc_test/13_8.raw.log`）。
- 新日志：`rec146` → `rec147 nz150040` → `rec148`，**不再回退 rec0**。
- 4 条 `「…………」` 行全部正确播放：
  `nz150040`、`h1150047`、`nz150042`、`nz150044`。
- 该场目标 33 条；**新 matcher DLL 复测 33/33，序列完全一致**。
  其中短行 `「？」`（pc1612 / rec123）已产生 REC2 并播放 `nz150033`。
  修复前它曾没有 REC2，旧 map 文本回退到 `AV-PC nr080096`；旧运行同样跳过 rec123。

### 6.2 原生策略（group10 scene11）

- **新 matcher DLL 复测**：37 条 native 行，**0 条 AV-PLAY 违规**；
- 6 条非原生目标全部命中，voice 序列完全一致；
- 15 条 native 行在本次采样中实际记录到 `PC`/`PV`，22 条为静默 native（没有补丁语音）。

### 6.3 group13 scene7（原生策略 / 短行）

- **新 matcher DLL 复测**：59 条 native 行，**0 条 AV-PLAY 违规**；
- 6 条 PSP 目标全部命中，voice 序列完全一致；
- 33 条 native 行实际记录到 `PC`/`PV`，26 条为静默 native（没有补丁语音）。

### 6.4 group14 / group15 / group16（代表性场景）

- group14 scene16（`遊戯`）：第一次 runner 没能进入 group14 列表（`goto_grid`
  失败）；重试后成功。**新 matcher DLL：67/67，序列完全一致**；原 `「！」`
  （pc2880 / rec265，my160058）已正常播放。该场没有 native 行。
- group15 scene13（`倉田の密告`）：**新 matcher DLL：voice 序列 52/52，seq_equal=1**。
  识别到短行 `「？」`（rec384 → nz170043）后，当前 `「……失礼します」`
  rec385 直接按 k=1 命中 `my170077`；修复前曾命中旧 rec287 `my170057`。
  该场 52 个目标中 50 个有 REC2 命中（pc1179/pc1180 的 voice id 仍在实际序列里，
  只是没有 REC2）。没有 native 行。
- group16 scene12（`買い出し`）：**新 matcher DLL：目标 102/105，实际序列
  104/105**，缺 `27180018`。纯标点 `「！！！」` 已修复；仍有
  `「…………！！」`（pc1640）、无 rec 的 `「ひ……っ！」「ひっ！」`（pc1641）、
  以及 `「水！　水汲んでこいっ！！」`（pc1768 / 27180018）未命中。该场没有
  native 行。后者的文本与 PC 记录文本不一致，matcher 走 NOMAP，属于记录级缺口。

### 6.5 group1 其它目标场景

- scene10：**新 matcher DLL：62/62，序列完全一致**；2 条 `「！！」` 短行已修复。
- scene40：73/73，序列完全一致（旧 matcher DLL 结果）。
- scene41：72/73，序列差异 1 条短行（`kn040308`，旧 matcher DLL 结果）。
- scene42：72/72，序列完全一致（旧 matcher DLL 结果）。
- scene40/41/42 的 5 条补回目标之一/二命中；最终全量重采会对这些场一并复核。

## 7. 已知限制 / 后续候选

1. **纯标点短行 gate（已改善）**：新 matcher 对 `real=0` 且 UTF-8 长度 < 12 字节
   的行，只有当它正好是本章游标的下一条记录时才放行。已实测修复
   `「？」`（group13）、`「！！」`（group1）、`「！」`（group14）、
   `「！！！」`（group16）；若下一条记录不是该文本，仍按旧策略跳过。
2. **说话人前缀 + 重复台词（已修复测试场景）**：group15 scene13 的
   `「……失礼します」` 现在命中当前 rec385 `my170077`；修复前曾命中 rec287
   `my170057`。新 DLL 还加入了“k>1 退回游标之前时尝试本行独立文本向前候选”的
   保险（本次测试中未观察到 `RECFIX` 触发，group15 主要由短行 gate 修复）。
3. **group16 残余**：scene12 目标 102/105、实际序列 104/105，缺 `27180018`。
   `「水！　水汲んでこいっ！！」` 的文本与 PC 记录文本不一致，matcher 走 NOMAP；
   `「…………！！」` 仍无 REC2；`「ひ……っ！」「ひっ！」` 本身没有 PC rec。
4. **13 条无 rec 目标**：无法通过 recvoice 播放；map 也没有为它们写入 quiz10 目标。
5. **52 条 recvoice 冲突目标**：同一 rec 被不同分支共享，recvoice 只能写 `-`；
   quiz10 HTML 仍显示逐行目标，运行时可能静默。
6. **全量 482 场重采与对比已完成**（run `all_pc_quiz10`，2026-12-26 11:47 至
   2026-12-27 01:39）。使用 `_analysis/pc_psp_test/quiz10_expected_voice.tsv`
   （482 场、63,867 行、10,801 目标、10,524 native）、`compare_voice_quiz10.py`
   和 `summarize_quiz10_full.py`。最终结果见第 9 节；本次运行的命令为：

   ```text
   python _analysis\pc_psp_test\compare_voice_quiz10.py --run all_pc_quiz10 --tag _quiz10
   python _analysis\pc_psp_test\compare_voice.py --run all_pc_quiz10 --tag _quiz9
   python _analysis\pc_psp_test\summarize_quiz10_full.py
   ```

   逐组过程如下（最终以全量报告为准）：group1 全部 50 场和 group2 全部 38 场
   已完成（全量 88/482，group3 开始）。group1：37/50 seq_equal、1271/1282 目标、
   595 native、0 AV-PLAY 违规；group2：28/38 seq_equal、1189/1201 目标、700 native、
   0 AV-PLAY 违规。残余包括
   no_rec、mixed rec、recvoice 冲突、重复文本/map 回退，以及 2:33/2:34 的
   extra_only（期望 0、实际各 2 条旧 voice）。**group3 全部 48 场已完成**（全量
   136/482，group4 开始）：38/48 seq_equal、1500/1512 目标、672 native、0 违规；
   残余 mismatch 12、extra_patch_rec 9，涉及 3:10/3:11/3:12/3:17 目标缺失、
   3:26 extra4、3:27 mismatch3 等。**group4 全部 49 场已完成**（全量 185/482，
   group5 开始）：38/49 seq_equal、1471/1507 目标、680 native、0 违规；mismatch 36、
   extra_patch_rec 25；AV-PLAY 语音序列合计 missing7/extra4/replace8。4:13 最重
   （77 目标、61 命中、mismatch16、extra_patch_rec14；语音序列仅 missing1/extra1/
   replace4、seq_ratio 0.9351，长度相同，多数是同一 voice 落在另一分支 rec）。
   4:11/4:12/4:28/4:29/4:31/4:33 有少量 mismatch/extra。**group5 全部 45 场已完成**
   （全量 230/482，group6 开始）：38/45 seq_equal、1065/1087 目标、552 native、
   0 违规；mismatch 22、extra_patch_rec 21；语音序列 missing3/extra3/replace1。
   **group6 全部 41 场已完成**（全量 271/482，group7 开始）：40/41 seq_equal、
   689 目标全部命中、718 native、0 违规；mismatch 0、extra_patch_rec 1；
   唯一残余 6:15 是 mixed rec 留空分支额外播出 kn030186。**group7 全部 20 场已完成**
   （全量 291/482，group8 开始）：16/20 seq_equal、550 目标中 541 命中、378 native、
   0 违规；mismatch 9、extra_patch_rec 6；语音序列 missing4/extra1/replace3；残余为
   7:11/7:13 各缺 1 个目标，7:15/7:16 少量分支 voice 差异。**group8 全部 18 场已完成**
   （全量 309/482，group9 开始）：14/18 seq_equal、267/272 目标、712 native、0 违规；
   mismatch 3、no_rec 2、extra_patch_rec 2；语音序列 missing3/extra0/replace1；残余为
   8:11/8:12 的 no_rec（my100075/a1100146，已登记）、8:15 的 my100173 未播、8:9
   a1100059→a1100091 分支 voice。**group9 全部 25 场已完成**（全量 334/482，group10
   开始）：20/25 seq_equal、512/541 目标、593 native、0 违规；mismatch 29、
   extra_patch_rec 28；语音序列 missing3/extra2/replace2。残余为 9:15/9:16/9:20
   少量目标缺失或分支 voice，9:18/9:19 extra。9:17/9:22 虽有逐 rec mismatch
   （9:22 为 7/24、mismatch17、extra_rec17），但 AV-PLAY 语音序列与期望完全一致，
   属于同 voice 落到另一 rec 的错位，不是音频错误。**group10 全部 25 场已完成**
   （全量 359/482，group11 开始）：20/25 seq_equal、490/495 目标、560 native、
   0 违规；mismatch 5、no_rec 0、extra_patch_rec 0；语音序列仅 missing5。
   缺失为 10:12 nz120048、10:21/10:22 nz120195、10:24/10:25 26120005；前 3 条
   为已知 recvoice 冲突（2 rec_conflict + 1 native_key），后 2 条为路线/覆盖缺失。
   **group11 全部 17 场已完成**（全量 376/482，group12 开始）：17/17 seq_equal、
   341 目标全部命中、309 native、0 违规；mismatch 0、no_rec 0、extra_patch_rec 0；
   语音序列与期望完全一致。**group12 全部 17 场已完成**（全量 393/482，group13
   开始）：16/17 seq_equal、264/265 目标、589 native、0 违规；mismatch 1、
   no_rec 0、extra_patch_rec 0；语音序列仅 missing1。残余为 12:2 的 h2140129
   （chapter0406/rec1712，mixed rec 目标分支未播）。累计 393 场：322/393 seq_equal、
   9600/9742 目标、7058 native、0 违规；语音序列 missing50/extra36/replace21。
   **group13 全部 20 场已完成**（全量 413/482，group14 开始）：18/20 seq_equal、
   279/284 目标、1211 native、0 违规；mismatch 2、no_rec 3、extra_patch_rec 3；
   语音序列 missing2、无 extra/replace。**原 group13 重复「…………」问题已实测确认
   修复**：13:8 目标 33/33、seq_equal，总 AV-PLAY 33 条、`nz150001` 计数 0；
   13:7 目标 6/6、seq_equal。残余为 13:5/13:6 各缺 ho030010，以及 3 条已登记
   no_rec。**group14 全部 27 场已完成**（全量 440/482，group15 开始）：25/27
   seq_equal、258/261 目标、497 native、0 违规；mismatch 3、no_rec 0、
   extra_patch_rec 1；语音序列仅 missing2。残余为 14:24 缺少 26160003、14:26 缺少
   ma160146（chapter0506 目标行，路线/覆盖缺失）。**group15 全部 21 场已完成**
   （全量 461/482，group16 开始）：18/21 seq_equal、171/176 目标、637 native、
   0 违规；mismatch 5、no_rec 0、extra_patch_rec 2；语音序列 missing3。残余为
   15:18 缺少 my170188、15:20/15:21 缺少 33170001。**group16 全部 21 场已完成，
   全量 482/482 场**：15/21 seq_equal、328/338 目标、1121 native、0 违规；mismatch 9、
   no_rec 1、extra_patch_rec 2；语音序列 missing5/extra1/replace0。残余为 16:12
   （27180018 等已知问题）、16:2 缺 nr180015、16:20/16:21 缺 nz180247、16:3 extra
   nr180163、16:7 缺 nz180015。最终总量见第 10 节。
   主对比是 quiz10；quiz9 仅作历史基线。
   PSP 侧 voice id 来自已采集的 PSP VMC，不需要再跑 PSP。
7. PSP 声音来源为 **PSP VMC 台词 + voice id**，不是从 331 段 PSP 录音做音频指纹；
   如果要把“实际是否响”再提升一层，需要另做音频派生序列。

## 8. 文件

- 问卷：`_analysis/quiz10/index.html`
- 全量预填：`_analysis/quiz10/prefill.tsv`
- 逐章预填：`_analysis/quiz10/prefill_*.tsv`
- 答案：`_answer/quiz10/scene10_*.tsv`
- 运行时映射：`JPVoice.recvoice`、`JPVoice.map`
- 构建脚本：
  - `_analysis/quiz10_build.py`
  - `_analysis/build_recvoice_quiz10.py`
  - `_analysis/update_map_quiz10.py`
- 验证脚本：`_analysis/pc_psp_test/verify_quiz10_scene.py`
- quiz10 全量期望表：`_analysis/pc_psp_test/quiz10_expected_voice.tsv`
- 全量期望表构建脚本：`_analysis/pc_psp_test/build_quiz10_expected.py`
- quiz10 全量对比脚本：`_analysis/pc_psp_test/compare_voice_quiz10.py`
- 全量报告汇总脚本：`_analysis/pc_psp_test/summarize_quiz10_full.py`
- 当前 DLL：`JPVoice.dll`（SHA-256
  `723A6AF94740D2AD09388F030BDC54A812D718C60CF67A3E5D164C42130B0E30`）；
  修改前备份 `_analysis/JPVoice.dll.before-shortfix`
- 验证摘要：`_analysis/pc_psp_test/verify_quiz10.txt`
- 覆盖审计：`_analysis/quiz10/coverage_summary.tsv`、
  `_analysis/quiz10/no_rec_targets.tsv`、`recvoice_blocked_targets.tsv`
- 验证运行：
  - `pc_psp_test/runs/lastrec64_quiz10_test/`
  - `pc_psp_test/runs/quiz10_final_g1/`
  - `pc_psp_test/runs/quiz10_final_g1b/`
  - `pc_psp_test/runs/quiz10_final_g1c/`
  - `pc_psp_test/runs/quiz10_final_n10/`
  - `pc_psp_test/runs/quiz10_final_n13/`
  - `pc_psp_test/runs/quiz10_final_g14b/`
  - `pc_psp_test/runs/quiz10_final_g15/`
  - `pc_psp_test/runs/quiz10_final_g16/`
  - `pc_psp_test/runs/quiz10_fix15b/`（matcher 修复后 group15）
  - `pc_psp_test/runs/quiz10_fix13_8/`（matcher 修复后 group13）
  - `pc_psp_test/runs/quiz10_fix1_10/`
  - `pc_psp_test/runs/quiz10_fix14_16/`
  - `pc_psp_test/runs/quiz10_fix16_12/`
  - `pc_psp_test/runs/quiz10_fix10_11/`
  - `pc_psp_test/runs/quiz10_fix13_7/`
  - `pc_psp_test/runs/all_pc_quiz10/`（全量已完成）

## 9. 环境状态

全量 482 场重采已结束：PC 游戏已关闭；`JPVoice.ini` 已恢复 `verbose=0`、非只读；
PPSSPP 保持关闭状态。完成标记：`runs/all_pc_quiz10_FINISHED.txt`。

## 10. 全量验证结果（482 场）

最终对比见 `_analysis/pc_psp_test/报告_quiz10全量验证.md`；原始对照为
`voice_summary_all_pc_quiz10_quiz10.tsv`（主）和 `voice_summary_all_pc_quiz10_quiz9.tsv`
（历史基线）。

| 指标 | quiz10 主对比 | quiz9 历史基线 |
|---|---:|---:|
| 场数 | 482 | 482 |
| 可比场次 | 482 | 458 |
| `seq_equal` 场次 | 398 | 298 |
| 目标命中 / 目标 | 10636 / 10801 | 10365 / 10669 |
| mismatch | 152 | 292 |
| no_rec | 13 | 12 |
| 语音序列 missing / extra / replace | 62 / 37 / 21 | 203 / 310 / 20 |
| native 行 | 10524 | 0 |
| native AV-PLAY 违规 | **0** | 0 |

- PSP 对应 331 场：quiz10 267/331 `seq_equal`，目标 9863/10007，native 9245、违规 0。
- PC-only 151 场：quiz10 131/151 `seq_equal`，目标 773/794，native 1279、违规 0。
- quiz9 基线仅作历史对照；新策略下 native 行按设计静音，其 `seq_equal` 不代表
  quiz10 的期望。
- group13 原始问题已复核：13:8 目标 33/33、`seq_equal`，AV-PLAY 33 条，`nz150001`
  计数 0；13:7 目标 6/6、`seq_equal`。
- **全量验证后（2026-12-27 08:45）已完成 quiz10 语音包实装**：补齐 Ogg 7 条、
  FLAC 21 条新语音；需要的 9,572 条在两个包中均 100% 覆盖，旧条目逐字节保留。
  上述 482 场结果是在补包前跑的，映射/native 结论不变，但这 21 条实际音频当时
  未全部入包。详见 `_analysis/pc_psp_test/报告_quiz10语音包实装.md`。
- 残余以 `voice_residual_all_pc_quiz10.tsv` 和全量报告第 4 节为准；主要是分支 rec
  错位、已知 no_rec/recvoice 冲突、mixed rec，以及少量分支 voice/覆盖缺失。
