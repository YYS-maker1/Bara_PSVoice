# PC × PS2/PSP BGM 事件级策略（初版）

生成脚本：`_analysis/re/bgm_event_policy.py`；主表：`_analysis/event_bgm_policy.tsv`；冲突：`_analysis/event_bgm_conflicts.tsv`。

事件真值来自 `_answer/scene_match.tsv`；事件内台词来自 `_analysis/quiz9_all_obs/lines.tsv`；旧条号来自 `JPVoice.recs`。运行时只需要 `(章, IP/msg)`，不需要活动写真 event ID。

## 总数（16 个正章，事件范围内）

| 类型 | 总数 | common | PC-only | mixed/冲突 | unresolved |
|---|---:|---:|---:|---:|---:|
| PC BGM cue | 1001 | 737 | 247 | 5 | 12 |
| PS BGM cue | 779 | 742 | 20 | 6 | 11 |

说明：`event_bgm_events.tsv` 里的每事件计数是**候选归属**计数；同一 cue 若候选事件有多个，会在每个候选事件里各计一次，不要把它当成唯一 cue 总数。

说明：PS BGM cue 的 `common`/`pc_only` 计数仍按旧的有声台词锚点归组，只用于候选统计；运行期注入表已改用事件级台词对齐（见“运行期实现”）。

动作定义：PC 点的 `common` 为 `SUPPRESS_PC`（该事件改用 PS 时间线），`pc_only` 为 `PASS_PC`；PS 点的 `common` 为 `INJECT_PS`，`pc_only` 为 `SKIP_PS_PC_ONLY`。`mixed` 是同一记录/指令点同时属于 common 与 PC-only 事件，需要运行时用路径状态或剧情 flag 消歧，不能仅凭这条台词决定。

## 事件范围外

- PC BGM cue：23 条（`ROSE_backscript`/`syuki` 或 PS-only 脚本；`op` 序章另见运行期序章策略；主表中标 `PASS_PC` / `SKIP_PS_ONLY` / `NO_EVENT_OP`）。
- PS BGM cue：157 条（`ROSE_backscript`/`syuki` 或 PS-only 脚本；`op` 序章另见运行期序章策略；主表中标 `PASS_PC` / `SKIP_PS_ONLY` / `NO_EVENT_OP`）。

## 新曲（20～30）

- 事件范围内 PS 新曲 cue：83 条
  - common：74
  - pc_only：8
  - mixed：1
  - unresolved：0

## 冲突事件对

- `g10_s022 + g10_s021`：8 个 cue
- `g06_s003 + g06_s021`：3 个 cue

## 已验证：两个「雨」变体

- PC IP 298208：common，SUPPRESS_PC，候选 `g07_s015,g07_s016`
- PC IP 323632：common，SUPPRESS_PC，候选 `g07_s015,g07_s016`

## 脚本差较大的 common 事件：お願い（水×火／火×水）

- `g07_s018` お願い：PC cue 4 条 / 全部 4；PS cue 4 条 / 全部 4；PC fallback 0，PS fallback 0，PS 新曲 0 条。
- `g07_s019` お願い：PC cue 4 条 / 全部 4；PS cue 4 条 / 全部 4；PC fallback 0，PS fallback 0，PS 新曲 0 条。

PC 比 PS 多出来的床戏段也按事件政策处理：事件仍是 common，该事件内的 PC cue 一律 `SUPPRESS_PC`，PS cue 一律 `INJECT_PS`；即使 PC 的脚本更长，也不会因为多出来的台词/段落在本地改回 PC。

## ENTRY_SYNC（事件入口状态同步）

- 入口组（按 `(章, 事件第一句的旧条号)` 去重）：345 组
  - SYNC_PS：242
  - SYNC_PC：78
  - SYNC_PS_FRESH：9
  - SYNC_PC_FRESH：4
  - SKIP_PC_ENTRY：3
  - CONFLICT：9
  - UNRESOLVED：0
