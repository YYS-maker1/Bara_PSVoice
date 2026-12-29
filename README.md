# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 · PS2/PSP 语音补全补丁

给 2023 年 PC 复刻版补上 PS2（2006）/ PSP（2010）版本里存在、但复刻版没配的语音。
运行时按**屏幕文本**匹配剧本里的语音 ID，用 waveOut 播放，**不改动游戏任何原文件**。

> 本仓库只放代码、脚本和文档。游戏本体、语音数据、构建产物都在 `.gitignore` 里，
> 用下面的命令可以重新生成。

## 下载 / 安装

到本仓库 **Releases** 页面下载最新的补丁 zip（v1.4.4 为 `voice_patch_v1.4.4.zip`，
含无损 FLAC 语音包和 Ogg 回退包，约 1.9 GB），解压后把里面的文件**覆盖到游戏根目录**
（`Bara_re.exe` 所在文件夹），以后用 `StartJP.exe` 启动游戏即可。
安装**不需要删除任何文件**，也不改动游戏本体。

> Gitee 仓库附件空间只有 1 GB，完整无损包放不下；Gitee 只保留旧版 Ogg 包和说明，
> 完整包请到 GitHub / CNB 的 Releases 下载（链接见 release 正文）。

想自己编译：见下面的「重新构建」；源码打包也在每个 release 的附件里（`…_源码.zip`）。

## 当前状态（阶段性里程碑）

| 项 | 值 |
|---|---|
| 章节覆盖 | 17 章，40,178 条脚本记录 |
| 有语音的行 | 14,434（PS2/PSP 脚本配对 14,319 条）|
| PC 缺口（可补） | **9,998 行 / 9,359 个唯一语音 / 8.82 小时** |
| 播放命中率 | 全章离线验证 **召回 97.2% / 精确 99.6%** |
| 无损语音包（默认自播） | `cdvaw\pzflac.vpk` **9,574 条，48kHz 单声道 FLAC，1.23GB**（无损，DLL 自播） |
| Ogg 语音包（回退/兼容） | `cdvaw\pz.vpk` 10,090 条，48kHz 单声道 Ogg，706MB（原生通道/回退） |

## v1.4.4：quiz10 原生语音误标修正

- 删除 quiz10 中旧 `voice_detail` 的 `actual_native` 叠加层；PC 原生语音事件在下一句 `REC2` 之前，报告归因会落到上一条 quiz9 rec，导致 14 章 204 行误标。
- native 只认 quiz9 HTML / `scene_lines.tsv` 的静态 `pc_vid` / `avdry_vid`；147 条恢复为 PSP 目标，57 条留空但仍为非原生；native 唯一键 6,908 → 6,751。
- 0307 スリ（10:11）：native 37 → 30，目标 6 → 13；定向复测 13/13 目标、0 条 AV-PLAY 违规、`seq_equal`。
- 重建 quiz10 预填/HTML/答案、`JPVoice.recvoice`（22,389 行）与 `JPVoice.map`（55,003 行 / 30,480 key）；DLL、语音包与 BGM 表同 v1.4.3；默认新语音=红（`newvoice=1`）、新 BGM=白（`newbgm=0`）。

## v1.4.3：最终对决共享台词 BGM 修复

- 修复 `0102/2934` 入口只属于 `g06_s040` 却无条件同步到其余五条最终对决分支，导致あずさ编/真弓编误播 track 1。
- 入口改为 `SYNC_PS_FRESH`（只在本场第一句应用）；同类 13 条共享入口统一改为 fresh-only。
- 放行 `0102/2934` 的 PC BGM 停止命令（逐行策略设为 `pc_only`）；あずさ编/真弓编实测不再播 track 1，g06_s040 入口仍正常播 track 1。
- `JPVoice.dll` 与 BGM 运行时表更新；其余同 v1.4.2；发布默认新语音=红（`newvoice=1`）、新 BGM=白（`newbgm=0`）。

## v1.4.2：環境設定玫瑰开关只在第 1 页显示

- 修复 `CGame+0x219C` 被当作布尔开关导致第 2/3 页仍显示两朵蔷薇；它实际是当前页号
  （1/2/3），改为只有第 1 页（`==1`）才显示。
- 实测：第 1 页两个 overlay `vis=1`，第 2/3 页 `vis=0`，翻回第 1 页恢复 `vis=1`。
- `JPVoice.dll` 更新；其余同 v1.4.1；发布默认新语音=红（`newvoice=1`）、新 BGM=白（`newbgm=0`）。

