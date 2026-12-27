# PC/PSP 全部活动写真场景 BGM/语音对比测试 — 交接与设计

## 最新更新（2026-12-26 11:47）：quiz10 语音与 PC 原生语音策略

- quiz10 改用 PSP VMC（`_analysis/psp_pairs.tsv`）的台词和 voice id；PC 侧是当前
  quiz9 问卷的完整 64,685 行；旁白行不再误配目标。
- 原生策略：10,816 条 PC 原生行 / 6,908 个 `(chapter,rec)` 键，recvoice 全部写 `-`、
  map 写 `play=0`；旧 quiz9 的 147 条原生目标已删除；旧答案剩余 10,577 条全部映射到
  PSP（`old_miss=0`），另补 279 条 PSP-only 目标，合计 10,856（活动 10,801 + op 55）。
- 5 条因 PSP 文本改写而丢失的旧答案，用同 voice id 补回并通过实机验证：
  `0103 pc654/667/3804/3927/4049`。
- 预填严格唯一文本审计：PSP 场景内 0 条非原生漏填；2 条 PC-only 场景留空
  （`0102 pc1030`、`0106 pc2948`）。详见 `_analysis/quiz10/coverage_summary.tsv`。
- 运行时映射：`JPVoice.recvoice` 22,389 行；`JPVoice.map` 54,846 行。活动写真目标中
  10,736 条可由 recvoice 播放；52 条因 rec 冲突为 `-`；13 条无 rec。明细：
  `_analysis/quiz10/recvoice_blocked_targets.tsv`、`no_rec_targets.tsv`。
- **matcher 再修复（2026-12-26，新 `JPVoice.dll` SHA-256
  `723A6AF94740D2AD09388F030BDC54A812D718C60CF67A3E5D164C42130B0E30`）**：
  短纯标点若正好是本章游标的下一条记录也放行；加入 k>1 退回游标之前时尝试本行
  独立文本向前候选的保险。修改前 DLL 备份 `_analysis/JPVoice.dll.before-shortfix`。
- 新 DLL 实机：group13 scene8 **33/33，seq_equal**（`「？」` pc1612 修复）；
  group1 scene10 **62/62**（两条 `「！！」` 修复）；group14 scene16 **67/67**；
  group15 scene13 **voice 序列 52/52**（`「……失礼します」` 现在 rec385 my170077，
  旧 rec287 my170057 不再出现）；group16 scene12 **实际序列 104/105**（目标命中
  102/105，残余 `「水！　水汲んでこいっ！！」` / 无 rec 行）；group10 scene11 37 条
  native、0 违规、6/6；group13 scene7 59 条 native、0 违规、6/6。
- **全量 482 场重采与对比已完成（2026-12-27 01:39，run `all_pc_quiz10`）**：
  quiz10 主对比 482/482 场，398/482 seq_equal；目标 10636/10801 命中；mismatch 152、
  no_rec 13、AV-PLAY 语音序列 missing62/extra37/replace21；native 10,524 条，
  **AV-PLAY 违规 0 条**。PSP 对应 331 场中 267/331 seq_equal、目标 9863/10007；
  PC-only 151 场中 131/151 seq_equal。quiz9 历史基线可比 458 场，298/458 seq_equal、
  目标 10365/10669 命中、语音序列 missing203/extra310/replace20。全量报告：
  `_analysis/pc_psp_test/报告_quiz10全量验证.md`。环境已恢复（游戏关闭，
  `JPVoice.ini` verbose=0、非只读）。以下是逐组过程记录，最终以全量报告为准。
- **2026-12-27 08:45 quiz10 语音包实装**：全量验证后检查发现现有 pz 包缺 quiz10
  新语音（Ogg 7 条、FLAC 21 条）。已备份并安装补齐后的包：Ogg 10,083→10,090、
  FLAC 9,553→9,574；需要的 9,572 条在两个包中均 100% 覆盖，旧条目逐字节保留，
  21 条新条目两边均可解码。详情 `_analysis/pc_psp_test/报告_quiz10语音包实装.md`。
  注意：全量 482 场的映射/native 结论不变，但这 21 条的音频包在补包前不齐全。
  **group1 全部 50 场已完成**（全量 53/482，group2 已开始）：用 quiz10 期望表
  核对 37/50 seq_equal，1282 目标中 1271 命中，595 条 native、0 条 AV-PLAY 违规；
  mismatch 9、no_rec 2、extra_patch_rec 13。残余 scene 包括 1:7/1:11/1:12/1:14/
  1:29/1:30/1:31/1:32/1:34/1:35/1:39/1:44/1:46。1:11/1:12 是 13 条 no_rec 目标；
  1:7/1:14 是 mixed rec extra；1:31、1:46 还有重复文本/map 回退造成的额外 voice。
  9 个 mixed rec 清单 `_analysis/quiz10/mixed_rec_keys.tsv`（12 目标行 + 11 留空行）。
  **group2 全部 38 场也已完成**（全量 88/482，group3 已开始）：28/38 seq_equal，
  1201 目标中 1189 命中，700 条 native、0 条 AV-PLAY 违规；mismatch 7、no_rec 5、
  extra_patch_rec 9。残余包括 2:33/2:34 的 extra_only（期望 0 条、实际各 2 条旧 voice）、
  2:24/2:25/2:26/2:28 的目标缺失、2:13 的 mixed rec extra。**group3 全部 48 场也已完成**
  （全量 136/482，group4 已开始）：38/48 seq_equal、1512 目标中 1500 命中、
  672 native、0 违规；mismatch 12、no_rec 0、extra_patch_rec 9。残余包括
  3:10/3:11/3:12/3:17 目标或整场缺失、3:26 extra4、3:27 mismatch3、3:28/3:46/3:48
  目标缺失，3:20/3:45 额外 voice。**group4 全部 49 场也已完成**（全量 185/482，
  group5 已开始）：38/49 seq_equal、1507 目标中 1471 命中、680 native、0 违规；
  mismatch 36、no_rec 0、extra_patch_rec 25；AV-PLAY 语音序列合计 missing7/extra4/
  replace8。4:13 最重（77 目标、61 命中、mismatch16、extra_patch_rec14；按语音序列
  仅 missing1/extra1/replace4、seq_ratio 0.9351，长度相同，多数是同一 voice 落在另一
  分支 rec，并非听感错位）。4:11/4:12/4:28/4:29/4:31/4:33 也有少量 mismatch/extra。
  **group5 全部 45 场也已完成**（全量 230/482，group6 已开始）：38/45 seq_equal、
  1087 目标中 1065 命中、552 native、0 违规；mismatch 22、no_rec 0、extra_patch_rec 21；
  AV-PLAY 语音序列 missing3/extra3/replace1。**group6 全部 41 场也已完成**
  （全量 271/482，group7 已开始）：40/41 seq_equal、689 目标全部命中、718 native、
  0 违规；mismatch 0、no_rec 0、extra_patch_rec 1；语音序列 extra1。唯一残余 6:15
  是 mixed rec 的留空分支额外播出 kn030186。**group7 全部 20 场也已完成**
  （全量 291/482，group8 已开始）：16/20 seq_equal、550 目标中 541 命中、378 native、
  0 违规；mismatch 9、no_rec 0、extra_patch_rec 6；语音序列 missing4/extra1/replace3。
  残余为 7:11/7:13 各缺 1 个目标，7:15/7:16 少量分支 voice 差异。**group8 全部
  18 场也已完成**（全量 309/482，group9 已开始）：14/18 seq_equal、272 目标中
  267 命中、712 native、0 违规；mismatch 3、no_rec 2、extra_patch_rec 2；语音序列
  missing3/extra0/replace1。残余为 8:11/8:12 的 2 条 no_rec（my100075/a1100146，
  已在 no_rec_targets 清单）、8:15 的 my100173 未播（路线/覆盖缺失）、8:9
  a1100059→a1100091 分支 voice。**group9 全部 25 场也已完成**（全量 334/482，
  group10 已开始）：20/25 seq_equal、541 目标中 512 命中、593 native、0 违规；
  mismatch 29、no_rec 0、extra_patch_rec 28；语音序列 missing3/extra2/replace2。
  残余为 9:15/9:16/9:20 的少量目标缺失或分支 voice，以及 9:18/9:19 extra。注意
  9:17/9:22 虽有逐 rec target mismatch（9:22 为 7/24、mismatch17、extra_rec17），
  但 AV-PLAY 语音序列与期望完全一致，属于同一 voice 落在另一 rec 的错位，不是
  音频错误。**group10 全部 25 场也已完成**（全量 359/482，group11 已开始）：
  20/25 seq_equal、495 目标中 490 命中、560 native、0 违规；mismatch 5、no_rec 0、
  extra_patch_rec 0；语音序列仅 missing5、无 extra/replace。5 条缺失分别在
  10:12（nz120048）、10:21/10:22（nz120195）和 10:24/10:25（26120005）；
  前 3 条属已知 recvoice 冲突（2 rec_conflict + 1 native_key），后 2 条为路线/覆盖
  缺失。**group11 全部 17 场也已完成**（全量 376/482，group12 已开始）：17/17
  seq_equal、341 目标全部命中、309 native、0 违规；mismatch 0、no_rec 0、
  extra_patch_rec 0；语音序列与期望完全一致。**group12 全部 17 场也已完成**
  （全量 393/482，group13 已开始）：16/17 seq_equal、265 目标中 264 命中、589 native、
  0 违规；mismatch 1、no_rec 0、extra_patch_rec 0；语音序列仅 missing1。残余为
  12:2 的 h2140129（chapter0406/rec1712，mixed rec 目标分支未播）。**group13 全部
  20 场也已完成**（全量 413/482，group14 已开始）：18/20 seq_equal、284 目标中
  279 命中、1211 native、0 违规；mismatch 2、no_rec 3、extra_patch_rec 3；语音序列
  missing2、无 extra/replace。**原报告的 group13 重复「…………」问题已实测确认修复**：
  13:8 目标 33/33、seq_equal，总 AV-PLAY 33 条，`nz150001` 计数 0；13:7 目标 6/6、
  seq_equal。group13 残余仅为 13:5/13:6 各缺 ho030010，以及 3 条已登记 no_rec。
  累计 413 场：340/413 seq_equal、9879/10026 目标、8269 native、0 违规；序列
  missing52/extra36/replace21。**group14 全部 27 场也已完成**（全量 440/482，
  group15 已开始）：25/27 seq_equal、261 目标中 258 命中、497 native、0 违规；
  mismatch 3、no_rec 0、extra_patch_rec 1；语音序列仅 missing2。残余为 14:24
  缺少 26160003、14:26 缺少 ma160146（均为 chapter0506 的目标行，属路线/覆盖
  缺失）。**group15 全部 21 场也已完成**（全量 461/482，group16 已开始）：18/21
  seq_equal、176 目标中 171 命中、637 native、0 违规；mismatch 5、no_rec 0、
  extra_patch_rec 2；语音序列 missing3、无 extra/replace。残余为 15:18 缺少
  my170188、15:20/15:21 缺少 33170001。**group16 全部 21 场也已完成，全量 482/482**：
  15/21 seq_equal、338 目标中 328 命中、1121 native、0 违规；mismatch 9、no_rec 1、
  extra_patch_rec 2；语音序列 missing5/extra1/replace0。残余为 16:12（27180018 等
  已知问题）、16:2 缺 nr180015、16:20/16:21 缺 nz180247、16:3 extra nr180163、
  16:7 缺 nz180015。最终总量见顶部与 `报告_quiz10全量验证.md`。
