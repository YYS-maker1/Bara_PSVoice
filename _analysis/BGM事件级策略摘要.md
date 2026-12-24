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
  - SYNC_PS：256
  - SYNC_PC：88
  - SKIP_PC_ENTRY：0
  - CONFLICT：1
  - UNRESOLVED：0
- 入口表的 `desired_track` = 该事件入口前、所选版本原始 BGM 状态；common 取 PS，PC-only 取 PC。PC-only 事件若入口行本身有 PC BGM cue，标 `SKIP_PC_ENTRY`，让原 PC 命令自己设置，避免覆盖。
- 入口查询键 = `(章, 事件第一句的旧条号)`，与 cue 表使用同一套旧条号；运行时只需 `(章, rec)`，不需要 event ID。

## 运行期实现（JPVoice.dll，2026-12-24）

- `JPVoice.ini` 的 `bgm=1` 打开事件级 BGM 接管；`bgm=0` 关闭，回到原 PC 行为。`bgmdebug=1` 只控制 BGM 日志，仍需 `verbose=1`。

- 钩 `RVA 0x30EE0`（PC 脚本 BGM 高级处理器）并安装脚本 VM 入口钩。PC BGM 命令不立即播放，而是进入队列；在**下一句显示台词**的 compose 时按 `bgm_runtime_linepolicy.tsv` 的逐行事件归属决定：common 丢弃，PC-only/无事件放行。这样连静态 SPT 线性抽取未覆盖的分支 BGM 命令也能按事件处理。事件逐行策略表共 40881 行。

- PS BGM cue **改用事件级台词对齐**：先把活动写真 PC 账本里的事件台词序列与 PS 全量显示台词（含旁白）对齐，再把每个 PS cue 挂到“下一句显示台词”对应的 PC 旧条号。旧实现按“下一句有声台词”挂点，中间隔着旁白时会把多个 cue 一起塌到后面同一句。事件第一句之前的 PS cue 属于上一段场景，不再注入（否则会覆盖ENTRY_SYNC）；序章不适用这条规则。已实测 `雨（光伸在学中）`：旧表把 track 23 / track 8 / stop 都挂在rec 611，雨前就变成 23→8→停止；新表保留入口 ENTRY_SYNC 的 track 5（鳥），rec 603 停止、rec 631 注入 track 23（自鳴琴）、rec 942 停止。PC 实测 rec 631 时 CGame BGM 字段为 23，rec 611 不再有旧的三连 cue。

- 序章（`op` / 运行时章 1000）也按 PS BGM 时间线处理：逐行策略覆盖 rec 0..814（尾部“オープニングを見ますか？”等菜单/UI条目不覆盖），注入 15 条 PS cue。PC 实测 rec 0 停止、rec 110 丢弃 PC 队列并停止→track 8，CGame BGM 字段为 7（track 8）。逐行序章策略 815 行。

- `event_bgm_entry.tsv` 的 ENTRY_SYNC 在事件第一句先同步 PS/PC 目标状态；同一点的 PS cue 随后注入。已实测事件入口 `rec=84` 将 BGM 从 track 9 切到 PS 的 track 25，并实测 0304 的 `お願い`/0105 主线的 PS cue 注入与 PC BGM 丢弃。

- 运行期表：`bgm_runtime_override.tsv`、`bgm_runtime_inject.tsv`（347 条）、`bgm_runtime_entry.tsv`、`bgm_runtime_linepolicy.tsv`、`bgm_runtime_chapters.tsv`。

- 注意：本摘要里的 1001 条 PC cue 是静态 SPT 线性抽取的集合；运行期的队列 + 逐行策略还覆盖未抽到的分支 BGM 命令，因此实际被抑制/放行的 PC BGM 点数会多于 1001。

## 当前限制

- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。运行期这些点默认按 PC（`bgmconflict=0`）；`bgmconflict=1` 可让 LINE 层的 mixed 点也丢弃 PC 命令，但不会补 PS，且可能误伤 PC-only 分支，未启用。

- 注入表仍按 `(章, rec)` 查询。若多个活动写真共享同一 PC rec 但 PS 路径不同，按 rec 合并后无法完全区分；事件入口 cue 已按第一句规则排除，剩余共享行需要更精细的运行时事件状态推断。

- `ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，已放入 `event_bgm_out_of_scope.tsv`；`op` 序章见上一节。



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
- 检测设置画面用的是 `CGame+0x270 == 0x0C` 且 `CGame+0x219C != 0`；蔷薇窗口为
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