## v1.4.1：BGM 共享 rec 入口同步修复

- 修复 BGM `ENTRY_SYNC` 在 common / PC-only 共享台词（`linepolicy=mixed`）上错误强制同步：
  `0103/1979`（`1:32「無視」`）不再把 track 25 切到 track 9；同类 8 条入口降级为 `CONFLICT`。
- `JPVoice.dll` 同 v1.4.0；更新 `_analysis\bgm_runtime_entry.tsv` 等运行时表。
- 发布默认：新语音=红（`newvoice=1`），新 BGM=白（`newbgm=0`）；在「環境設定」可随时点开。

## v1.4.0：quiz10 与 BGM 事件级对齐

- **quiz10**：活动写真 482 场按 PSP VMC 重做，10,801 个目标 / 10,524 条 native 优先；
  group13 重复 `「…………」` 回退修复。482 场全量验证 398/482 `seq_equal`，native AV-PLAY 违规 0。
- **PC×PS2/PSP BGM**：事件级策略与运行时注入/入口同步，包含序章与雨场景修复；
  `_analysis\bgm_runtime_*.tsv` 随包提供，缺了会退回 PC 原 BGM。
- **设置界面**：新增「新 BGM」「新语音」两枚玫瑰开关，红=开/白=关，点击后写回
  `JPVoice.ini` 的 `newbgm` / `newvoice`，重启后保持。发布默认新语音=红（开）、
  新 BGM=白（关）。
- 完整 482 场验证报告：`_analysis/pc_psp_test/报告_quiz10全量验证.md`；
  完整数据归档：`D:\Cyc Rose\成果归档`。

## 目录

```
_jp/                 注入模块源码（C）
  jpvoice.c          JPVoice.dll：屏幕文本抓取 + 文本→语音匹配 + waveOut 播放
  shim.c             JPShim.dll：CP932 转区 + TextOutA/文件钩子
  launcher.c         StartJP.exe：转区启动 + 注入
  jvtest.c/packdump.c 离线自检工具
  build.cmd          一键编译（需要 VS 32 位工具链 + vcvars32.bat）

_analysis/           逆向与数据处理脚本（Python）
  vmc_decode.py      .vmc 指令流解码（15 个 opcode，定长参数）
  vmc_pairs.py       PS2 脚本 → (行号, 语音ID, 台词)
  psp_extract2.py    PSP afs01.afs → 28 个 .vmc（gzip 解包）
  psp_pairs.py       PSP 脚本 → 配对
  build_map.py/gen_map.py  生成 JPVoice.map / JPVoice.idx
  mkvoicepack.py     语音打包（降采样 + IMA ADPCM + 二阶预测器）
  eval_chapters.py   全章离线验证（召回/精确）
  makevoicepack.py   见 mkvoicepack.py

PROGRESS.md          状态总览
_analysis/PROGRESS.md 完整技术记录（追加 1~14）
```

## 重新构建

```bat
:: 1) 编译 DLL 与工具（输出到 _jp\out）
_jp\build.cmd

:: 2) 脚本 → 地图（需要用 PS2 AFS01 抽出的 _analysis/vmc/*.vmc.bin）
python _analysis\vmc_pairs.py      :: → vmc_pairs.tsv
python _analysis\build_map.py      :: → jpvoice_map.tsv
python _analysis\gen_map.py        :: → JPVoice.map / JPVoice.idx

:: 3) 语音包（需要 _analysis\ps2_voices\*.ogg 即 AFS02 解出的 PCM）
python _analysis\mkvoicepack.py build      :: → _dist\voices.pak

:: 4) 验证
python _analysis\eval_chapters.py          :: 全章召回/精确
```

## 运行

把 `_dist` 里的 `StartJP.exe / JPShim.dll / JPVoice.dll / JPVoice.ini / JPVoice.map /
JPVoice.idx / voices.pak` 放进游戏目录，用 `StartJP.exe` 启动。
日志在 `%TEMP%\JPVoice.log`（`AV-PLAY` 命中、`AV-PC` PC 本来就有、`NOMAP` 无对应录音）。

### 两个启动器：`StartJP.exe` 与 `StartJPNoLocale.exe`

同一份 `_jp/launcher.c` 编出来两个入口，区别只在**要不要假装日文环境**：