- 环境已恢复：PC 游戏已关闭；`JPVoice.ini` 为 `verbose=0`、非只读；PPSSPP 保持
  关闭。`runs/all_pc_quiz10_FINISHED.txt` 已生成。
- 最终报告：`_analysis/pc_psp_test/报告_quiz10全量验证.md`；叙述报告
  `_analysis/pc_psp_test/报告_quiz10语音与原生策略.md`；验证摘要
  `_analysis/pc_psp_test/verify_quiz10.txt`。

## 最新更新（2026-12-26 10:20）：序章早期 BGM 对齐（第一句「うわっ！」起）

- 用户报告：PC 序章第 16 句 `要「うわっ！」` 时，PSP 开始播放 **track 9「それは当たり前の日々」**，
  PC 在这一句和下一句仍无声。
- 根因：PC 原脚本的 track1 在 rec3 因 1.5s stale 先放行、rec11 停止也先放行；原脚本 rec12 的
  track9 在 rec13 被序章逐行策略丢弃。序章旧注入表由 PS2 `op` 对齐，第一条 track9 在 rec110，
  因此 rec13 没有 track9。PSP 实机录音确认：母の手紙 track1 → 走廊停止 → 第一句「うわっ！」track9。
- 修复：
  - 新增 `_analysis/psp_bgm_prologue_sync.tsv`（3 条）：rec4 play track1、rec11 stop、rec13 play track9；
  - 新增 `_analysis/psp_bgm_prologue_pc_suppress.tsv`（4 条）：把原 PC 早期 cue
    `ip 2136/6612/7732/8204` 标为 `SUPPRESS_PC`，避免 stale 先放原曲或重复重启；
  - `bgm_event_policy.py` 新增 `apply_psp_prologue_sync()`，并把 4 条抑制并入 override 表；
  - 重生成后：序章注入 18 条（15 脚本对齐 + 3 PSP 实机），inject 总 350 条，override 1005 条；
    启动日志 `BGMPOLICY ov=1005 remap=46 inj=350 entry=345`。
- 实机验证（run `prologuefix_pc_test`）：
  - `prologue_early.raw.log`：`BGMINJ rec4 track1`、`rec11 stop`、`rec13 track9`；rec14/15 无 stop；
    `rec13.png` 画面为 `要「うわっ！」`；原 PC 早期 cue `act=1`，stale 为 `stale drop`。
  - `prologue_mid2.raw.log`（rec80–245）：rec110 stop+track9、rec157 stop、rec176/201 track2、
    rec222 track25、rec243 stop，与 PSP 时间线一致。
  - `verify_prologuefix.py` → `verify_prologuefix.txt` **RESULT: OK**；
    `verify_bgmfix/verify_injectsync/verify_rainfix/verify_entrycue` 仍为 **OK**。
- 新报告：`_analysis/pc_psp_test/报告_序章早期BGM对齐修复.md`。
- 当前环境：PC 游戏、PPSSPP 均已关闭；`JPVoice.ini` 恢复 `verbose=0`、非只读、
  `bgm=1/bgmdebug=1/newbgm=1/newvoice=1`。
- 未覆盖：本轮 PC 实机到 rec245；rec245 之后的序章行沿用既有对齐表；完整 331 场重采仍未完成。

## 2026-12-26 08:xx：注入表 track 字段索引全量修正

- 用户指出 `_analysis/bgm_runtime_inject.tsv` 的 `0304/631` 仍是 PS2 脚本字段 track23，要求修正所有类似错误。
- 根因：PS2/PSP BGM 脚本的 `track` 是 **CGame BGM 字段号（0-based）**，实际曲目号 = 字段号+1。
  `0304/631` 字段23实际是 **track24**；所有 `mode=0` 注入此前都低1首。
  运行时证据：`[0,0,24]` 设 CGame 字段24（实际 track25）；`read_bgmfield` 字段23 = track24。
- 修复：生成器新增 `ps_bgm_play_track(mode, track)`，对所有 `mode=0` 播放行统一+1；应用到活动写真事件
  与序章的 inject 构建（停止 mode2 不变）。重生成 `bgm_runtime_inject.tsv`：
  - 223 条 mode0 行 +1；2 条已由旧手工表固定为实际曲目的行（0304/631=24、0507/1177=6）保持；
  - 当前全部 **225 条 mode0 行**均满足“实际 track = 原始字段+1”，122 条停止行不变；
  - 序章播放行同步：字段8/1/1/24/26/9/17 → 实际 **9/2/2/25/27/10/18**。
  - DLL 不重编译；入口表已用 PSP 实测实际曲目，不在本次字段转换范围。
- 数据级验证（`audit_inject_vs_psp.py`）：218 条匹配场景的播放注入中，目标曲目在 PSP 序列中的行数
  从 **37/218** 提升到 **213/218**。余下5条：2条是 n=1 短音（9:5/12:11，原始 PSP summary 有该曲）；
  3条是内容差（2:31/3:42 的额外 track23、2:34 的额外3/缺17），不是字段索引差。
