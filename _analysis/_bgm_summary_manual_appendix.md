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