| | `StartJP.exe`（转区） | `StartJPNoLocale.exe`（非转区） |
|---|---|---|
| 代码页 / LCID / 文件 API | 装（CP932 语义） | **不装**（只装捕获层 + 旁听 `spt\*.spt`） |
| 注入 `JPShim.dll` | 是 | 是 |
| 注入 `JPVoice.dll`（语音补丁） | 是 | **是**（同一条路，`-novoice` 才跳过） |
| 适用 | 中文/其他区域的 Windows（默认选它） | Windows 的「非 Unicode 程序语言」本来就是**日文(932)** |

非转区启动器启动前会查 `GetACP()`：不是 932 就弹窗提醒并**默认取消**
（"游戏很可能报 LOADDWQ ERROR、文件名乱码"）。想确认到底跑的是哪种模式，
看 `%TEMP%\JPShim.log` 那行 `locale=1`（转区）/ `locale=0`（非转区）。

语音补丁本身不依赖转区那一层 —— 它要的是 TextOutA 捕获（`g_hooksText`）和 DirectSound 钩子，
而这两个在**两种模式下都会装**（非转区模式还多一个 `CreateFileA` 旁听，用来认 `spt\*.spt` 章节），
所以补丁在非转区模式下同样能工作。
不过要说明：非转区模式需要系统「非 Unicode 程序语言」= 日文，
手头这台机器是 936（简体中文），所以**这条路径没有在本机端到端实测过** ——
本机启动它只会弹那个提醒框，不会真的进游戏。

## 原生通道版（native-channel，推荐）

补上的语音不再由 DLL 用 waveOut 自己播，而是塞进引擎自己的通道：
`pz%06d`（六位 = AFS 条目号）写进 `obj+0x6ED8+ch*64` → 调 `PlayChannel`，
引擎会按前缀懒加载 `cdvaw\pz.vpk`，用 DirectSound 播。

- 音量联动：在 `SetVolume` 钩子里改写引擎对我们缓冲的设置（引擎会把 `pz` 前缀一律设回 0dB），
  按「音声滑条 + 该角色分量」实时套用；静音 checkbox 也读真实字段
- 角色音量：`JPVoice.chara`（语音ID → 角色，11,715 条，由剧本说话人统计生成）负责"这句是谁说的"，
  分量本身从引擎自己播的语音里学（见下面 v1.3.0 一节；旧的 `JPVoice.seed` 预热实测无效，已默认关）