- 实机验证（run `injectfix_pc_test`）：
  - **7:11「樹の下にて」**：入口9 → 注入11、6，实际播放序列 **9,11,6** = PSP。
    日志 `runs/injectfix_pc_test/7_11.raw.log`。
  - **10:19「初めての喧嘩 あずさ分岐前」**：注入行为 **24,4,24,9**（PSP 入口9后的序列）；
    该场另有原 PC cue track10 的 `BGMQ stale` 泄漏（中段 stale PC 问题，不是注入字段错误），
    日志 `runs/injectfix_pc_test/10_19.raw.log`。
- 校验：`_analysis/pc_psp_test/verify_injectsync.txt` → **RESULT: OK**；
  `verify_bgmfix/verify_rainfix/verify_entrycue` 仍 OK。
- 新报告：`_analysis/pc_psp_test/报告_注入表全量字段索引修正.md`。
- 仍未解决：缺失/额外 cue 的内容差（如2:34缺17、1:3缺10）、中段 PC cue stale 泄漏、完整331场重采。
- 当前环境：PC 游戏已关闭；`JPVoice.ini` 恢复 `verbose=0`、非只读、`newbgm=1`、`newvoice=1`。

## 活动写真开场先播原曲修复（2026-12-26 08:xx）

- 用户报告 0102「傷の手当て」(6:1) 开场约 1s 先响原曲再切新曲。原因：PC 入口 cue 入队后，
  首句台词若超过 1.5 秒才到，`BgmFlushStale` 会提前放行原曲，随后 `BGMENTRY` 才切到 PSP 入口曲。
  自动化基线 6:1 首句 1.188 秒（未触发），复测 6:1 首句 1.891 秒（触发 stale pass），正好复现用户听感。
- 修复：新增 `_analysis/psp_bgm_entry_cue_remap.tsv`（45 条，57 个 SYNC_PS 场景）。把首句前的 PC 入口 cue
  按 `(chapter, pc_ip)` remap 到 PSP 实测入口曲。6:1 的 `ip=11388`：原 `a0=9` → `remap=26`。
  生成器合并旧表后运行期 `bgm_runtime_pc_remap.tsv` 共 **46 条**；DLL 不必重编译，启动日志 `remap=46`。
- 排除：`102/279504` 已由旧的共享冲突 remap 处理；`307/119520` 与 PC-only 10:21 共用，全局 remap 会误伤
  PC-only，故未改（10:22 仍可能在 1.5s stale 下先响原曲）。
- 实机：`entrycue_pc_test`（会话 `20261226_082721`，`--groups 6 --scenes 1`）。日志
  `runs/entrycue_pc_test/6_1.raw.log` 实测：`BGMCALL ip=11388 a0=9 queued=1 remap=26` →
  `BGMQ stale pass` → `BGMENTRY rec=0 want=26 cur=25 already`；`pc_bgm_parse` 开场状态为 26，无原曲 9。
  `verify_entrycue.txt` **RESULT: OK**。
- 边界：本修复只覆盖首句前的入口 cue。中段 common 场景 PC cue 若玩家停留超过 1.5 秒触发 stale，
  仍可能泄漏原曲（如 6:1 的 `102/15704`，本次自动测试中它在下一句被丢弃、未触发 stale）。
- 新报告：`_analysis/pc_psp_test/报告_开场原曲泄露修复.md`。
- 45 条 remap 的全场景用量已扫描（`check_entry_remap_usages.py`），无 PC-only/其他场景误伤。
- 当前：PC 游戏已关闭；`JPVoice.ini` 恢复 `verbose=0`、非只读、`newbgm=1`、`newvoice=1`。
- 完整 331 场重采仍未完成；6:1 入口问题已实机验证。

## 雨（光伸在学中）中段 BGM 修正（2026-12-25 23:xx）

- 场景 `0304/631`（PC 7:15「雨 光伸在学中」）的注入原为 PS2 脚本的 **track23「自鳴琴」**，
  PSP 实机主段是 **track24「おもいわずらい」**（PSP 7:15 录音：track9 1–15s、track24 49–336s，n=205/avg=0.747；
  track23 无可信 run）。已确认用户听感正确。
- 修复：`_analysis/psp_bgm_inject_sync.tsv` 增加 `0304/631 track 23→24`，重生成
  `_analysis/bgm_runtime_inject.tsv`；DLL 无需重编译。`psp_bgm_inject_sync.tsv` 现有 2 条覆盖：
  0507/1177 5→6、0304/631 23→24。
- 实机测试：`rainfix_pc_test`（会话 `20261225_230746`，`--groups 7 --scenes 15`）。
  PC 日志 `runs/rainfix_pc_test/7_15.raw.log` 实测 `BGMINJ rec=631 track=24`；play 序列 **9,24**；
  在 rec631 后读取运行中 `CGame+0x6DB4=23`（即 track24）。`verify_rainfix.txt` **RESULT: OK**。
- 新报告：`_analysis/pc_psp_test/报告_雨场景BGM修复.md`。
- PSP 7:15 尾部 337–338s 的 track29 判断为回到列表后的列表 BGM/转场尾音，不属于场景正片，未注入。
- 相关但未修：7:16「雨 光伸退学後」不显示 rec603/631，PC 仍缺 stop/24；属于该分支的 cue 对齐问题，
  如果用户需要再单独处理（见新报告第5节）。
- 当前环境：PC 游戏已关闭；`JPVoice.ini` 已恢复 `verbose=0`、非只读、`newbgm=1`、`newvoice=1`。
- 全量 331 场重采仍未完成；本场景已单独实机验证通过。

## BGM 入口同步修复（2026-12-25 22:27）

- PSP 实测入口已落表：`_analysis/psp_bgm_entry_sync.tsv`（255 行：252 `SYNC_PS` + 3 `SKIP_PC_ENTRY`）。
  另加 `psp_bgm_inject_sync.tsv`（0507/1177 注入 5→6）和 `psp_bgm_pc_remap.tsv`（0102/ip279504 10→27）。
  生成器 `_analysis/re/bgm_event_policy.py` 已应用；`bgm_runtime_entry.tsv` / `bgm_runtime_inject.tsv` 已重生成，
  新增 `bgm_runtime_pc_remap.tsv`。
- **可确认的 330/330 场入口全部对齐 PSP 实测入口**；6:11 的 PSP 录音没有可确认入口音轨，保留 `unknown_psp`。
  6:3（0102/161 CONFLICT，混合 PC-only）入口 9 仍与 PSP 9 一致，未改。
- 新 DLL 已部署：root `JPVoice.dll` 与 `_jp/out/JPVoice.dll` 一致，SHA-256
  `38DE2D9B19C0A37331375CDCFF53949105AFE7FE26F1E4BB37E9EFBBB4DA58C9`。
  启动日志：`BGMPOLICY ov=1001 remap=1 inj=347 entry=345 chapters=16 lines=41696`。
- 实机验证 11 场，入口全部命中：1:1、1:2、6:10、6:32、6:36、6:37、10:7、10:8、10:15、10:16、15:19。
  覆盖普通 uniform、带 PS cue、PSP 晚起、3 个共享入口冲突、PC remap、注入覆盖。
  汇总：`_analysis/pc_psp_test/reports/bgm_entry_fix_actual_verification.tsv`；
  原始日志：`_analysis/pc_psp_test/reports/targeted_bgm_entry_fix_logs/`。
- **完整 331 场重采未跑完**（约需数小时）。当前 `state/pc_checkpoint_bgmfix_pc_test.json` 有 151 个 seeded PC-only
  场 + 1:1/1:2/6:10/6:36 的新采集。续跑命令：
  ```powershell
  $py='C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
  & $py _analysis\pc_psp_test\pc_runner.py --run bgmfix_pc_test --groups 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
  ```
  跑完后用 `run_bgm_compare.py --pc-run bgmfix_pc_test --psp-run all_psp_test` 生成 331 场新明细。
- 新报告：`_analysis/pc_psp_test/报告_BGM入口修复.md`。
  `报告_全量.md` 顶部已标注其 BGM 表是 2026-12-25 21:25 修复前基线；语音部分未变且仍有效。
- 校验：`_analysis/pc_psp_test/verify_bgmfix.txt` → **RESULT: OK**（表级审计 + 11 场实机；全量 331 重采待续跑）。
- 当前环境：PC 游戏已关闭、PPSSPP 未运行、测试 job 已停止；`JPVoice.ini` 恢复 `verbose=0`、非只读。

