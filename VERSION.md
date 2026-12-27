# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`v1.4.1`** ｜ 发布：**2026-12-27** ｜ 分支：`master`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放；本版包含 PC×PS2/PSP BGM 事件级对齐，
以及 v1.4.1 的 BGM 共享 rec 入口同步修复。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
| 注入模块 | `JPVoice.dll` | 786.0 KB | `723A6AF9…30B0E30` |
| 文本→语音表 | `JPVoice.map` | 4.3 MB（**54,846 行 / 30,477 个 key**） | `8AE229BE…A4553D6` |
| 语音 ID→包内条目 | `JPVoice.idx` | 226.1 KB（15,193 条） | `5690FFF4…7936D3D` |
| 脚本记录表 | `JPVoice.recs` | 4.3 MB（**61,909 行**，含序章） | `C2AE8417…ECBA5AB` |
| 记录号→语音 | `JPVoice.recvoice` | 291.5 KB（**22,389 条**） | `CFCB5A4F…D2E3149` |
| 运行时配置 | `JPVoice.ini` | 4,834 B | `50BF3314…0A5DF9D` |
| 角色音色表 | `JPVoice.chara` | 212.6 KB（11,715 条） | `A6131CF9…23C58D5` |
| 启动器 | `StartJP.exe` | 122,880 B | `46C9631A…A00BC07` |
| 非转区启动器 | `StartJPNoLocale.exe` | 122,880 B | `F8CA1996…458EE11` |
| 转区/文本注入 | `JPShim.dll` | 98,304 B | `E6C84310…78C5D95` |
| Ogg 语音包 | `cdvaw\pz.vpk` | 673.2 MB（**10,090 条**）+ pz.vtb | `1729A57C…CBDEF07` |
| 无损语音包 | `cdvaw\pzflac.vpk` | 1.1 GB（**9,574 条**）+ pzflac.vtb | `AB8DF787…8E84AF9` |
| BGM 运行时表 | `_analysis\bgm_runtime_*.tsv` | 1.3 MB（6 个，43,464 行） | 见 `JPVoice.sha256` |