- 发布包：`_dist\release\`（含 `使用说明.txt`）

## 已知限制

- 复刻版新增的台词（PS2/PSP 都没有）无录音，日志记 `NOMAP`。
- PC 把部分敏感词加回去了（`「小使いさん、何か用？」` vs 语音 `「何か用？」`），
  需要"加词兜底"匹配；已实现但默认关（`loose=0`），因为它会把折行的半句误配。
- 已解决（保留记录）：~~back log 的 ♪ 缺失~~ → `blid=1` 把 `pzNNNNNN` 写进引擎的
  voice id 表，引擎自己画原生 ♪、自己接点击、自己回放。
- 已解决（保留记录）：~~登場人物別音声拿不到~~ → 见下面 **v1.3.0** 一节。
  （早期文档里"`native=1` 之后人物音量自然生效"的说法**不准确**：原生通道只解决"原版语音"，
  补丁语音当时仍按音声滑条一刀切。）
- 補丁语音的说话人未知时（`親衛隊`・`子供`・`通行人` 等路人）不套人物別音量 ——
  引擎里本来也没有这些人的滑块。约 11% 的补丁语音属于这类。

## v1.3.0：補丁语音直接读「登場人物個別音声」的 7 个滑块

環境設定 第三页那 7 条角色滑块（日向／月村／火浦／水川／木下／金子／土田），
原来只对**引擎自己播的语音**有效；补丁语音是 DLL 自己建缓冲、自己设音量，被一刀切成
「音声滑条」的值，拖滑块要么没反应，要么要等下一句**原生**语音播过才刷新。

中间试过"从引擎设的音量里反推该角色分量"（`delta = 引擎设的值 − 当时的音声滑条值`），
问题是要等到这个角色说过第一句原版语音才有分量可用。**最后改成直接读**：

```
引擎：pct = 音声% + val × [CGame+0x741C]   →  夹到 0..100  →  SetVolume((pct-100)*100)
补丁：同一条算式，val 就是 snd+0x5D4 里那 7 个 5 位有符号位域，[CGame+0x741C] = 2（1 单位 = 2%）
```

每次要设音量时现读（1~2 个 dword，没有缓存/线程/锁），所以**滑条拖到哪、下一句就是那个音量**，
拉到最小直接静音。自检日志 `CHARA-CHK` 会打出引擎读到的 7 个值和换算结果。

覆盖：补丁语音 id 的 **88.8%** 能归到 7 个主角；其余 11.2% 是 `親衛隊`・`子供`・`通行人` 这类路人
（引擎里本来就没有他们的滑块，只跟随总音量）。完整原理、反汇编证据、手动验收步骤见
[`_analysis/判定_人物别音量.md`](_analysis/判定_人物别音量.md)。

同一版还有两处变化：履历（追憶）里"滚一格播一句"改成**默认关**（`blplay=0`，只有点行首的
粉色 ♪ 才出声 —— 玩家反馈滚着看时语音自己响太吵）；新增**非转区启动器**
`StartJPNoLocale.exe`（系统已经是日文环境、或用 Locale Emulator 时用，功能一样）。

## v1.2.0-beta：自动翻页（自動字幕送り）会等补丁语音播完

引擎的自动翻页靠**每帧递减一个"语音剩余毫秒"**决定要不要翻页
（场景对象 `[CGame+0x34]` 的 `+0x1067C` / `+0x10810`）。引擎只在自己播语音时填这两格，
所以补丁语音会被下一句顶掉（序章那句 10.95 秒的长语音只放了 4.9 秒）。

本版在补丁语音开播时把这两格填成语音时长，并**由 worker 每 40ms 保持**
（单次写会被引擎的帧逻辑改回去），自动翻页于是也会等它播完：同一句 **4.94s → 11.89s**。

开关 `JPVoice.ini` 的 **`autowait`（默认 1）**，设 0 回到旧行为。
完整逆向与验收记录见 [`_analysis/判定_自动模式_等语音吗.md`](_analysis/判定_自动模式_等语音吗.md) §8。

> 和「環境設定 → オート」里的**自动模式速度**不冲突：那边的设置只改"文字延时阈值"
> （配置键 `autoMessageLastWait`），语音时长是另一个字段，两者在代码里是**合取** ——
> `翻页 = 文字延时到了 AND 语音剩余 ≤ 0`，所以速度调到最快也仍然是"语音放完再走"；
> 原生语音和补丁语音填的是同一个字段，交错时节奏自然一致。


## 分支 `waveout`（开发中）：补丁语音改成"自己 waveOut 播"

原来补丁语音走引擎的原生通道（`native=1`，让引擎播 `cdvaw\pz.vpk`），音质被引擎那条解码链拖累
（截掉末尾 64 字节、只解到最后一个非 EOS 页、共享缓冲残留 —— 平均每条还要被吃掉约 170ms 真声音）。
这一版改成 **DLL 自己解 IMA、自己 `waveOut` 播**：一句有多长就播多长，音量/自动模式/履历 ♪ 全部自己接。

| 开关（`JPVoice.ini`） | 默认 | 作用 |
|---|---|---|
| `native` | **0** | `0` = 自播（本版）；`1` = 回退到引擎原生通道（`cdvaw\pz.vpk` 要留着） |
| `pak` | `voices48.pak` | 自播用的包（48kHz IMA / 10,080 条 / 857 MB）。`voices.pak` 是 24k 老包，缺新条目 |
| `pvself` | `1` | 履历（追憶）里点 ♪ 时，把引擎的播放请求拦下来自己播（UI 一行不改） |
| `vstop` | **0** | `0` = 推进到下一句**不**掐断上一句；`1` = 每句停（见下） |
| `autowait` | `1` | 「自動字幕送り」按真实样本数等补丁语音 |

> **关于游戏里的「音声継続」勾选框**：本版**读不到它**（`snd+0x114` 那一位实测不跟它变，
> `CGame`/`snd`/exe 全局/all-heap 全试过；`continueVoice` 这个键名在 exe 里没有任何代码引用），
> 所以用 `vstop` 代替：`0` 就是"继续"、`1` 就是"每句停"。
> 排查过程见 [`_analysis/交接_音声继续_没找到那个字段.md`](_analysis/交接_音声继续_没找到那个字段.md)。

音量口径与原生语音一致（「総合音量」走设备层、「音声%」「静音」「登場人物個別音声」由 DLL 现算，
补丁与原生语音的语音段 RMS 中位差 **0.0 dB**）；
履历 ♪ 点一下放的是完整解码（比原来多 290~430ms 真声音）。
详见 `_analysis/交接_WaveOut自播_P0P1结果.md`、`_P3履历回放.md`、`_P2音量.md`。


## 声明

- 补丁**不包含游戏本体，也不含原始音源**；语音素材版权归原作者（Cyc Rose）所有。
- 请配合正版游戏使用，不要分发游戏本体或原始音源。