> 全量基线时间：2026-12-25 21:26
> **全量测试已完成**：PC **482/482**、PSP **331/331**，两边 `failed` 均为空；watchdog 于 21:25:48 完成
> 分析/对比/报告/校验，`verify_all.txt` 为 **RESULT: OK**。
> - 最终 BGM（331 PS 对应场）：`ok` 17、`entry_mismatch` 264、`seq_mismatch` 49、`unknown_psp` 1、
>   `missing_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 **174/331**。
> - 最终语音：全部 482 场中 458 场 quiz9 可对比、**249 场 voice 序列完全一致**（PS 对应 139/311；
>   PC-only 110/147）；24 场 quiz9 无对应行。
> - 最终报告：`_analysis\pc_psp_test\报告_全量.md`；校验：`_analysis\pc_psp_test\verify_all.txt`。
> - 收尾：`JPVoice.ini` 已恢复 verbose=0 且非只读；PPSSPP 已关闭（21:22:30）；PC 游戏已关闭。
> - 0102 结果见 `_analysis\pc_psp_test\报告_0102.md`（PC 41/41、PSP 28/28；语音 27/38 可对比场一致）。
> - 过程中的 10:17 冻结/自动重试、组头签名、CMPTXT 短行等修复见下文 6.3–6.6。

## 0. 当前状态与直接续做入口

- **PC 0102 采集完成 41/41**，checkpoint：
  `_analysis\pc_psp_test\state\pc_checkpoint_0102_pc_test.json`；原始切片在
  `_analysis\pc_psp_test\runs\0102_pc_test\`。
- **PSP 0102 采集完成 28/28**，checkpoint：
  `_analysis\pc_psp_test\state\psp_checkpoint_0102_psp_test.json`；录音与 PNG/meta 在
  `_analysis\pc_psp_test\runs\0102_psp_test\`（`audio\` 为录音副本）。
- **全量 PC 运行（已完成 482/482）**：job `pwsh-2025` 于 2026-12-25 08:26 正常结束；run=`all_pc_test`，
  最后一次会话 `20261225_080559`，日志 `_analysis\pc_psp_test\runs\all_pc_test\session_20261225_080559.log`
  （此前 job `pwsh-1882/1986/2006/2014/2023`，历史会话见同目录 session_*.log）。
  - 历史：job `pwsh-1800` 跑到 group4 时因“场景首行无 REC2”被误判为 tile click failed，已修复并重启；
    job `pwsh-1868` 跑到 group5 时因组头签名二值阈值过严（同组 gray 2.27 / bz 6，但原要求 bz<=4）
    无法识别列表，已把 `head_same` 放宽为 `gray<=3.0 and bz<=8`；group16 又实测需要 bz<=10，
    现在统一放宽到 `gray<=3.0 and bz<=12`（下一近组的灰度仍在 5.4 以上）。
  - job `pwsh-1882` 在 15:8（挨拶弐，仅 5 行）触发 `INVALID capture`：该短场景只打了 `CMPTXT`、
    没有 `LINE`，旧 `validate_scene_text` 只看 `LINE`，误判为 0 覆盖；已让 `display_lines` 合并
    `LINE` + `CMPTXT`，并过滤掉事件列表标题/注释/组名等菜单文本。15:8 已验证通过并重采。
  - 进入 group16 时列表头部签名与存档差 gray=2.46 / bz=10，旧的 bz<=8 拒收；已放宽到 bz<=12，
    group16 正常进入。PC 最终 **482/482** 全部完成，failed 为空（16:18–21 于 08:26 完成）。
  - 16:15/16:16（长场景 700+ 次点击）首次采集中 text coverage 已 0.957，但首行检查
    `first_text_ok=False` 被拒；已把校验改为「首行通过且覆盖≥0.35」**或**「覆盖≥0.8」，
    重采后通过。REC2 hint 在这些 “夜” 场景会混入其它场景 rec（如 775），文本覆盖才是可靠判据。
  - **重要教训**：`_analysis\quiz9_all_obs\observe_driver.py` 末尾无保护地调用 `main()`；
    **不要 `import observe_driver`**，那会启动它自己的点击循环并抢焦点（2026-12-25 07:25 因此
    与 PC runner 互相抢点，16 入口卡住数分钟）。只读抓屏/判屏必须用
    `src=open(...).read().rsplit('main()',1)[0]` 后 `exec(compile(src,...), ns)` 加载函数，
    且不要调用 main；PC runner 本身即用这种方式加载。该事故已停止，重跑后 16:1 正常。
  - 它从 `pc_checkpoint_all_pc_test.json` 续跑；该 checkpoint 已 seed 0102 的 41 场，
    然后依次处理 group 1–16 的剩余 441 场。
  - 如中断，**重新执行同一条命令**即可续跑（会自动准备 INI/启动 StartJP）：
    ```powershell
    python _analysis\pc_psp_test\pc_runner.py --run all_pc_test --groups 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16 --interval-ms 180
    ```
- **PSP 全量运行（已完成 331/331）**：watchdog 于 2026-12-25 08:26 启动；attempt 2（会话
  `20261225_170337`）于 **21:21:46** 跑完，`PSP checkpoint done=331/331 failed=[]`；随后 watchdog
  自动完成 BGM 分析、全组对比、`报告_全量.md` 和 `verify_all.py`（21:25:48，RESULT: OK）。
  - 期间 10:17 的 PPSSPP 冻结已由 watchdog 自动重试解决（6.6）；最终 331 场全部完成，
    `runs\all_psp_test\audio\` 有 331 个音频副本，`analysis\` 有 331 套 timeline/summary。
  - 最终报告：`_analysis\pc_psp_test\报告_全量.md`；最终校验：`_analysis\pc_psp_test\verify_all.txt`。
  - 自动衔接 watchdog job `pwsh-1976` 已正常结束；如需重跑上述收尾，可重新执行
    `psp_bgm_analyze.py --run all_psp_test --force`、`run_all_compare.py`、`make_report_all.py`、
    `verify_all.py`。
  - 若要从头再采 PSP：PC 已关闭，PPSSPP 由 driver 启动：
    ```powershell
    $py='C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
    & $py _analysis\pc_psp_test\psp_driver.py --run all_psp_test --groups 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
    ```
- **PSP 参考图**：全部 17 个 PSP 组、39 页的 group_list 参考图已用
  `capture_psp_group_refs.py` 采集到 `refs\group_list__r{row}c{col}p{page}.png`
  （共 39 个新文件；旧的 6 个 g6/g8 文件保留）。17 组全部识别为 `group_list`，无误判。
  参考图生成时矩阵位置按 `psp_manifest.tsv` 的 row/col 用 wrap 方式导航；请勿手工改文件名。
- **报告**：
  - **全量报告** `_analysis\pc_psp_test\报告_全量.md`（78 KB，含 331 BGM 明细、482 语音汇总、分组表、发现/局限）
  - **全量校验** `_analysis\pc_psp_test\verify_all.txt`（RESULT: OK）
  - 全量 BGM 合并明细 `_analysis\pc_psp_test\reports\bgm_detail_all_groups.tsv`（331 行）
  - 全量语音明细/汇总 `_analysis\pc_psp_test\reports\voice_detail_all_pc_test.tsv`、`voice_summary_all_pc_test.tsv`
  - 0102 总报告 `_analysis\pc_psp_test\报告_0102.md`
  - 0102 明细 `_analysis\pc_psp_test\reports\*_0102_pc_test.tsv`
  - 0102 PSP 音轨序列 `_analysis\pc_psp_test\runs\0102_psp_test\analysis\psp_bgm_sequences.tsv`
- **环境状态（2026-12-25 21:26，最终）**：
  - PC 游戏、PPSSPP 均已关闭；`PAUSED` 不存在；所有测试/收尾后台 job 均已结束。
  - `JPVoice.ini` 已恢复 **verbose=0、非只读**；`bgm=1`、`bgmdebug=1`、`newbgm=1`、`newvoice=1` 保持。
  - `control.py` 的全局热键监听已在收尾时停止；需要暂停功能时重新运行
    `python _analysis\pc_psp_test\control.py`（Ctrl+Alt+P）。
  - 最终 `verify_all.txt` 为 **RESULT: OK**，报告为 `报告_全量.md`。
- **如需重跑/继续**：
  - 不要重跑已完成的 PC/PSP 全量；直接查看 checkpoint 与最终报告。
  - 若要从头重做 0102 或某一场，从对应 checkpoint 删掉该 key，再运行相应 runner；
    失败/错场景的归档在 `_analysis\pc_psp_test\rejects\`（其中
    `0102_psp_test_psp_badrun_wrongpage` 是页选择 bug 时误采的 6:17/6:32/6:33，勿用）。
  - 重新生成全量报告的收尾命令：
    `psp_bgm_analyze.py --run all_psp_test --force`、`run_all_compare.py`、
    `make_report_all.py`、`verify_all.py`。
  - 不要直接 `import observe_driver`（见上面的教训）。

## 1. 范围

- 活动写真场景（AWA），以 `_answer\scene_match.tsv` 和 `_analysis\quiz9_all_obs\scene_list.json` 为准；不是主线章节画面。
- `scene_list.json`：16 组、482 个 PC 活动写真场景；331 个在 PS/PSP 有对应，151 个 PC-only。
- 0102 = PC 组 6「要＆幹彦」：41 场，其中 28 场 PS 对应（1-18、32-41）、13 场 PC-only（19-31）。
- PSP 有 17 组；PC 组 6 合并了 PSP「要＆幹彦」（38 场）和「要＆誠司」（22 场）。
  - PC 6:9/10/18 在 PSP 的 `要＆誠司`（矩阵第 8 行第 1 列），其余 25 场在 `要＆幹彦`（第 7 行第 1 列）。
  - 正确映射已写入 `_analysis\pc_psp_test\psp_manifest.tsv`。
- 语音基准：`_answer\quiz9\scene9_XXXX.tsv`（无括号文件是最终答案）。
- BGM 基准：PSP 实机（PPSSPP）录音；**不再测试 PS2/PCSX2**。

## 2. 关键数据文件

| 文件 | 用途 |
|---|---|
| `_answer\scene_match.tsv` | PC/PS 活动写真场景配对。 |
| `_analysis\quiz9_all_obs\scene_list.json` | 482 场 PC 的分组、标题、导航几何、头部签名。 |
| `_analysis\quiz9_all_obs\scene_lines.tsv` | 每场显示行：`chap, scene_idx, scene_title, pair, pc_no, rec, text...`。 |
| `_answer\quiz9\scene9_XXXX.tsv` | quiz9 最终答案；按实际 `chap` + `pc_no` 连接。 |
| `_analysis\pc_psp_test\manifest.tsv` | 482 PC 场 + quiz9 期望语音连接。 |
| `_analysis\pc_psp_test\manifest_0102.tsv` | 0102 的 41 场。 |
| `_analysis\pc_psp_test\psp_manifest.tsv` | PC 场 → PSP 实际分组/场景/页/格/矩阵行列。 |
| `_analysis\psp_voices\*.wav` | PSP BGM 原始素材（双 loop）。 |
| `_analysis\tmp_bgm_pc\01..30.wav` | PC 单 loop BGM 模板。 |
| `_analysis\PPSSPP操作方式.md` | PPSSPP 启动路径、键位、存档。 |

### 2.1 语音连接要点

- 语音对比不要求匹配 quiz9 的 `scene` 名称，直接用 `(chapter, pc_no)` 连接。
  `scene_lines.tsv` 的 `chap` 是实际观测章号（不一定是组章）；组 1–5 有些 END/最終対決场景观测章是 102。
- 有 12 行 `ps_vid` 非空但没有 `rec`（0102 当前未遇到影响）。
- **REC2 是补丁文本匹配结果，不是场景身份真值**：短行可能完全匹配不到；跨场景重复文本可能匹配到别的场景。
- 语音真值看 `AV-PLAY` 的 voice id（不是 REC2 的 `vid=` 提示）。
  **注意（2026-12-25 修正）**：并非所有活动写真场景都只有补丁语音。0102 的 group6 确实全部是
  `AV-PLAY`；但 group13（抱月＆憲実，chapter 0407）的“幹彦”等场景原版 PC 本来就有原生语音，
  日志里大量 `PC`/`PV`（如 `ho150xxx`、`nr150xxx`），并且补丁对重复的 `「…………」` 行还会
  发出 `NATSTOP-PREV` 停掉原生语音。因此全量对比必须区分：
  1. 补丁 `AV-PLAY` 的实际播放序列；
  2. 原版 `PC`/`PV` 原生语音（保留原声时它们是合法差异，不算漏播）；
  3. 补丁在重复文本上回退到 `nz150001`（chapter 0407 的已确认缺陷，见 6.3）。
  当前 `compare_voice.py` 的 `actual_seq` 只取 `AV-PLAY`，`ok_native` 只统计原生 id 恰好等于
  quiz9 期望 id 的情况；因此 group13 的 `mismatch` **不是**“原生语音等于期望”的误报，
  而是补丁确实用 `nz150001` 替代了变化的期望 id。

## 3. 测试方法

### 3.1 PC 侧

- 必须通过 `StartJP.exe` 启动（直接运行 `Bara_re.exe` 无插件/无日志）。
- 测试 INI：`verbose=1,bgm=1,bgmdebug=1,newbgm=1,newvoice=1`；为避免标题界面把 `verbose` 写回 0，runner 会在**游戏未运行时**修改 INI 并设为只读。
- PC runner：`_analysis\pc_psp_test\pc_runner.py`
  - 复用 `observe_driver.py` 的导航；每次合成鼠标点击前检查 `PAUSED`。
  - 每次点击前若游戏不在前台，用 AttachThreadInput + Alt 方式强制切回游戏（否则点击会丢到 Chrome/终端）。
  - 游戏未运行时自动启动 `StartJP.exe`（`--no-launch` 可禁止）。
  - 场景身份校验以**实际显示文本**为准（与 `scene_lines.tsv` 的该场期望文本比较）；`REC2` 范围只作诊断。
  - **短行校验（2026-12-25 修复）**：极短场景有时只出现 `CMPTXT`、没有 `LINE`（如 group15
    15:8 挨拶弐 5 行），旧校验读取 `LINE` 得到 0 覆盖；现在 `display_lines` 合并
    `LINE` + `CMPTXT`，并排除事件列表中的场景标题/注释/组名等菜单文本，避免把列表文字当对白。
    - 例：6:17 首行「ただいま帰りました」的 REC2 会匹配到 6:4 的 rec209；但显示文本确实是 6:17，应判有效。
  - **进场检测（2026-12-24 22:32 修复）**：有些场景开头几行补丁匹配不到 REC2（如 group4 追跡），原逻辑只看 REC2 会在 8s 后误判 `tile click failed`，随后 goto_grid 把整场点完，浪费数分钟并可能触发失败累积。现在只要日志出现 `LINE` 或 `REC2/REC2B` 即算进场，且等待延长到 15s；成功场景仍由末尾文本覆盖率校验兜底。
  - **组头签名容差（2026-12-24 23:52 修复）**：进入 group5 列表时实测同组签名 gray=2.27、bz=6，但 `observe_driver.head_same` 原要求 bz<=4，导致列表被误判为 story 并反复重进组。runner 现在用 `head_same_relaxed`：`gray<=3.0 and bz<=8`；当时其它组的最近灰度差为 5.42，仍能区分。
  - 输出每场 `.raw.log` / `.events.tsv` / `.meta.json`，完整原始日志另存 `raw_before_*`、`raw_after_*`。
- PC BGM 实际状态解析：`_analysis\pc_psp_test\pc_bgm_parse.py`
  - `parse_raw()`：`BGMCALL` 入队、`BGMQ stale pass/applied`、`BGMENTRY want apply`、`BGMINJ mode track`；同 rec 多事件折叠为最终状态。
  - `parse_orig()`：把所有 `BGMCALL a0` 当作 `newbgm=0` 时的原版曲目流（仅诊断用）。
  - `BGMCALL a0` / `BGMENTRY want` 是 BGM 曲目号；`want=0` 或 `a0=-1` 表示停止。

### 3.2 语音对比

- `_analysis\pc_psp_test\compare_voice.py`
  - 保留按 REC2 `rec` 连接的 `ok/mismatch/extra` 列，但**会被 REC2 错配误导**。
  - **权威结果看 `seq_*`**：期望序列 = quiz9 该场 `ps_vid` 非空行（按脚本顺序）；实际序列 = 日志 `AV-PLAY` voice id 顺序；`difflib` 比出 missing/extra/replace。
  - 例如 6:12 的 kn030178 实际在 rec655 播放但期望 rec656；按 rec 会误报，按 voice 序列则算命中。
  - 汇总新增 `quiz9_rows` 列（该场 quiz9 连接行数）；`quiz9_rows=0` 时 `seq_status=no_quiz9`，
    不参与一致率统计。manifest 中 **24/482 场**为 `quiz9_rows=0`（20 场 PS 对应 + 4 场 PC-only）。
- 0102 结果（quiz9 可对比 38 场，27/38 场相等；另 3 场 quiz9 无行：24、27、33）：
  差异场 1、9、12、15、17、18、20、32、35、38、40。
  - 短行无 REC2/无语音；跨场景重复文本错配；quiz9 空白但补丁有语音（6:15）；6:38/6:40 还有 replace。

### 3.3 PSP 侧（PPSSPP）

- 程序 `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`，ISO `E:\bara psp ps2\baraPSP.ISO`；
  全开存档 `C:\Users\Cecil\OneDrive\文档\PPSSPP\PSP\SAVEDATA\ULJM05802SYS`。
- 键位：Circle=`X`、Cross=`Z`、Square=`A`、Triangle=`S`、方向键、L=`Q`、R=`W`、Start=`Space`。
- 音频录制：`PostMessage(hwnd, WM_COMMAND=0x0111, 40167, 0)`；输出在
  `C:\Users\Cecil\OneDrive\文档\PPSSPP\PSP\AUDIO\ULJM05802_YYYY-MM-DD_HH-MM-SS.wav`。
  开始在进入场景之前；driver 在场景结束停止并把 wav 复制到 `runs\<run>\audio\`。
  **2026-12-25 优化**：复制到 D 盘并核对大小一致后，driver 会删除 C 盘/OneDrive 下的原始录音
  （meta 里 `audio` 指向 run 目录副本，`audio_original` 记录原路径，`audio_original_deleted` 记录是否删除）。
  这样 331 场不会把 C 盘和 OneDrive 塞满；`--no-copy-audio` 时不会删原文件。已清理 0102 的 28 个已复制原件。
- **窗口**：driver 每次启动后把 client 调为 **1440x810**（16:9）。参考图必须用同一尺寸采集。
- **输入语言**：`psp_win.Input` 用 `WM_INPUTLANGCHANGEREQUEST` 把 PPSSPP 窗口线程切到
  US 键盘布局（`00000409`），避免中文 IME 吞字母键。**不要**在每次按键/截图后狂发 Shift；
  之前那样做导致 6:5 停在同一条（200 次按键无效）。切换后 `GetKeyboardLayout` 应为 `0x4090409`，且不再出现 `CiceroUIWndFrame` 候选窗。
- 屏幕识别 `_analysis\pc_psp_test\psp_screens.py`：
  - 把截图缩成 64x36 灰度归一化向量，与 `refs\*.png` 做最大余弦相关；不匹配任何菜单则视为 `scene`。
  - 当前 refs：`notice`、`opening`、`title`、`title_menu`、`furoku`、`matrix`、`group_list`（全部 17 个 PSP 组、39 页；`r{row}c{col}p{page}` 命名；另有旧 g6/g8 6 张）。
  - 重新采参考：`_analysis\pc_psp_test\_psp_capture_ref.py <kind> [tag]`（需 PPSSPP 停在该画面）。
- **PSP 导航关键结论（已实测）**：
  1. 矩阵方向键**会循环**（上从 row1 到 row8；左同理）。`select_matrix_group` 用记录的 `matrix_pos` 做
     `(row-cr)%8`、`(col-cc)%6` 移动；**不要**用 Up×10/Left×10 归位。
  2. 从矩阵按 Cross 回到 付録（furoku），再 Circle 重进 活動写真，矩阵光标会重置到 row1 col1。
  3. 事件列表的**光标会循环**；但 **Cross→matrix→Circle 重进同一组会把光标重置到 slot 0**。
  4. **重进同一组会记住上次页码**！所以 `goto_page_slot` 在重进后先按 **L×10**（L 在第 1 页会停住），
     再按 R×(page-1)。之前只重进不复位页码，导致 6:17/32/33 误进第 3/4 页的场景（已移入 rejects）。
  5. 付録菜单也循环；首次启动光标在左上（画廊），Down+Right=活動写真。`furoku_ready` 记录是否已选到活動写真。
  6. R 在最后一页会停住（不循环）；L 在第一页会停住。
- 启动/引导：driver 默认自动关闭并重启 PPSSPP，然后按 `notice → opening/title → title_menu → 付録 → 活動写真 → matrix` 自动到达矩阵。
  `--use-current` 使用现有 PPSSPP，但其矩阵位置/付録光标状态未知，需人工确认或不用。
- 场景推进：进入后先等 `entry_wait`（4s）保留入口 BGM；之后每个 Circle 后轮询约 0.95s 检测是否回到菜单（避免最后一行后再点进下一场）。
  场景结束返回 group_list；checkpoint 每场原子写。
- 暂停：driver 的每次合成键/鼠标/音频切换前检查 `PAUSED`；暂停期间等待。
- 0102 PSP 采集：28/28 完成。6:9（誠司登場）204 次、6:40 272 次等长场景正常完成。
- **全量时间预估**：0102 的 28 场共 1727 次输入、耗时 26 分钟（约 0.95s/次）；331 场 PS 对应的
  PC 行数合计 38,476，按相近比例预计 **10 小时左右**（group13 的长场景可能更久）。
  这个等待是为了让每段 BGM 有足够时长被 5s chroma 窗口识别；不要为了省时间把
  `advance_scene_to_list` 的 0.95s 轮询大幅缩短，否则会漏掉短 BGM 段/误入下一场。
  进程可随时中断后按 checkpoint 续跑；机器重启/上下文断开后重新执行同一命令即可。

### 3.4 BGM 分析/对比

- `bgm_lib.py`：PC 模板 01..30.wav → 11025Hz mono、4096 FFT/2048 hop、帧内去均值归一化 chroma；
  窗口 W=27 帧（约 5.0s），取每首曲子的最大余弦；score≥0.55 且 margin≥0.04 为 confident。
- `psp_bgm_analyze.py`：从 checkpoint 的 meta 取 wav/enter_offset，生成 `analysis\6_N_timeline.tsv`、
  `6_N_summary.json` 和汇总 `psp_bgm_sequences.tsv`；`runs()` 合并连续同曲。
- `compare_bgm.py`：读 PC checkpoint 的 raw log 和 PSP checkpoint/analysis，输出 BGM 明细/汇总；
  `pc_full` 是当前补丁实际；`pc_orig_full`/`pc_orig_play_seq` 是 PC 原脚本 cue 诊断；`psp_runs` 是 PSP 音轨识别。
- 局限：
  - 5s 窗口可能漏掉很短的曲目；6:11 无声/弱音未识别出 confident 曲目，记 `unknown_psp`。
  - PSP 侧停止/静音（PC 的 state 0）未独立判定，只比较曲目序列；PC 的 stop 仍列在 `pc_full`/`pc_orig_full` 中。
  - 入口处的菜单/转场 BGM 可能产生 1 个窗口的短暂误识别（如 track19）；compare 默认过滤 `n<2` 的短 run。

## 4. 暂停/继续热键

- 全局热键 `Ctrl+Alt+P`，由 `_analysis\pc_psp_test\control.py` 监听；翻转 `_analysis\pc_psp_test\PAUSED` 并写 `control.log`。
- PC runner 与 PSP driver 的所有合成输入前检查 `PAUSED`；暂停期间只等待、不发输入。
- `control.py` 在重启会话/机器后要重新启动（`python _analysis\pc_psp_test\control.py`）。
- 手动校准脚本 `_psp_nav.py` 不检查暂停，仅在人工操作时使用，不要和批量运行同时用。

## 5. 常用命令

```powershell
$py='C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'