- 入口表的 `desired_track` = 该事件入口前、所选版本原始 BGM 状态；common 取 PS，PC-only 取 PC。PC-only 事件若入口行本身有 PC BGM cue，标 `SKIP_PC_ENTRY`，让原 PC 命令自己设置，避免覆盖。
- 其中 255 条入口的 desired/动作已由 PSP 实机录音覆盖（`psp_bgm_entry_sync.tsv`，数据来自 `bgm_detail_all_groups.tsv`）：3 条 SKIP_PC_ENTRY 处理同一入口行对应多个 PSP 入口曲的分支冲突，交回 PC 原 cue。PSP 入口无法确认的场次（6:11）保留原状。
- 另有 8 条入口的入口行本身是 common / PC-only 共享台词（`linepolicy=mixed`），仅凭 `(章, rec)` 无法判定分支，已降级为 `CONFLICT`（不强制同步），避免在另一分支误切 BGM；例如 0103/1979（g01_s030 与 g01_s032）和 0607/1809。
- 另有 13 条入口是某个事件的第一句，但同一句也在别的事件中途出现（入口事件的标签是逐行事件标签的真子集），仅凭 `(章, rec)` 无法区分；已标为 `SYNC_PS_FRESH` / `SYNC_PC_FRESH`，只在本场第一句（`LastRecOf(chap) < 0`）时同步，避免中途误切。例如 0102/2934：g06_s040 从这里开始，但五个最终对决分支只是经过。
- 手工逐行覆盖（`bgm_linepolicy_overrides.tsv`）：0102/2934 设为 `pc_only`，让该共享台词处 PC 的 BGM 停止命令通过（其他五条最终对决分支应静音）；g06_s040 作为事件入口仍由 `SYNC_PS_FRESH` 切到 track 1。
- 入口查询键 = `(章, 事件第一句的旧条号)`，与 cue 表使用同一套旧条号；运行时只需 `(章, rec)`，不需要 event ID。

## 运行期实现（JPVoice.dll，2026-12-24）

- `JPVoice.ini` 的 `bgm=1` 打开事件级 BGM 接管；`bgm=0` 关闭，回到原 PC 行为。`bgmdebug=1` 只控制 BGM 日志，仍需 `verbose=1`。

- 钩 `RVA 0x30EE0`（PC 脚本 BGM 高级处理器）并安装脚本 VM 入口钩。PC BGM 命令不立即播放，而是进入队列；在**下一句显示台词**的 compose 时按 `bgm_runtime_linepolicy.tsv` 的逐行事件归属决定：common 丢弃，PC-only/无事件放行。这样连静态 SPT 线性抽取未覆盖的分支 BGM 命令也能按事件处理。事件逐行策略表共 40881 行。

- PS BGM cue **改用事件级台词对齐**：先把活动写真 PC 账本里的事件台词序列与 PS 全量显示台词（含旁白）对齐，再把每个 PS cue 挂到“下一句显示台词”对应的 PC 旧条号。旧实现按“下一句有声台词”挂点，中间隔着旁白时会把多个 cue 一起塌到后面同一句。事件第一句之前的 PS cue 属于上一段场景，不再注入（否则会覆盖ENTRY_SYNC）；序章不适用这条规则。已实测 `雨（光伸在学中）`：旧表把 track 23 / track 8 / stop 都挂在rec 611，雨前就变成 23→8→停止；新表经 PSP 实机（PPSSPP）核对，入口继承活动写真画廊的 track 9（それは当たり前の日々），而不是脚本推导出的 track 5（鳥）；入口曲由 `event_bgm_entry_runtime.tsv` 覆盖为 9。PSP 实测 rec 631 处是 track 24（おもいわずらい），不是 PS2 脚本的 track 23（自鳴琴）；`psp_bgm_inject_sync.tsv` 已将 0304/631 注入改为 24。rec 603 停止、rec 631 注入 track 24、rec 942 停止。PC 实测 rec 631 时 CGame BGM 字段应为 23（track 24），rec 611 不再有旧的三连 cue。

- 序章（`op` / 运行时章 1000）也按 PS BGM 时间线处理：逐行策略覆盖 rec 0..814（尾部“オープニングを見ますか？”等菜单/UI条目不覆盖），注入 18 条 PS cue（PS2 对齐 15 条 + PSP 实机补充 3 条早期 cue）。PC 实测 rec 0 停止、rec 110 丢弃 PC 队列并停止→track 9，CGame BGM 字段为 8（track 9）。逐行序章策略 815 行。

- 序章早期 PSP 实机对齐（2026-12-26）：`psp_bgm_prologue_sync.tsv` 补充 rec 4 play track 1（母の手紙）、rec 11 stop（走廊）、rec 13 play track 9。此前 PS2 op 对齐把 play@777 挂到 PC 不存在的“要へ”行而丢弃，导致第一句「うわっ！」（display line 16 / PC rec 13）起 silent；PSP 实际在此处播放「それは当たり前の日々」（track 9）。同时 `psp_bgm_prologue_pc_suppress.tsv` 把对应 PC 原始 cue（ip 2136/6612/7732/8204）标为 SUPPRESS_PC，避免 1.5s stale 先放原曲或重复重启；启动日志由 ov=1001 增至 ov=1005，inject 由 347 增至 350。