完整哈希见 `JPVoice.sha256`。**`_analysis\bgm_runtime_*.tsv` 是运行时文件，必须随 DLL 一起
放到游戏根目录的 `_analysis\` 下**；缺少时 BGM 事件策略不会生效，会退回 PC 原 BGM。
完整安装文件见 `voice_patch_v1.4.1.zip`（内含 `_analysis` 目录）。

## 2. 这一版包含什么（v1.4.0 内容 + v1.4.1 修复）

### 2.1 v1.4.1 修复：BGM 共享 rec 入口同步

- 修复 `ENTRY_SYNC` 在 common / PC-only 共享台词（`linepolicy=mixed`）上错误强制同步 BGM：
  `0103/1979`（`1:32「無視」`）不再把 track 25 切到 track 9；`0607/1809` 等同类入口一并处理。
- 生成器对 8 条 mixed 入口降级为 `CONFLICT`（不强制同步）；`JPVoice.dll` 与 v1.4.0 相同，
  仅 `_analysis\bgm_runtime_entry.tsv` 等运行时表更新。
- 发布默认保持：新语音=红（`newvoice=1`，开），新 BGM=白（`newbgm=0`，关）；
  想开 BGM 在「環境設定」把音乐蔷薇点红，或改 `newbgm=1`。

### 2.2 quiz10：按 PSP VMC 重建活动写真语音映射

- PS 侧改为**PSP VMC**（实际台词和 voice id），不再沿用 quiz9 的 PS2 voice id；PC 侧仍使用
  quiz9 问卷的完整 PC 行（64,685 行）。
- **PC 原生语音优先**：全量验证中 10,524 条 native 行没有产生任何 AV-PLAY；6,908 个 native
  `(章, rec)` 键在 `JPVoice.recvoice` 中写 `-`。
- quiz10 活动写真预填 **10,801** 条目标（含 op 共 10,856）；5 条旧答案经同 voice id 回退补回；
  0102 的手写表改为只保留 spoken 行，旁白不再误配。
- 修复 group13 重复 `「…………」` 回退到 `nz150001`：`13:8` 目标 33/33、`seq_equal`，
  AV-PLAY 33 条、`nz150001` 计数 0；`13:7` 目标 6/6、`seq_equal`。
- 482 场全量验证：398/482 场 `seq_equal`；目标命中 10,636/10,801；native AV-PLAY 违规 0；
  语音序列 missing 62 / extra 37 / replace 21。PSP 对应 331 场中 267/331 `seq_equal`，
  PC-only 151 场中 131/151。
- 根据最终映射补齐语音包：Ogg 10,083 → **10,090** 条，FLAC 9,553 → **9,574** 条；
  需要 9,572 个 AFS 条目，两包均 100% 覆盖。全部 21 条新条目均已离线解码验证。
- quiz10 的 HTML、预填、答案、验证报告和原始测试数据已归档（见 `成果归档`）。

### 2.3 PC×PS2/PSP BGM 事件级对齐

- 新增 PC/PS2/PSP BGM 事件对齐：按事件台词对齐 PS BGM cue，按事件入口做 ENTRY_SYNC，
  在运行时覆盖/抑制 PC BGM 并用 PS BGM 注入；包含序章、雨场景、事件入口曲目等修复。
- 运行时使用 6 个 `_analysis\bgm_runtime_*.tsv` 表（共 43,464 行），由 `bgm=1` 打开；
  `bgmdebug=1` 只控制 BGM 调试日志（仍需要 `verbose=1`）。
- 「環境設定」界面新增两枚玫瑰开关：**新 BGM** 与 **新语音**；红=开、白=关，点击立即写入
  `JPVoice.ini` 的 `newbgm=` / `newvoice=`，重启后保持。关闭新 BGM 会回到 PC 原 BGM；
  关闭新语音会停止补丁语音和履历里的新增 ♪。
- **发布档默认：新语音=红（`newvoice=1`，开），新 BGM=白（`newbgm=0`，关）**；
  想听本版 BGM 对齐，在「環境設定」把音乐旁的玫瑰点成红色，或把 `newbgm` 改成 `1`。
  `bgm` 主开关保持 `1`，`bgmconflict` 默认 0（mixed 点保守按 PC）。

### 2.4 其它

- 补上 v1.3.11 之后 0306 的 4 条 quiz9 语音答案；该提交随 v1.4.0 首次进入正式包。
- v1.4.0 更新了 `JPVoice.dll`（quiz10 matcher 修复 + BGM/设置界面）、`JPVoice.map`、
  `JPVoice.recvoice`、`JPVoice.ini`、`cdvaw\pz.vpk` / `pzflac.vpk`；v1.4.1 沿用同一 DLL。
- `JPVoice.idx`、`JPVoice.recs`、`JPVoice.chara`、启动器仍为 v1.3.11 配套版本。

## 3. 覆盖面

- 16 个正章 + **序章**：`op`、`0102 0103 0104 0105 0106 0107 0304 0305 0306 0307 0405 0406 0407 0506 0507 0607`
- `JPVoice.map`：54,846 行 / 30,477 个 key
- `JPVoice.recs`：61,909 行
- `JPVoice.recvoice`：22,389 条
- `JPVoice.idx`：15,193 条；`JPVoice.chara`：11,715 条
- 活动写真：482 场 / 64,685 个 PC 行；quiz10 目标 10,801（含 op 10,856），native 10,524
- Ogg 语音包：10,090 条；FLAC 语音包：9,574 条
- BGM 运行时策略表：6 个文件 / 43,464 行；BGM 调研与事件表也在归档中

## 4. 运行要求

- Windows（32 位游戏），需 D3D/DSound 环境；`JPVoice.dll` 为 **x86** 编译。
- 用 `StartJP.exe` 启动（负责转区与非官方 DLL 注入）。
- `JPVoice.ini` 里 **`hooks=1`** 必须保留；默认 **`native=0` + `oggplay=1` + `flacplay=1`**：
  补丁语音由 DLL 自己用 waveOut 播放，优先解 `cdvaw\pzflac.vpk` 的 FLAC；缺失或失败回退
  `cdvaw\pz.vpk` 的 48 kHz Ogg。
- BGM：`bgm=1` + `newbgm=0`（发布默认，蔷薇白色；点红或改成 1 打开）；需要 `_analysis\bgm_runtime_*.tsv`。
  新增语音：`newvoice=1`（发布默认，蔷薇红色）。两个开关可在游戏「環境設定」界面点击切换。
- `JPVoice.recs` / `JPVoice.recvoice` / `JPVoice.map` / `JPVoice.idx` / `cdvaw\pz.vpk` /
  `cdvaw\pzflac.vpk` 必须同版本配套；从 v1.3.x 升级建议整套覆盖（本版 `_analysis` 也要复制）。

## 5. 已知限制

- quiz10 全量 482 场不是零差异：84 场非 `seq_equal`，主要是逐 rec 错位、13 条 `no_rec`、
  52 条 recvoice 冲突（32 rec_conflict / 12 native_key / 8 x_shared）、9 个 mixed rec，
  以及少量分支 voice/覆盖缺失；group16 `16:12` 的 27180018 等问题仍在。
  详见 `_analysis/pc_psp_test/报告_quiz10全量验证.md`。
- BGM 事件策略初版的 mixed（PC 5 / PS 2）与 unresolved（PC 12 / PS 11）点采用保守处理；
  共享 rec 的入口同步在 v1.4.1 已对 8 条 mixed 入口降级为 `CONFLICT`，其余共享 rec 分支
  仍需运行时状态推导；详见 `_analysis/BGM事件级策略摘要.md`。
- 复刻版新增的约 8,000 句台词原版没有录音，这些行不会有补丁语音。
- 原生语音行 / 原生无语音行的等待保持引擎原逻辑（按「字幕表示速度」5 档表）；
  `speedwait1..5` 只影响补丁语音行。
- 默认 `native=0` 自播；`native=1` 旧引擎原生通道保留但需原 Ogg 包，仅兼容用。
- 序章语音不跟随「登場人物個別音声」个别音量，只跟总音量/语音滑条。
- 少量 `rec` 冲突 / `X` 共享行按约定留空。

## 6. 版本沿革

| 版本 | 日期 | 要点 |
|---|---|---|
| v0.1 – v0.5 | 2026-12-07/08 | 逆向文本系统、`spt`/`vmc` 解析、`voices.pak` 打包、注入与原生通道播放、音量联动 |
| v0.9 | 2026-12-09 上午 | 整章问卷（quiz3）上线；0102–0106 首批人工对齐落地；`map_check5` 五原则复查 |
| v1.0.0 | 2026-12-09 夜 | 16 章全部落地；匹配器「省略号无关比较」+ 折行前缀容忍；崩溃加固 |
| v1.0.1 | 2026-12-10 | 修活动写真闪退；新增 `PatchEntryN` |
| v1.0.2 / v1.0.3 | 2026-12-10 | 接「音声を続ける」开关 |
| v1.1.0 | 2026-12-10 | 首个发布包；`vstop` 改为 ini 固定 |
| v1.1.1 | 2026-12-10 | 发布版默认不写日志 |
| v1.1.2 | 2026-12-10 | 默认 `vstop=0`（播完为止） |
| v1.1.3 | 2026-12-10 | 按脚本记录号播放；compose 去重修复；问卷留空行明确静音 |
| **v1.1.4** | **2026-12-11** | **序章配音上线；记录号通道四处硬伤（重复块 / 整屏重刷 / 换章回退 / 单条重复）；原生语音优先不再叠音；纯标点长行能播；包 9,496 → 10,025 条** |
| **v1.1.5-beta** | **2026-12-11** | **履历（追憶）界面回放上线：滚轮每翻一行播刚滚出来的那句；补过音的行行首多一个 ♪、点它就重放；打开履历不再自动播；新增 blplay/blbtn/blopen** |
| **v1.1.6-beta** | **2026-12-11** | **履历 ♪ 交给引擎原生通道（写引擎的 voice id 表，blid=1、blbtn 默认关）；修 native=1 时正文开头静音（启动预热 pz 包 + 加载重试）；写 ID 前核对语音包，杜绝坏音符** |
| **v1.2.0-beta** | **2026-12-11** | **自動字幕送り（自动翻页）现在会等补丁语音播完（新增 `autowait`，默认开）；序章那句 10.95s 的长语音从 4.9s 被切 → 11.9s 完整播完** |
| v1.3.0 | 2026-12-12 | 登場人物個別音声（7 条滑条）真的作用于补丁语音；履历滚动默认不出声；新增非转区启动器 StartJPNoLocale.exe |
| v1.3.1 | 2026-12-13 | 履历短句点 ♪ 的尾音残留修掉（PzStaleCut 第一版）；对位表重生成（recs 58,968→61,901、recvoice 18,409→19,239 条、包 10,025→10,048 条） |
| **v1.3.2** | **2026-12-13** | **序章语音按新问卷重做（有语音 64→108 句，语音包 10,048→10,080 条）；履历短句尾音的 PzStaleCut 加强（历史 16 条、只认末尾连续相等、按样本精确定位切点），修掉"每句话只讲开头"的误伤** |
| **v1.3.3** | **2026-12-15** | **自播改为直接解 cdvaw\pz.vpk 的 48k Ogg（stb_vorbis，跳过 44 字节 WAV 头；不再经 IMA 重打包 / 不再附带 voices48.pak）；修 native=0 时 Worker 线程 PZHEAT 调引擎 LoadVoicePack 导致的 0xC0000374 堆损坏；waveOut 状态加锁并安全 unprepare/free；发布档日志开关全关** |
| **v1.3.4** | **2026-12-17** | **按 quiz9 标准答案重建 `JPVoice.recvoice`（19,044→19,045 条，240 条变动；混合取已填、rec 冲突/X 共享留空）；语音包 10,080→10,083 条；发布包去掉日志/调试文件，沿用 v1.3.3 正式二进制的日志全关配置** |
| **v1.3.5** | **2026-12-17** | **修复同文台词第二次出现时正文不发声：当前源码的连续重绘去重修复 + 记录号通道 200ms 兜底播放（NativeVeto 保留）；`JPVoice.dll` 更新，其余同 v1.3.4** |
| **v1.3.6** | **2026-12-17** | **0105 4790 要「何故……」补 PS 557（`JPVoice.recvoice` 105/3141 → kn060544）；重新对齐 quiz9 预填与标准答案（10,715 填 / 12,541 空）；其余同 v1.3.5** |
| **v1.3.7** | **2026-12-18** | **修复活动写真重放/追憶翻页后旧句没有 ♪：履历去重键加入行号（只有同一句折成两屏的相邻行号才跳过，新页/新行号照写）；同一句折屏时保留第一屏未领取的 200ms 兜底播放；新脚本/读档时清空上一场最后播放状态；`JPVoice.dll` 更新，其余同 v1.3.6** |
| **v1.3.8** | **2026-12-18** | **native PC 行不再由补丁写 ♪/语音：`JPVoice.recvoice` 中 1,154 个 non-quiz9 native 键置 `-`（quiz9 答题集合内 16 个恰好同 native nvid 的非 native 键保留）；追憶只保留引擎原生 ♪，点它播 PC 原声；DLL 同 v1.3.7** |
| **v1.3.9** | **2026-12-19** | **自动翻页等待可配置且只对补丁语音行跟随「自動送り速度」五档（`JPVoice.ini` `speedwait1..5`，当前默认 500/400/350/300/200 ms；原生行保持原样）；修 pz Ogg 自播用 24k 计算 48k 语音时长导致语音放完后再空等约一倍时长；修上一句原生语音切到补丁语音时不停（`stopnative=1`，DS 缓冲跟踪并 Stop）；DLL 更新，其余同 v1.3.8** |
| **v1.3.10** | **2026-12-19** | **新增无损 FLAC 语音包（`cdvaw\pzflac.vpk`，48k 源 PCM 重打，`flacplay=1` 默认优先，dr_flac 解码走同一 waveOut；FLAC 缺失自动回退 Ogg）；修 3 屏长句折行时同文重复记录被误认导致重复念开头/两个 ♪（0107 1766/1810）；DLL、INI 更新，其余同 v1.3.9** |
| **v1.3.11** | **2026-12-21** | **0306 章「無視（憲実監禁中）」（あずさ＆光伸 / 金×火）补齐 5 句语音；`JPVoice.recvoice` 5 条唯一映射；DLL/INI/语音包同 v1.3.10** |
| **v1.4.0** | **2026-12-27** | **quiz10 按 PSP VMC 重做（10,801 目标 / 10,524 native 优先；全量 482 场验证，group13 回退修复）；PC×PS2/PSP BGM 事件级对齐（含序章/雨场景、运行时策略、设置界面玫瑰开关）；补齐 21 条语音包条目；`JPVoice.dll`/map/recvoice/INI/包更新** |
| **v1.4.1** | **2026-12-27** | **修复 BGM ENTRY_SYNC 在 common/pc_only 共享 rec 上的误切（0103/1979 不再切到 track 9；8 条 mixed 入口降级 `CONFLICT`）；运行时表更新，DLL 同 v1.4.0；默认新 BGM 白/关、新语音 红/开** |

## 7. 兼容性说明

- `JPVoice.map`、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.recvoice`、`cdvaw\pz.vpk` /
  `cdvaw\pzflac.vpk`、`_analysis\bgm_runtime_*.tsv` **必须同版本配套**：语音 ID 靠 idx 查条目，
  换包不换表会表现为随机播错或静音；缺 BGM 表时 BGM 事件策略退回 PC 原 BGM。
- 从 v1.3.x 升级建议整套覆盖（包括 `_analysis` 目录）；只覆盖 `recvoice` 不够。
- 不想用无损包：把 `JPVoice.ini` 的 `flacplay` 改成 `0`（或删掉 `cdvaw\pzflac.*`）。
- BGM 事件策略发布默认关闭（`newbgm=0`，白玫瑰）；想用就把 `newbgm` 改成 `1`
  （或点设置界面的音乐玫瑰）。总开关 `bgm` 默认保持 1。
- 不想用新增语音：把 `newvoice` 改成 `0`。

---

*详细的技术说明、复现步骤、数据字典见 `D:\Cyc Rose\成果归档`。*