# 热键监听（若未运行）
python _analysis\pc_psp_test\control.py

# PC 续跑（自动准备 INI/启动 StartJP）
python _analysis\pc_psp_test\pc_runner.py --run 0102_pc_test --groups 6 --interval-ms 180

# PC 语音对比（权威看 seq_equal / seq_ops）
& $py _analysis\pc_psp_test\compare_voice.py --run 0102_pc_test --group 6

# PC BGM 实际状态/原脚本 cue 解析
& $py _analysis\pc_psp_test\pc_bgm_parse.py

# PSP 0102 采集（自动重启 PPSSPP；refs 需覆盖目标组）
& $py _analysis\pc_psp_test\psp_driver.py --run 0102_psp_test --groups 6

# PSP 音轨分析与 PC/PSP BGM 对比
& $py _analysis\pc_psp_test\psp_bgm_analyze.py --run 0102_psp_test --force
& $py _analysis\pc_psp_test\compare_bgm.py --pc-run 0102_pc_test --psp-run 0102_psp_test --group 6

# 重新生成 0102 Markdown 报告
& $py _analysis\pc_psp_test\make_report_0102.py

# 查看全量进度（按 PC 组统计 PC/PSP 已完成数）
& $py _analysis\pc_psp_test\status.py --pc-run all_pc_test --psp-run all_psp_test