- `event_bgm_entry.tsv` 的 ENTRY_SYNC 在事件第一句先同步 PS/PC 目标状态；同一点的 PS cue 随后注入。已实测事件入口 `rec=84` 将 BGM 从 track 9 切到 PS 的 track 25，并实测 0304 的 `お願い`/0105 主线的 PS cue 注入与 PC BGM 丢弃。

- PSP 入口对齐（2026-12-25）：255 条活动写真入口由实机录音覆盖。0102/2017 的共享入口分别需要 track 10（6:32）与 27（6:37），ENTRY_SYNC 交回 PC 原 cue，并对 `ip=279504` 加 PC remap 10→27（6:36/6:37 都因此得到 track 27）；0307/0、0307/362 同样交回 PC 原 cue。0507/1177 的事件入口 PS cue 由 `psp_bgm_inject_sync.tsv` 改为 track 6；0304/631 的雨场景中间注入由 track 23 改为 PSP 实测的 track 24（おもいわずらい）。另有 45 条 PC 开场入口 cue 由 `psp_bgm_entry_cue_remap.tsv` remap 到 PSP 入口曲，避免第一句台词到来前先播放 PC 原曲（与 PC-only 共用的一条 cue 未改，见报告）。运行期新增 `bgm_runtime_pc_remap.tsv`（DLL `bgm_pcremap` 可改路径）。

- PS2/PSP BGM 脚本的 `track` 参数是 CGame BGM 字段号（0-based）；生成器写入运行期 inject 时对所有 `mode=0` 播放行统一 +1 转成实际曲目号（例：脚本字段23 → 实际 track24，0304/631 即此例）。活动写真事件与序章的 inject 播放行都按这个规则转换；入口表使用 PSP 实测入口曲，不依赖这个脚本字段。

- 运行期表：`bgm_runtime_override.tsv`、`bgm_runtime_inject.tsv`（350 条）、`bgm_runtime_entry.tsv`、`bgm_runtime_pc_remap.tsv`、`bgm_runtime_linepolicy.tsv`、`bgm_runtime_chapters.tsv`。

- 注意：本摘要里的 1001 条 PC cue 是静态 SPT 线性抽取的集合；运行期的队列 + 逐行策略还覆盖未抽到的分支 BGM 命令，因此实际被抑制/放行的 PC BGM 点数会多于 1001。

## 当前限制

- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。运行期这些点默认按 PC（`bgmconflict=0`）；`bgmconflict=1` 可让 LINE 层的 mixed 点也丢弃 PC 命令，但不会补 PS，且可能误伤 PC-only 分支，未启用。

- 注入表仍按 `(章, rec)` 查询。若多个活动写真共享同一 PC rec 但 PS 路径不同，按 rec 合并后无法完全区分；事件入口 cue 已按第一句规则排除，剩余共享行需要更精细的运行时事件状态推断。