# 全量 PC/PSP 完成后生成 Markdown 总报告
& $py _analysis\pc_psp_test\make_report_all.py

# 校验全量数据是否真的齐全（read-only，写 verify_all.txt）
& $py _analysis\pc_psp_test\verify_all.py
```

## 6. 0102 最终结果

### 6.1 BGM（28 场 PS 对应）

- 当前补丁 PC vs PSP 实机：`ok` 1（6:3）、`entry_mismatch` 24、`seq_mismatch` 2（6:17、6:39）、`unknown_psp` 1（6:11）。
- **诊断**：忽略补丁的 PS2 入口同步，直接看 PC 原脚本 `BGMCALL` 曲目序列（去 stop），
  与 PSP 音轨序列一致 **17/28 场**。
  - 一致的例子：6:2（9）、6:4（9→10）、6:5（10）、6:7（9）、6:8（9→10）、6:10（10→9）、6:13/14/15（9）、
    6:16（11）、6:17（9→10）、6:32（10→11）、6:33（9）、6:35（9）、6:38（9→12→9）、6:41（2）。
  - 说明当前 `bgm_runtime_entry.tsv` 的 PS2 同步经常把原本接近 PSP 的 PC 原曲改成 25 等错误曲目
    （例：6:2 原 9→补丁 25；6:4 原 9→10→补丁 25→9；6:5 原 10→补丁 25）。
  - 但 PC 原曲也不完全等于 PSP：6:1、6:6、6:9、6:11、6:12、6:18、6:34、6:36、6:37、6:39、6:40 等仍有差异，
    需要按 PSP 逐场校正/补注入，不能一刀切。
- PSP 入口轨道摘要见 `报告_0102.md` 的表格；PSP 使用了 26、9、10、18、27、24、23、20、22、1、2、3、12、25 等更丰富的曲目。

### 6.2 语音（41 场）

- 期望有音 685 条，实际 AV-PLAY 678 条；按 voice id 顺序 **27/38 场完全相等**
  （41 场中 38 场 quiz9 可对比，24/27/33 三场 quiz9 无对应行；旧的 30/41 把无参考场当作相等）。
- 差异场：1、9、12、15、17、18、20、32、35、38、40。
  - 短行漏播：6:1 rec5/68、6:9 rec415、6:12 rec645/667、6:18 rec750、6:20 rec2345、6:32、6:35 等。
  - 跨场景重复文本错配：6:17 前三行（rec209/211/435，播 kn030062/11030001/kn030113，期望 kn030192/11030005/kn030193）；6:38/6:40 有 replace。
  - quiz9 空白但补丁播了音：6:15 rec676/679/689 播 kn030184/185/186（quiz9 空）；需确认 quiz9 缺数据还是补丁多播。
- 结论：语音问题不是“整体错”，而是集中在短行/重复文本/quiz9 空白三类；应按这三类分别修匹配器和核对 quiz9。

### 6.3 全量中间发现：group13（抱月＆憲実，chapter 0407）语音大面积不匹配

- 采集：PC 20/20 已完成；scene13 等长场景（幹彦，460 行）单场约 4–5 分钟，全部正常结束。
- quiz9 期望：282 条有声；实际 `AV-PLAY` 共 208 条；按 rec 统计为命中 147、mismatch 132、
  无 rec 3、额外补丁 rec 19；按 voice 序列仅 4/20 场完全一致（全部是原本无有声行的场景）。
- 根因（已核对原始日志，**不是** `compare_voice.py` 没算原生语音）：
  - chapter 0407 有大量重复文本 `「…………」`；补丁的 REC2 文本匹配在这些行上回退到
    `chap=407 rec=0 vid=nz150001`，随后 `AV-PLAY nz150001`。6 个 `幹彦` 场景各自只记录到
    1 次或 7 次 AV-PLAY，且全部是 `nz150001`（18 条期望的 13/15/17 场缺 11 条）。
  - quiz9 期望这些行各有不同的 PS 语音（如 `nz150124`、`nz150127`、`h1150175`、
    `nz150161`…）；实际只有 `nz150001`，所以 `seq_ops` 表现为 replace。
  - 原版 PC 这些场景本来就有原生语音（`PC`/`PV`，如 `ho150037`、`nr020004`），补丁的
    `NATSTOP-PREV` 会停掉原生语音再播 `nz150001`。因此这不是“原生语音等于 quiz9”的误报，
    而是重复文本匹配缺陷，影响了 `幹彦`（13:12/13/14/15/16/17）、`出会い`(13:7)、
    `その後の二人`(13:18)、`エンディング`(13:19/20) 等场景。
  - 其它非重复行命中正常（147 条 ok）；后续修复方向是给重复文本匹配加**场景/顺序约束**
    （不能只按文本全局取第一条），或对 `nz150001` 回退加保护。
- 复核命令：
  ```powershell
  & $py _analysis\pc_psp_test\compare_voice.py --run all_pc_test --group 13
  ```

### 6.4 全量语音结果（最终）

- 全部：458 场 quiz9 可对比，**249/458 场 voice 序列完全一致**（24 场 quiz9 无行）；
  序列差异合计：缺失 453、额外 233、replace 期望 254 条。
- 拆分：**PS 对应 331 场中 311 场可对比、139/311 一致**（缺失 428、额外 129、replace 254）；PC-only
  151 场中 147 场可对比、110/147 一致（缺失 25、额外 104）。PC-only 没有 PSP BGM 参考，但 quiz9
  仍可能给出期望语音。
- PS 对应各组的 seq_equal 场次/可对比场次：
  g1 9/32、g2 13/25、g3 17/34、g4 13/28、g5 9/27、g6 17/27、g7 8/11、g8 5/9、
  g9 14/21、g10 10/16、g11 8/11、g12 5/8、g13 0/14、g14 5/14、g15 5/17、g16 1/17。
- 结论：这不只是 0102 的短行问题；映射/原生语音替换在 group1–5、13–16 都大范围不一致。
  g13 已定位为重复 `「…………」` 回退 `nz150001`（6.3）；g14–16 的差异集中在 `my/mn/...` 与
  `nz180xxx` 等不同 voice 族，且很多期望行没有 AV-PLAY；需要按“原生 PC 语音是否应保留/是否应被
  PS voice 覆盖”进一步分类。
- 诊断数据：按 REC2 rec 连接，有 147 条期望有声行只记录到原版 `PC`/`PV` 语音、没有 `AV-PLAY`
  （另 669 条在该 rec 既无 AV-PLAY 也无原生记录，但该统计受 REC2 错配影响，只能作线索）。
  `actual_seq` 只计 `AV-PLAY`，所以“保留原声”会表现为 mismatch；最终报告已同时给出局限说明。

### 6.5 PSP 采集过程验证（最终）

- group1 `要＆あずさ` 32/32 PS 对应场已采完；BGM 对比：`ok` 4、`entry_mismatch` 19、
  `seq_mismatch` 9、`unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 16/32。
- group2 `要＆抱月` 25/25 已采完；BGM 对比：`ok` 2、`entry_mismatch` 16、`seq_mismatch` 7、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 15/25。
- group3 `要＆真弓` 35/35 已采完；BGM 对比：`ok` 1、`entry_mismatch` 19、`seq_mismatch` 15、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 14/35。
- group4 `要＆光伸` 33/33 已采完；BGM 对比：`ok` 2、`entry_mismatch` 30、`seq_mismatch` 1、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 13/33。
- group5 `要＆憲実` 29/29 已采完；BGM 对比：`ok` 7、`entry_mismatch` 13、`seq_mismatch` 9、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 15/29。
- group7 `あずさ＆抱月` 14/14 已采完；BGM 对比：`ok` 0、`entry_mismatch` 11、`seq_mismatch` 3、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 4/14（这一组原脚本本身也较差）。
- group8 `あずさ＆真弓` 13/13 已采完；BGM 对比：`ok` 0、`entry_mismatch` 12、`seq_mismatch` 1、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 9/13（原脚本较接近 PSP，但被入口同步覆盖）。
- group9 `あずさ＆光伸` 21/21 已采完；BGM 对比：`ok` 0、`entry_mismatch` 21、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 16/21（入口全被入口同步覆盖；后续序列一致）。
- group10 `あずさ＆憲実` 18/18 已采完；BGM 对比：`ok` 0、`entry_mismatch` 18、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 7/18（入口全被入口同步覆盖；后续序列一致）。
- group11 `抱月＆真弓` 11/11 已采完；BGM 对比：`ok` 0、`entry_mismatch` 11、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 5/11（入口全被入口同步覆盖；后续序列一致）。
- group12 `抱月＆光伸` 9/9 已采完；BGM 对比：`ok` 0、`entry_mismatch` 9、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 4/9（入口全被入口同步覆盖；后续序列一致）。
- group13 `抱月＆憲実` 14/14 已采完；BGM 对比：`ok` 0、`entry_mismatch` 14、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 8/14（入口全被入口同步覆盖；后续序列一致）。
- group14 `真弓＆光伸` 15/15 已采完；BGM 对比：`ok` 0、`entry_mismatch` 14、`seq_mismatch` 1、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 14/15（原脚本几乎完全接近 PSP，但入口同步覆盖）。
- group15 `真弓＆憲実` 17/17 已采完；BGM 对比：`ok` 0、`entry_mismatch` 16、`seq_mismatch` 1、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 9/17。
- group16 `光伸＆憲実` 17/17 已采完；BGM 对比：`ok` 0、`entry_mismatch` 17、`seq_mismatch` 0、
  `unknown_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 8/17。
- **最终汇总（331 场）**：`ok` 17、`entry_mismatch` 264、`seq_mismatch` 49、`unknown_psp` 1、
  `missing_psp` 0；PC 原脚本 `BGMCALL` 与 PSP 一致 **174/331**。group1–5、7–16 均以入口同步覆盖
  为主，无音频采集失败；group6 的 28 场由 0102 seed。
- PSP 列表 page1→page2→page3、以及 group1→…→group16 的矩阵行/列切换均已实测正常；
  音频副本删除原件已在全部组验证（C 盘 AUDIO 不积累）。
- `reports/bgm_detail_all_groups.tsv` 已由 watchdog 在 331 完成后合并（331 行），
  `报告_全量.md` 已生成，`verify_all.txt` 为 RESULT: OK。

### 6.6 采集冻结与自动重试（2026-12-25 17:03，group10）

- 16:41 进入 10:17「一方その頃」；屏幕在「憲実「……ああ」」冻结，Circle 输入 1100+ 次仍不前进；
  连续 2 秒截图 `mad=0/changed_px=0`，PPSSPP 在前台，判定为游戏/模拟器冻结而非焦点丢失。
- 为避免等到 `max_inputs=2500` 才失败，只杀了 PSP driver（PID 31136）；watchdog 记录
  `attempt 1 rc=4294967295`、checkpoint `done=240`、`failed=[]`，20 秒后自动启动 attempt 2。
- attempt 2 从 checkpoint 续跑、跳过已完成场景，重新进入 10:17 后用 **94 次输入**正常完成
  （17:06:31），随后继续 10:18；说明 watchdog 的 checkpoint 重试链路有效。
- 221.1MB 的冻结录音已移到 `_analysis\pc_psp_test\rejects\stalled_10_17_20261225_164128.wav`
  （原始 C 盘文件已移走）；checkpoint 无损坏，failed 仍为空。
- **教训**：遇到单场景冻结，只杀 `psp_driver.py` 子进程，**不要杀 watchdog**；watchdog 会按
  checkpoint 自动重启。若同一场景反复冻结，再考虑针对该场景的按键/重试策略。

## 7. 后续建议（基于最终结果）

1. **语音（2026-12-26 已重做 quiz10，见顶部更新）**：旧基线（quiz9/PS2）为 PS 对应
   311 场可对比中仅 139 场 voice 序列完全一致（缺 428、多 129、replace 254）。
   以下旧描述保留作历史对照，当前状态以顶部 quiz10 更新和
   `_analysis/pc_psp_test/报告_quiz10语音与原生策略.md` 为准。
   最严重：group16 1/17、group13 0/14、group5 9/27、group1 9/32、group14 5/14、group15 5/17；
   先处理重复/短行文本匹配（group13 `「…………」` 回退 `nz150001`），再按实际重号
   (`my/mn/nz/kn/...` 族不匹配) 复核映射表。按 REC2 连接有 147 条期望有声行只记录到原版
   `PC`/`PV` 语音；需要决定这些行应保留原声还是必须替换为 quiz9 的 PS voice，并在匹配器中显式处理。
2. **BGM 入口策略（2026-12-25 已修复入口，剩余序列）**：修复前基线 331 场为 `ok` 17、`entry_mismatch` 264、
   `seq_mismatch` 49、`unknown_psp` 1；PC 原脚本 `BGMCALL` 与 PSP 一致 **174/331**。
   现已用 PSP 实测入口覆盖 255 条入口行（252 SYNC_PS + 3 SKIP_PC_ENTRY），可确认的 330/330 场入口已对齐；
   6:11 仍无 PSP 入口证据。实机验证 11 场及完整数据审计见 `报告_BGM入口修复.md`。
   2026-12-25 23:xx 又修复了雨（光伸在学中）7:15 的中段注入：0304/631 从 PS2 的 track23「自鳴琴」
   改为 PSP 实测 track24「おもいわずらい」，PC 实测 9,24；见 `报告_雨场景BGM修复.md` 与 `verify_rainfix.txt`。
   2026-12-26 08:xx 修复开场首句前原曲泄露：45 条入口 cue remap（运行期共 46 条）避免 1.5s stale 先播原曲，
   6:1 实测 `remap=26` + stale pass，见 `报告_开场原曲泄露修复.md` 与 `verify_entrycue.txt`。
   2026-12-26 又做注入表全量字段索引修正：PS2/PSP 脚本 track 是0-based字段号，全部 **225 条 mode0 注入**
   统一 +1 成实际曲目（223 条改动 + 2 条已有实测覆盖；停止行不变）。数据审计 218 条中 213 条目标曲目命中 PSP；
   实机 7:11=9,11,6，10:19 注入=24,4,24,9，见 `报告_注入表全量字段索引修正.md` 与 `verify_injectsync.txt`。
   **中段** PC cue 的 stale 泄漏仍是后续候选问题（本次只修入口/注入字段）；后续还需处理其他中段序列：
   例如 10:15 的 PC 注入 6/3 vs PSP 7/4、15:19 的 7/16 vs 8/17、6:32 的 10 vs 10/11；
   雨 7:16 的 stop/track24 分支对齐；缺失/额外 cue 的内容差（如2:34缺17、1:3缺10）；以及 6:11 的弱音/短音未知入口。
   完整 331 场重采尚未完成，续跑命令见顶部最新更新。
3. **全量流程已经可复现**：PC 482/482、PSP 331/331、`报告_全量.md`、`verify_all.txt`（OK）均已生成；
   修改补丁后可删掉对应 checkpoint/报告重跑，或重跑 `psp_driver.py`/`run_all_compare.py` 做回归。
4. **清理已完成**：`JPVoice.ini` 已恢复 `verbose=0`、非只读；PC 游戏与 PPSSPP 已关闭；全局热键监听已停止
   （需要时重新运行 `control.py`）。不要直接 `import observe_driver`。
5. **交接入口**：本文件 + `报告_注入表全量字段索引修正.md` + `报告_开场原曲泄露修复.md` +
   `报告_雨场景BGM修复.md` + `报告_BGM入口修复.md` + `报告_全量.md` +
   `verify_injectsync.txt` + `verify_entrycue.txt` + `verify_rainfix.txt` + `verify_bgmfix.txt` + `verify_all.txt`；
   若上下文不足，优先读顶部的“最新更新”、第 0、6、7 节。