- `ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，已放入 `event_bgm_out_of_scope.tsv`；`op` 序章见上一节。


## 历史手动附录（含 2026-12-24 设置/旧实验记录；字段索引已按 2026-12-26 修正，旧字段号仅作历史说明）

## 環境設定 蔷薇开关（2026-12-24）

- 标题菜单进入「環境設定」后，DLL 在设置画面上叠加两个可点击的蔷薇图标：
  「音楽」标签右边 = 新增 BGM；「音声」标签右边 = 新增语音。
  红蔷薇 = 开启，白蔷薇 = 关闭，点击即时切换；鼠标移入时显示灰色蔷薇帧；点击后立即显示新的红/白，直到鼠标移出再移入才再次变灰。初始缺省为开，之后以 INI 保存值为准。
- 图标直接取游戏 活動写真 配对表的素材 `dwq\sys\ta_sigunaru1.dwq`。
  `init2\selectscenechara.fxf` 把它作为 `filenameHeart` / `kazariFilename`
  （29x31）使用；该 DWQ 是 116x31 的 4 帧蔷薇：灰、白、蓝、红。这里取第 1 帧
  （灰，悬停）、第 2 帧（白）和第 4 帧（红），以 29x31 预乘 RGBA 嵌入 DLL（`_jp/jpvoice_rose.inc`，
  由 `_analysis/gen_rose_frames.py` 生成），再双线性缩放到图标窗口。
- 界面点击会立刻写回 `JPVoice.ini` 的 `newbgm=` / `newvoice=`；下次启动读取并
  保持上一次选择。写入只替换值字符，保留文件其余内容和 UTF-8 注释；键缺失时
  初始缺省仍为 1（红蔷薇）。
- `newbgm=0`：PC BGM 命令不再进队列，逐行策略 / ENTRY_SYNC / PS 注入全部停用，
  完全回到 PC 原版 BGM 行为。`newvoice=0`：跳过补丁新增语音（`PlayMapped` /
  `PumpPlay` / `Replay` / 履历 ♪ 的 pz 分支），并且不向引擎履历 voice id 表写
  pz（`BlIdWrite` 也按 `g_newVoice` 闸住），所以新增语音在履历里也不会出现 ♪；
  原版引擎语音和它自己的 ♪ 不动；正在播放的补丁语音由 worker 停掉。两个开关都
  不改变 `bgm=1` / `recplay=1` 的基础设施，所以切回开启后立即恢复。
- 检测设置画面用的是 `CGame+0x270 == 0x0C` 且 `CGame+0x219C` 为当前页号（1/2/3）；
  蔷薇窗口只在第 1 页（`==1`）显示，翻到第 2/3 页会隐藏（2026-12-27 修正；旧代码把
  `+0x219C != 0` 当开关，导致后两页也显示）。蔷薇窗口为
  layered per-pixel-alpha、`WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE`，owner 是游戏
  主窗口，因此即使游戏不是活动窗口蔷薇也仍在游戏上方，同时会被盖在游戏之上的
  其他窗口自然遮住；一个隐藏的 host 窗口只负责轮询计时器，不改变游戏的
  `MainWindowHandle`。位置按 800x600 客户区的比例计算（音楽/音声 中心
  y=209/270，x=165），客户区变化时随之缩放。
- 实测（PC）：设置画面出现红蔷薇；点击后日志 `UIBGM` / `UIVOICE`
  与蔷薇颜色同步切换，悬停变灰、点击后立即显示新红/白、再移入才变灰也复测通过；关闭 BGM 后进入「雨（光伸在学中）」日志没有
  `BGMQ` / `BGMENTRY` / `BGMINJ`，PC BGM 命令 `queued=0` 原样通过；重新开启后
  恢复 `BGMENTRY want=5` 和 `AV-PLAY`。
- sav7（序章开头，data7，2026/12/11 08:19）实测：
  红蔷薇：新增语音 `AV-PLAY 22020001/22020002` + `WAVPLAY`，原生语音
  `PC ka020001/ka020002` 照常；履历里教授的两条新增和要的两条原生共 4 个 ♪。
  白蔷薇：两条新增变成 `AV-OFF`、没有 `WAVPLAY`，也没有 `BLID-W`；原生
  `PC ka020001/ka020002` 照常；履历里只剩要的两条原生 ♪（教授的两条新增
  不再有 ♪）。见 `_analysis/_backlog_red.png` / `_analysis/_backlog_white.png`。
- 持久化实测：界面把两朵都关掉后，`JPVoice.ini` 立刻变成 `newbgm=0` /
  `newvoice=0`（UTF-8 注释保持完好）；重启游戏后设置画面两朵都是白蔷薇；再点回
  开启后写回 `newbgm=1` / `newvoice=1`。
- 聚焦行为：不再要求游戏是活动窗口；设置画面打开且游戏窗口可见/未最小化时，
  切到别的窗口蔷薇仍显示。2026-12-24 实测：另开一个普通窗口置前，
  游戏 `topmost=False`，两个蔷薇仍可见；在游戏非活动状态下点击「音楽」蔷薇
  也能切换红/白，前台窗口保持不变；关闭测试窗口后游戏恢复前台。
- 音楽蔷薇（BGM）实测（「雨（光伸在学中）」，章 304 / rec 590，音声保持红蔷薇 newvoice=1）：
  2026-12-24 修正：入口 BGM 用 PSP 实机（PPSSPP）录音核对为 track 9「それは当たり前の日々」，
  不是脚本推导的 track 5「鳥」。`bgm_runtime_entry.tsv` 的 0304/590 现在由
  `_analysis/event_bgm_entry_runtime.tsv` 覆盖为 `desired_track=9`（`confidence=runtime_observed`）；
  这是 PSP 活动写真画廊带入事件的 BGM，脚本里的 track5 是无关的上一事件残留。
  红蔷薇（newbgm=1）：`BGMCALL 1 ch=304 ip=74552 act=-1 argc=2 a0=4 queued=1`
  → `BGMQ 1 stale pass` → `REC2 590` 后 `BGMENTRY 1 ch=304 rec=590 want=9 cur=3 apply`；
  用 `_analysis/read_bgmfield.py` 读 `CGame+0x6DB4=8`，即 track9「それは当たり前の日々」。
  继续推进：rec603 `BGMINJ ... cmd=5657 mode=2 track=0` 停止；
  rec631 `BGMINJ ... cmd=7109 mode=0 track=24` 播放，`CGame+0x6DB4=23`，即 track24「おもいわずらい」；
  rec942 `BGMINJ ... cmd=27386 mode=2 track=0` 停止，`CGame+0x6DB4=-1`。
  PSP（PPSSPP）录音：入口 track9；`あずさ「なんだよ、勉強教えてくれるって言ってたのに」` 这一句停止；
  `光伸はやっぱり、あずさをコケにしていたのだ。` 这一句播放 track24。
  入口、停止、track24 三个节点修正后的 PC 与 PSP 实测一致（2026-12-25 复测）。
  白蔷薇（newbgm=0）：`BGMCALL 0 ch=0 ip=0 act=-1 argc=2 a0=4 queued=0`，
  没有 `BGMQ` / `BGMENTRY` / `BGMINJ`，`CGame+0x6DB4=3`，即 track4「少年」（PC 原版曲）。
  两种状态都仍有 `AV-PLAY 1591 a1090143`，所以差异只来自音楽蔷薇。
  修正后日志：`_analysis/rain2_to631.log` / `_analysis/rain2_to942.log`；
  修正前旧日志 `_analysis/_bgmtest_red_rain.txt`（want=5）仅留作对照。
  测试发现游戏必须用 `StartJP.exe` 启动；直接运行 `Bara_re.exe` 不会注入 DLL，既没有 BGM 策略也不写日志。

## PC 序章全量红灯实测（2026-12-24）

- 环境：`JPVoice.ini` = `verbose=1` / `bgm=1` / `bgmdebug=1` / `newbgm=1` / `newvoice=1`，用 `StartJP.exe` 启动；
  标题「最初から始める」→「オープニングを見ますか？」选「はい」进入序章正文。
- 自动推进覆盖序章正文 rec 0..814；本次日志共有 1231 条 `REC2`（另有标题/日历用的同文 rec815 在序章开始前命中）。
- `BGMINJ` 恰好 15 条，逐条与 PS2 `op` 对齐表一致：
  - rec 0 停止；
  - rec 110 停止 + track 8（cmd 15723 / 15958）；
  - rec 157 停止；rec 176 track 1；rec 200 停止；rec 201 track 1；
  - rec 222 track 24；rec 243 停止；rec 541 停止；rec 564 track 26；
  - rec 614 track 9；rec 698 停止；rec 728 track 17；rec 811 停止。
- 完整日志：`_analysis/JPVoice_prologue_full_red.log`。
- 序章最后一条策略 cue 是 rec 811 停止；之后进入 PC 的日历/路线选择界面，
  该界面自行播放的 UI BGM 不属于序章策略范围。
- PC 比 PS 多出的床戏文本按同一段处理，不因文本长度改变这段的 BGM 策略。


## 0102/2934 最终对决共享台词 BGM 修复（2026-12-27）

- 现象：红玫瑰 BGM 模式下，あずさ编 / 真弓编最终对决到「要は月明かりの中、幹彦の教授室の中に立った。」时响起 track 1「薔薇ノ木ニ薔薇ノ花咲ク」，但这两条分支此处应为静音。
- 原因一：gm_runtime_entry.tsv 的 0102/2934 入口行只属于 g06_s040（心中 END），但同一 rec 也是另外五条最终对决分支的共享台词；旧 SYNC_PS 在分支中途强制切到 track 1。
- 原因二：该句前 PC 的 BGM 停止命令 ip=374408 被逐行 common 策略丢弃，所以即使不去强制切曲，之前的曲子也不会停。
- 修复：入口行改为 SYNC_PS_FRESH，只在本场第一句（LastRecOf(chap) < 0）应用；gm_linepolicy_overrides.tsv 把 0102/2934 逐行策略手工设为 pc_only，允许 PC 停止命令通过。
- 实测：
  - g01_s046（あずさ编）、g03_s043（真弓编）：rec2934 BGMQ policy=2 queued=1 applied=1 dropped=0，BGMENTRY fresh-only skipped，不再出现 track 1，BGM 停止。
  - g06_s040（心中 END）干净进入：rec2934 BGMENTRY want=1 cur=-1 apply，仍播 track 1。
- 日志：_analysis/pc_psp_test/runs/bgmfix_2934_g01b/1_46.raw.log、...g03/3_43.raw.log、...g06clean2/raw_after_20261227_234931.log。
