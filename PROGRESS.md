# 薔薇ノ木 復刻版 · JPVoice 当前状态（交接用）

> 最后更新：2026-12-11 10:31。**给下一个对话看的**：先读这一页的「0. 本轮进展」，再按需翻后面的章节。
>
> ⚠ **正在进行的大工程：场景对齐 / 台词级配对** —— 详见 **`_analysis/场景对齐_交接.md`**
> （活动写真场景清单、问卷答案 `_answer\scene_match.tsv`、场景锚定 `scene_anchor_rev.tsv`、
> 卡住的地方、以及要生成的 17 个 HTML 的完整规格）。续接工作先读那一份。

## ★ 2026-12-11：履历（追憶）回放做完（分支 `backlog-voice`，未发版）

**目标**：剧情画面滚轮朝上打开履历（界面标题「追憶」），滚轮翻页、右键退出 ——
以前履历里一句补丁语音都不响，现在**滚一格就播刚滚出来的那一句**。

**引擎侧实测**（序章，`verbose=1` 的日志）：

- 履历**不是**增量画，而是**每 47ms 把整页从头重画一轮**（`COMPOSE` 周期 47ms）；
- 每次 compose 的 `a4` 就是那一行的屏幕 **y**（行高 24px，104→440），一轮内单调递增、然后回绕；
- 履历行的调用点和正文不同（`ret=D29269` vs 正文那几条）；
- 滚轮一格 = 顶上新露一行、底下挤掉一行（实测 `12 176 14 15 16 17` → `11 12 176 14 15 16`）。

**做法**（`_jp/jpvoice.c`，`BlNote` / `BlPageEnd` / `BlPlayOne`）：

1. 沿用 RECBURST 的突发判定，但突发期间**记账**：按 compose 顺序攒这一页的 `(章,条号)`；
2. `y` 变小 = 又从页面顶端画起了 → 上一页画完；**连续两轮一模一样**才算"这页画好了"
   （刚进履历的第一轮常少认一条，不能当基准）；
3. 按**位置**挑要播的那条：**刚打开不播**（`blopen=0`；实测打开就播太吵）、
   往上翻 = 顶上刚露出来的、往下翻 = 底下刚露出来的；页面没变就不播；
4. 不播的四种：`vid=-`（问卷留空）/ `recvoice` 没这条 / 和刚播过的同一条 / 条号离邻居 >20；
5. **不动游标**（履历里不写 `SetLastRec`），所以退出后剧情照播；
6. 只认持续 400ms 以上的重刷，正文里连点跳过的两三帧突发不会误判成履历。

**ini 新开关 `blplay=1`**（默认开；0 = 退回 v1.1.4 的"履历里不播"）。

**实机验证**（读档 2026/12/10 15:35 序章走廊，前进 7 句后滚轮朝上）：

```
87828 BL-PAGE 6 n=6 prev=0 new=0 pick=5 cur: 12 176 14 15 16 17   ← 打开：挑最下面那条
87828 BL-SKIP 17 chap=1000 rec=17 vid=-                            ← 问卷留空
93781 BL-PAGE 6 n=6 prev=6 new=1 pick=0 cur: 11 12 176 14 15 16   ← 上翻一格
93781 BL-PLAY 11 chap=1000 rec=11 vid=22020001
93781 AV-PLAY 314 22020001 / 93797 WAVPLAY 0 file 48000hz 1ch 530538b   ← 真出声
```

`native=1`（发布档配置）同样：`BL-PLAY 11 → AV-PLAY 314 → NATIVE-PLAY 0 pz000314`。
退出履历后剧情继续 `REC2 18 → AV-PLAY 316`，没有多播。

**一键复测**：`python _analysis\bl_verify_run.py [1]`（重启游戏 → 读档 → 前进 7 句 →
开履历 → 上翻两格，截两张图）。新增辅助脚本：`game_click2.ps1`（客户区坐标点击，
每次重新 ClientToScreen）、`game_wheelmsg.ps1`（**必须 PostMessage WM_MOUSEWHEEL**，
这引擎不吃 SendInput 的滚轮）、`game_drag.ps1`（拖拽）。

**正章实测（0106 夜歩く・弐，用户新存的测试档 `sav\data3.sav`）**：
读档 → 前进 9 句 → 滚轮朝上。这一场 PC 一句原生语音都没有，听到的全是补丁语音：

```
88062  BL-PAGE 7 n=7 prev=0 new=0 pick=6 cur: 106 107 108 189 110 111 112
88062  BL-PLAY 112 chap=106 rec=112 vid=27070001    ← 打开：最下面（最新）
119875 BL-PAGE 7 n=7 prev=6 new=1 pick=0 cur: 108 189 110 111 112 113 114
119875 BL-PLAY 108 chap=106 rec=108 vid=26070002    ← 上翻一格
122078 BL-PLAY 107 chap=106 rec=107 vid=kn070025
152484 BL-PAGE 6 n=6 prev=6 new=1 pick=0 cur: 110 111 112 113 114 115
152484 BL-PLAY 110 chap=106 rec=110 vid=26070003    ← 修好之后 110 正常播
```

中途 `BL-NOV 103/104/105/254`（旁白）、`BL-SAME`、`BL-OUT` 都出现过；
右键退出后剧情继续 `REC2 116 → 117` 正常，没有多播。

**这一趟抓到一个真 bug（已修）**：页里第 4 行被认出 **189**（voice `kn070049`），其实该是 109
（两条记录文本完全相同，游标挑了别处那条）。最初的 `BL-OUT` 只看**紧邻**邻居，
于是旁边**合法**的 110 也被判成"离邻居太远"→ 该播却没播（`BL-OUT 110`）。
改成看"到页里同章其它条号的**最小距离**"后 110 恢复（`BL-PLAY 110`）。
复现/验证记录见 `_analysis\履历回放.md` §6.2。

**♪ 按钮（点它就重放这一句，`blbtn=1`）**：引擎只给"脚本里有 voice 指令"的行画 ♪，
我们补的行它不知道，所以自己补一个 ——

- **画**：合成钩子在引擎读文本**之前**调用（`JV_HookCompose` → `JV_OnCompose` → trampoline），
  所以在引擎的文本缓冲行首插一个 ♪（cp932 `81 F4`），引擎自己就把它画在文本最左边
  （说话人名字那一列）。每 47ms 重合成一次 → 每轮都插；插之前看行首有没有（幂等）；
  读的时候先剥掉再喂 `RecProbe`，否则第二轮就认不出。
- **只插本轮第一次出现的那一行**：折行的第二屏（`RECCONT`）不插，否则一句长台词两个 ♪。
  （这里踩过：第二屏单独也能靠 16 字锚窗认上同一条 → 现在 `BlNote` 返回"是否新条目"。）
- **点**：后台线程 10ms 轮询左键（worker 的 40ms 会漏快按），命中框就 `PlayMapped`，
  日志 `BL-CLICK rec=… vid=… at=x,y`。
- **坐标（实机量的）**：客户区文本左上角 = `(a3+14, a4+11)`，行距 24px；
  按钮框 `x∈[a3+2,a3+40]`、`y∈[a4-2,a4+26]`。量法见 `_analysis\_blrows.ps1`（截图逐行量亮度）。

实机（两章都验过）：序章 `BL-CLICK 16 → AV-PLAY 315`、`BL-CLICK 18 → AV-PLAY 316`；
0106 `BL-CLICK 107/108/110 → AV-PLAY 6985/432/433`。剧情画面和正文没有多出任何 ♪。

跟原生 ♪ 的差别：原生是引擎画在固定列（`x≈78`）的粉色音符，我们这个是白色的文本 ♪、
贴在这一行文本最左边（`x≈110`），所以那一行正文会整体右移一个字。

**三个现成的测试存档**（`文档\CYCrose\bara_re\sav\`，读档画面第 1 页；
画面上显示的时间是游戏内时钟，不是文件时间）：
`data2` = 日金 夜歩く壱（自带原生语音）、`data3` = 夜歩く弐（纯缺口）、`data7` = 序章（原生 + 补丁）。
以后测履历/补音直接用这三个档，别再去附录里绕（附录的「写真帳／活動写真」点进去都是 CG 鉴赏）。

**细节与已知限制**：见 `_analysis\履历回放.md`。
最大的一个：页里出现"别处的同一句"时会认错条号（序章 `うわっ！` 认成 176，该是 13），
现在用 `BL-OUT` 兜底（宁可不播），要根治得做页内连续化。

---

## ★ 2026-12-11（五）：v1.1.5-beta 已上传 GitHub（pre-release）

**https://github.com/YYS-maker1/Bara_PSVoice/releases/tag/v1.1.5-beta**

- tag `v1.1.5-beta`（target `main`，远端 commit `011c3e4`），勾了 **pre-release**（Latest 仍是 v1.1.4）
- 标题：`语音补丁 v1.1.5-beta（履历回放 + ♪ 按钮）`；正文 = `发布\release_notes_v1.1.5-beta.md`
- 附件（哈希已核对，与本地一致）：

| 附件 | 大小 | SHA256 |
|---|---|---|
| `voice_patch_v1.1.5-beta.zip` | 645.2 MB | `e3581f57…8fbce34` |
| `source_v1.1.5-beta.zip` | 11.3 MB | `a83b42de…216cf158` |

顺手把附件命名对齐了历次约定（`voice_patch_vX.zip` / `source_vX.zip`），
所以本地那个 `Bara_re_语音补丁_v1.1.5-beta.zip` 已改名为 `voice_patch_v1.1.5-beta.zip`
（`成果归档\发布\` 里的硬链接仍指同一份数据，只是名字还带旧前缀）。

---

## ★ 2026-12-11（四）：分支 `backlog-native-id` —— 履历 ♪ 走引擎原生通道（机制已通）

**目标（用户定的）**：把补丁语音做成引擎眼里的**一等公民** —— 引擎自己知道"这一行有语音、
id 是 `pzNNNNNN`"。做到的话，♪ 由引擎画、点击由引擎接、播放走引擎 `PlayVoice → LoadPack → 通道`，
音量/混音/人物音量/**自动模式等语音结束** 全都自动成立。

**这一晚挖到的（静态 + 实机都对上了）**：

- `CCommonBackLog`（vftable `0x589460`）的 slot 15（`0x498B80`）里，`0x498E12` 起 30 字节
  就是"点 ♪ 回放"全过程：
  `shl edx,4` → `add edx,[esi+0x1E0]` → `cmp byte[edx],0` → `push edx` → `call [CGame+0x104]`
  （= `0x429810` = PlayVoice）。
- **`[CCommonBackLog+0x1E0]` 是"每视觉行 16 字节"的 voice id 表**：`char id[16]`，首字节 0 = 无语音。
  它既决定 ♪ 画不画，也决定点 ♪ 放什么。
- 实机三颗原生 ♪ 的 id 指针差是 16 的整数倍（+0x20=2 格、+0xC0=12 格）→ 步长 16、索引 = 视觉行。
- **写进去就生效**：poke 一个 `pz000315` 到空格子 → 引擎自己画出粉色 ♪ → 点它 → `PV pz000315`
  → （第一次 `LOADMISS`，这一局还没加载过 pz 包）→ 按 F8 强制加载后再点 → `LOAD pz000315` → 原生播放 ✓
- 表**跨帧持久**（写一次 30 秒后还在）。

**顺手加的诊断日志**：`PVRET`（PlayVoice 的**调用者 RVA**）、`PVID`（id 指针）——就是靠这两条
从"点一下"直接定位到 `0x498E2C` 和 id 表的。以后挖别的函数照抄（stub 里取 `[esp+36]`）。

**⚠ 一个必须处理的坑**：点 ♪ 走 `PlayVoice→LoadPack`，这一局若还没加载过 `pz` 包，
第一次是 `LOADMISS`（静音）→ DLL 启动后要**预热一次**（`CallLP(g_audioMgr, "pz000001")`）。

**还没做（下一步）**：钉死表基址（静态搜 `.text` 里位移 `0x1E0` + 附近 `shl reg,4`，找"写表"那段）、
行号 ↔ (章,记录号) 对上（并行 0x200 文本表是线索）、DLL 里写 id、预热 pz 包、然后把 `blbtn` 关掉；
之后再评估正文（自动模式等语音结束、人物音量）。

**文档**：`_analysis\履历原生通道.md`（结论/地址/待办/落地草图）、
`_analysis\逆向经验_反汇编与内存.md`（方法论、工具、环境坑，**下次先读这份**）、
`_analysis\交接_2026-12-11_原生通道.md`（给下一个对话的交接 + 开场话）。

---

## ★ 2026-12-11（三）：v1.1.5-beta 打包完成（预览版，待上传）

用户拍板：履历回放这块"先发一版 Beta"（正文播放逻辑与 v1.1.4 相同，只多了履历相关的东西）。

**发布目录 `发布\v1.1.5-beta\`**（11 个运行时文件 + 3 份文档）：

- 与 v1.1.4 相比**只有两个文件变了**：`JPVoice.dll`（`D037F4BC…9980DAE`，551,936 B）和
  `JPVoice.ini`（加了 `blplay=1` / `blbtn=1` / `blopen=0`）。其余 9 个文件的哈希与 v1.1.4 完全一致。
- `cdvaw\pz.vpk` / `pz.vtb` 用**硬链接**指向 v1.1.4 那套（10,025 条），不占双份空间、内容一致。
- 发布档 ini 自查通过（native=1 / voicedir 空 / verbose=0 / recprobe=0 / blplay=1）。
- `mk_release.py --version v1.1.5-beta --prev v1.1.4 --notes 发布\notes\v1.1.5-beta.md --write-history`
  生成 `VERSION.md` / `安装说明.md` / `JPVoice.sha256`，沿革表已追加；`--check` 三项全过。
- 包：`发布\Bara_re_语音补丁_v1.1.5-beta.zip`（645.2 MB，tar 打包 12.8 s）、
  `发布\source_v1.1.5-beta.zip`（11.3 MB，源码/文档 449 个条目）。

**注意两处坑**（发布流程里已记）：

1. `tar -a -c -f <绝对路径含中文>` 会失败（PowerShell 5.1 传给 tar 的路径被转码搞坏），
   要 `cd` 进目录用**相对文件名**；`Push-Location` 带中文路径在子 powershell 里同样可能失败。
2. `Add-Type -AssemblyName System.IO.Compression.FileSystem` 在 5.1 里不生效（`ZipFile` 类型找不到），
   所以打包改用 `tar.exe`（bsdtar 3.8.9 自带 zip 支持）。

**下一步（要人来做）**：把 zip 传到 GitHub Release（tag `v1.1.5-beta`，勾 **pre-release**），
正文用 `发布\release_notes_v1.1.5-beta.md`。仓库本身没有 remote，`gh release create` 要先配 remote。

**归档**：`成果归档\发布\` 已放 `release_notes_v1.1.5-beta.md` / `VERSION_v1.1.5-beta.md` /
`安装说明_v1.1.5-beta.md` / 发布包（硬链接，不占双份）；`05_文档\notes\` 同步了版本说明与 `history.tsv`；
归档 README 的"同步状态"已改成 v1.1.5-beta。

---

## ★ 2026-12-11（二）：发版脚本参数化 —— 文档里的数字全部算出来

**问题**：`_analysis\mk_release_114.py` 把 `v1.1.4`、`10,025`、`9,496`、`30,348`、`15,193`、
`11,717` 全写死在模板里，换个版本要改十几处，而且**已经写错过三个数**（见下）。

**新脚本 `_analysis\mk_release.py`**（旧脚本保留、不再用）：

```
python _analysis\mk_release.py --version v1.1.5 --date 2026-12-11 \
       --prev v1.1.4 --notes 发布\notes\v1.1.5.md [--dir 发布\v1.1.5] [--dry-run 目录]
python _analysis\mk_release.py --version v1.1.4 --check     # 自查 sha256 + 文档数字
```

- 版本号/日期/分支 = 参数；大小与 SHA256 = 发布目录里的文件；
- map 行数与 key 数、idx/recs/recvoice/chara 条数 = 数文件的数据行（跳过 `#`）；
- 语音包条数 = `pz.vtb` 大小 ÷ 12；章节清单 = `recs` 里出现过的章号；
- "比上一版多 N 条" = 直接数上一版发布目录的 `pz.vtb`；
- 版本说明（这一版写了什么 / 沿革那一行 / 安装说明要点 / 已知限制）来自
  `发布\notes\<版本>.md`，一节一个 `# 标题`；
- **发布档 ini 自查**：native≠1、voicedir 非空、verbose≠0、recprobe≠0、没有 blplay=1 都会当场喊出来；
- 历史表读 `发布\history.tsv`（已按 v1.1.4 文档生成，10 行）。

**验证方法 = 用它重放 v1.1.4 再逐行比对**（`_analysis\发版流程.md` §6 有命令）：
除下面三个数字与有意新增的内容（伪章行、`blplay` 两行、"履历里没声音"排错行）外，
与已发布的 `发布\v1.1.4\{VERSION.md,安装说明.md}` **逐字节一致**。

**顺带查出三个手打错的数字**（已发版的不改，下一版自动修正）：

| 项 | 文档写的 | 实际 |
|---|---|---|
| `JPVoice.map` 行数 | 38,631 | **38,632**（旧脚本"行数−1"想跳过注释，但 map 没有注释行） |
| `JPVoice.chara` 条数 | 11,717 | **11,715**（旧脚本把 2 行 `#` 注释也算了） |
| v1.1.3 语音包条数 | 9,496 | **9,292**（口头数字，没跟 `pz.vtb` 对过；所以"多 529 条"实际是"多 733 条"） |

**下一版草稿**：`发布\notes\next.md`（履历回放那一版），试算产物在 `_tmp\rel115\`
（`--dry-run` 生成，`_tmp` 已加进 .gitignore）。

**注意**：`发布\` 整个目录在 .gitignore 里，所以 `发布\notes\`、`history.tsv` 不入库 ——
已同步一份到 `成果归档\05_文档\notes\`。

**⚠ 工作树的 `cdvaw\pz.vpk/.vtb` 还是 v1.1.3 的 9,292 条那套**（`pz.vtb` 111,504 B），
发布包里的是 10,025 条（`pz.vtb` 120,300 B）。用 `native=1` 在**工作树**里试玩时，
序章那 529 条新语音会缺；要按发布档行为测，得把发布包的 `pz.vpk/.vtb` 拷进工作树
（或先把 `native=0` 用 `voicedir` 那套）。

---

## 0. 本轮（2026-12-08 下午~夜）进展速览

**现在能玩的状态**：主目录 `D:\Cyc Rose\Bara_re` 已经是"原生通道版"，用 `StartJP.exe` 启动即可，
补的 9,292 条语音由**引擎自己**播放（音量/静音/角色音量都跟游戏设置联动）。

### 0.1 已经做完并验证过的

| 项 | 状态 | 关键位置 |
|---|---|---|
| 原生通道（引擎播 `cdvaw\pz.vpk`） | ✅ 实测多场景 | `NativePlay()` / `PumpPlay()` in `_jp\jpvoice.c` |
| 全量语音包 48kHz 9,292 条 / 631MB | ✅ | `_analysis\mkpzvpk.py`（`encode` + `stitch` 两段式）、`_dist\pz48`、`_dist\release` |
| 响度对齐 | ✅ 统一 -5.3dB（44 对同源样本中位差） | `mkpzvpk.py` 的 `GAIN_DB` |
| 音声滑条 / 音声静音 / 总音量 | ✅ | `ReadVoicePct()`(+0xF8)、`ReadVoiceMuted()`(+0x108)、`SetVolume` 钩子里改写引擎的写入 |
| 登场人物別音声 | ✅ 启动/回菜单时静默预热 8 角色 | `SeedOneChara()`、`JPVoice.seed`、`_analysis\gen_seed.py` |
| 语音 ID → 角色 | ✅ 11,715 条离线表 | `JPVoice.chara`、`_analysis\gen_chara.py` |
| 换句时停掉上一条 | ✅ | `StopPrevVoice()`；通道参考只认"真实语音"的 `PlayChannel` 调用 |
| 没有 `voices.pak` 时条目号丢失 → 静音 | ✅ 已修 | `PlayMapped()` 里 `if (g_pakN \|\| g_native)` |

### 0.2 ✅ 已解决：句子后面多出一段"另一个角色的声音"（尾音问题）

现象：`ha?` / `naa?` / `はしたたしい` 等句子播完后，多出一小段听起来像**另一个角色**的声音。

**根因（逐样本证据，2026-12-08 22:50）**：引擎把一条 Ogg 只解码到**最后一个非 EOS 页**的
granule 就停，但播放缓冲按 WAV 头声明的 `data` 长度**整块**走；声明比它长的部分不会被清空，
而是从它内部的 scratch 里整段拷过来 —— scratch 尾部还留着上一次解码的内容，也就是**上一条
语音的 PCM**。缓冲地址复用只是让这段残留更容易被听到。

- `pz006986`（「は？」`data`=70830）实测：0~21,184 样本与包里一致；21,184~35,414 **逐样本等于
  `pz000432` 的同一段**（差 >64 的样本 **0 个**，相关 **+1.0000**）。
- 新缓冲建好后整块清零（`PZZERO`）**没用** —— 引擎随后照样把整块覆盖成 scratch 的内容，
  这一步反而证明了"是引擎写进来的"，不是内存复用残留。
- 7 条实测截断点都落在「倒数第二个 Ogg 页的 granule」上（`pz000432` 是例外，因为它那块缓冲
  是全新分配的，尾部本来就是 0）。

**修复**：把 `data` 写成「最后一个非 EOS 页的 granule」×2 —— 声明长度 == 引擎真正写入的长度，
缓冲刚好被吃满，没有残留。工具 `_analysis/pz_trim_tail.py`（原地改 + 回滚表），
`_analysis/mkpzvpk.py` 的 `entry_bytes()` 生成新包时也会自动这么写。

- 已铺：`cdvaw\pz.vpk`（9,234 条）、`_dist\pz48\pz.vpk`（9,241）、`_dist\release\cdvaw\pz.vpk`（9,232）；
  回滚表是同目录的 `*.trimrollback.tsv`（条目 / 偏移 / 旧值 / 新值）。
- 代价：每条丢掉 G 之后的尾部（中位 367ms，基本都是录音自带的静音）。抽查 400 条里 68 条会切掉
  3~44ms 的**字尾衰减**（-30dB 以上）；全库 p90 = 56ms / p99 = 118ms / 最大 159ms。
  实测这七句台词一个字没少，听感无影响。
- 想连这点尾巴都不丢的话，下一步是给每条在编码前多垫 ~4 秒静音（让最后多出一个纯静音页），
  再按同一规则裁 —— 需要重编码全包；当前取舍是先修掉"幻听"。
- **实测确认（2026-12-08 23:0x）**：七条（6985/432/6986/433/563/434/564）复跑，尾音消失，
  换句也正常；缓冲长度变成 270720/390016/… 与新的 `data` 一致，dump 里再无上一条的 PCM。

配套留下的诊断（以后还会用到）：`mixdump`/`pzdump`、`MIX`、`DSREG`、`DSPLAYREG`/`DSTOPREG`、
`DSLOCKREG`、`PZZERO`，以及 `_t300/_t1000/_t2000` 延时快照；离线看
`python _analysis\mix_dump_report.py`。注意 `PZTAIL` 的 `tailrms` 是在 `Lock` 里量的，
那时引擎还没写数据，**不能**用来判断"尾部静音"。

**新发现的一条限制**：引擎**只解码到最后一个非 EOS 页**这一点，也意味着 Ogg 的最后一页
（EOS 页）永远不会被解码——以后改打包方式时要记住。

> 回滚：新 DLL 之前的版本备份是 `JPVoice.dll.bak-20261208-2128`（494592 字节）。

参考数据：录屏 `C:\Users\Cecil\Videos\Captures\薔薇ノ木ニ薔薇ノ花咲ク_復刻版 2026-12-08 21-04-33.mp4`，
音轨已抽成 `_dist\rec.wav`（41.92s / 48k 单声道），尾音片段 `_dist\tail_*.wav`。

### 0.3 工具与数据（本轮新增）

- **全量语音库（PC 格式）**，2026-12-08 深夜做完：
  - `_analysis\psp_extract_voices.py` —— PSP `_analysis\psp\afs02.afs` 全量解包。PSP 语音是
    CRI **AHX = MPEG Layer II / 40kbps / 22.05kHz 单声道**（`enc=0x11`），必须按 `.ahx` 喂
    仓库自带的 `_analysis\tools\vgm\vgmstream-cli.exe`（当 ADX 解析会失败）。
    产出 `_analysis\psp_voices\<条目号>.wav` **15,204 条**（0 失败；前 30 条是 BGM）。
  - `_analysis\encode_all.py ps2|psp` —— 无条件把每条编成 **PC 格式**：
    44B WAV 头（PCM ch=1 22050Hz，`data`=解码帧数×2）+ Ogg Vorbis q0.1(≈85kbps)，
    与游戏自带 `cdvaw\ka.vpk` 逐字段同构。产出 `_tmp_pc\{ps2,psp}\<条目>.bin`，
    两套各 **15,204 条**（合计 30,408 条，1.2GB；可断点续编）。
  - `_analysis\stitch_pc.py ps2 pa` / `psp pb` —— 拼成引擎能吃的容器（0x40 banner +
    条目 + 12B/条 vtb）→ **`cdvaw\pa.vpk`（693MB，PS2 全量）**、**`cdvaw\pb.vpk`（628MB，PSP 全量）**，
    ID `pa%06d` / `pb%06d`。引擎按 ID 前缀懒加载，不引用就完全不占运行时。
  - 清单：`_dist\pc_manifest.tsv`（30,408 行：pack / id / source / entry / frames / dur_s / bytes / kind）
  - 数字：每套 **voice 15,174 条（15.25 小时）+ bgm 30 条**；两套一一对应。
  - ⚠ 这两套是"标准 PC 条目"（`data` = 解码帧数，**不裁尾**）。要装进**游戏里实际播放**的
    包（如 `pz.vpk`）时必须先过 `pz_trim_tail.py`，否则会重现 §0.2 的"尾音残留"。
- **PS2 与 PSP 的关系（校对用）**：两版是**同一批录音**——15,204 条一一对应、**时长逐样本相同**；
  PSP 解码后有固定延迟（约 481 样本 @22.05k，MPEG L2 解码器固有）。音质 PS2 源（48k PCM）
  明显好于 PSP（40kbps MP2），所以**补缺优先用 PS2**，PSP 用来校对/对照。
  差异清单：`_analysis\ps2_psp_diff.py` → `_dist\ps2_psp_diff.tsv`（每条自找最佳滞后 +
  时长差 + same/soft/DIFF/LEN/MISSING 判定）。
- `_analysis\mkpzvpk.py` —— PS2 语音 → `cdvaw\pz.vpk/.vtb`（`test` / `build` / `encode` / `stitch` / `verify`；
  注意 `entry_bytes()` 现在写的是"引擎实际会写入的长度"，见 §0.2）
- `_analysis\pz_trim_tail.py` —— 把已有 vpk 的 `data` 长度原地改成"最后一个非 EOS 页的 granule"（含回滚表）
- `_analysis\gen_chara.py` —— 语音 ID → 角色（11,715 条，输出 `JPVoice.chara`）
- `_analysis\gen_seed.py` / `gen_seed2.py` —— 每角色一条预热语音（输出 `JPVoice.seed`，用的是 `spt\voiceflag.tbl`）
- `_analysis\dump_last.py` —— 把最近播过的语音从包里解成 WAV（人耳验证用）
- `_analysis\analyze_tail.py` —— 在录屏音轨里定位我们的语音并切出"之后 600ms"
- `_analysis\re\_memscan.py` / `_memsnap.py` / `_volslider.py` / `_rtti_vt.py` / `_vt_imports.py` / `_xref_vt.py` / `_dis1.py`
  —— 跨进程读内存、整进程快照 diff、RTTI/反汇编等逆向工具
- 音色/角色关键偏移：`CGame(RVA 0x1AE554) + 0x364 → 声音设置对象`，`+0xF8` 音声%、`+0x108` 音声静音

### 0.4 发版包与 git

- 发版包：`_dist\release\`（634MB，含 `使用说明.txt`；`cdvaw\pz.vpk` 631MB）
- 仓库：分支 `native-channel`，约 50 个提交，仓库本体 ~15MB（`_dist`、内存快照都在 `.gitignore` 里）
- **⚠ 没有配置远程**：`git remote -v` 为空，推送到 GitHub/Gitee 需要先给仓库地址；
  并且 **631MB 的语音包不能进 git**（单文件 100MB 限制），要走 Releases/网盘。

---
## 0.1 两条线，别搞混

| 分支 | 内容 | 状态 |
|---|---|---|
| **`master`**（`4e45f53`） | 已发布的稳定方案：DLL 抓屏幕文本 → 查 map → waveOut 播 PS2 语音 | **可用，不要动** |
| **`native-channel`**（`a43b631`） | 正在做的"让补的语音走引擎原生通道"（目标：back log 出现 ♪、音量跟游戏联动） | 进行中，链路验证到 90% |

工作目录两个，别交叉污染：

- `D:\Cyc Rose\Bara_re` —— 主目录，**稳定版 DLL（472064 字节）**，玩家在用的
- `D:\Cyc Rose\Bara_re-native` —— 试验副本，`JPVoice.dll` 已是**带探针的新版**，
  `JPVoice.ini` 里 `hooks=1 probe=1 id=pz000001`，`cdvaw\pz.vpk`+`pz.vtb`（2 条测试语音）

> 新对话请直接在 `native-channel` 分支上继续；master 冻结。

## 1. 稳定方案（master）现状

- `.vmc` 已解开，「屏幕台词 → PS2 语音」配对完成，接进游戏自动播放。
- 17 章 / 40,178 条行记录 / 14,319 条可配对；PC 已配音的自动跳过。
- 离线验证：**召回 97.17% / 精确 99.63%**；游戏内实测对话命中 88%。
- 发布形态：`StartJP.exe` + `JPShim.dll` + `JPVoice.dll` + `JPVoice.ini`
  + `JPVoice.map`（28,617 行）+ `JPVoice.idx` + `voices.pak`（9,455 条 / 366MB / 24kHz IMA）
- 日志：`%TEMP%\JPVoice.log`（`AV-PLAY` 命中播放 / `AV-PC` PC 本来有 / `AV-NOMAP` 没配上）

## 2. native-channel 已经确认的事实（有日志证据）

1. **引擎音频 = DirectSound**：`Bara_re.exe` 只从 `WINMM` 导入 `mixer*`/`timeGetTime`；
   `DSOUND.dll` 只导入 1 个函数，还是**序号 11 = `DirectSoundCreate8`**。我们自己的 waveOut 是另一套。
2. **语音包前缀没有白名单**：`LoadVoicePack`（RVA `0xFF880`）取 ID 前两位 → `sprintf("cdvaw\%s.vtb")`。
   所以放 `cdvaw\pz.vtb` + `pz.vpk` 就能用 `pzNNNNNN`。
3. **`PlayChannel` 就是每句配音入口**（RVA `0x30AF0`），ID 字符串在 `obj+0x6ED8+ch*64`。
   实跑证据（附录-活动写真 → 夜歩く壱）：`PC 0 ka070001` + `LOAD … ka070001`。
   （早期"钩子不在配音路径上"的结论是错的，那两次只是没走到有配音的台词。）
4. **`.spt` 的 VM 分发器在 `0x6EE00–0x6F300`**，操作码就是 `0x3333xxxx/0x6666xxxx/0x2222xxxx`
   （`cmp edi,0x33330009` / `push 0x33330008`）。以后要读/改脚本从这下手。
5. `nya\scenevoice.xtx`（954 行明文）是**活动写真/场景回想**用的表：
   `@sc<场景> <语音ID 或 !占位> <说明>`；`夜歩く壱` 有条目，`夜歩く弐` 是 `!mt000000`。
6. `spt\voiceflag.tbl`（32 字节头 `VOICEFLAGANDNAME` + `u32 7250` + 7250×16）是**语音鉴赏**用的，不是每句台词的表。
7. `init2\*.fxf` / `spt\*.spt` 都是 **XOR 0xFF** 明文；`init2\game.fxf` 是引擎配置（`startMessageFlag` 等键）。
   `autoDebugMode` 加进去没用，已还原原文件（备份 `game.fxf.bak-orig`）。

## 3. 差最后一步（新对话从这里开始）

`F8` 通道模式（写 ID 进通道槽 + `CallPC`）第一次实测**崩了**：`0xc0000005`，fault offset `0x6`
——因为硬编码了通道 7，而引擎只用通道 0，读到垃圾 ID 字符串。
**已修**：改成 `g_lastCh`（缺省 0），`a43b631` 已 commit、已 build、已覆盖到副本。

所以要做的只剩：进「夜歩く壱」→ 等 `PC ka070001` → 按 F8 → 期待

```
NATIVE-PC 0 pz000001
LOAD …     pz000001
```

### 2026-12-08 15:4x 实测：通道打通了（♪ 还差最后一环）

`hooks=1` 起 `Bara_re-native`，引擎自己续在「夜歩く壱」，按了 5 次 F8，日志每次都一样：

```
30454  NATIVE-PC  0  pz000001          ← 写槽 + CallPC，用的是引擎真实通道 0（g_lastCh 修对了）
30469  LOAD  625489656  pz000001       ← 引擎按前缀 pz 懒加载了 cdvaw\pz.vtb/.vpk
30469  DSSTOP  0  1075F0 30D91
30469  DSBUF   800673544  bytes=113932 flags=180C8 tag=1 ch=1 rate=22050 bits=16
30469  DSLOCK  113932  30D91           ← 引擎自己建 DirectSound 缓冲、自己填数据（213ms 后出声）
```

113,932 B = 2.58s @22050 单声道 = `pz000001` 那条（`mi020001`）。**手动听到的是幹彦的声音，进程没崩。**

**但 back log 的 ♪ 回放不是原生通道**：点 ♪ 时日志是

```
175735  DSBUF bytes=3888 ...        ← ♪ 按钮音
176938  PV    617566296  ka070001   ← PlayVoice(self, id)，栈 298BF 3B603 …（在 0x29810 内部）
176938  LOAD  625489656  ka070001
176938  DSBUF bytes=94500 ...       ← 2.14s，要的原始录音
```

结论：**back log 记录里自己存了一份语音 ID（脚本 voice 命令写进去的 ka070001）**，
回放走 `PlayVoice(self, storedId)`，跟通道槽无关（我们 30454 把槽改成 `pz000001` 也没影响回放）。
缺口行在脚本里根本没有 voice 命令 → 记录里 ID 为空 → 不会有 ♪，F8 只能"替它出声"。

→ 真正的最后一环是**在"每句台词入 back log 时写 ID"的地方动手**（ID 为空就换成 `pzNNNNNN`），
成功则 ♪ 出现、点 ♪ = `PlayVoice(pzNNNNNN)` = 引擎自己放我们的录音。
线索：exe 里 `backLogDisableCheckFlag` / `quickBacklogButtonCreateFlag` / `Load : PlayVoice` 这几条字符串。

对照实验（同一晚）：进「夜歩く弐」（PC 一句配音都没有）按 F8 —— **出声了（幹彦），但 back log 里这行没有 ♪**。
即缺口行"引擎帮我们播了"也不会进记录 → 必须在记录层动手，F8/通道注入补不出 ♪。

RE 进度：exe 带完整 RTTI，已定位
`CCommonBackLog` vftable `0x589460`、`CCommonPrintMessage` vftable `0x588540`
（工具 `_analysis\re\_rtti_vt.py` / `_vt_imports.py` / `_xref_vt.py` / `_dis1.py`），
下一步在两者里找"追加一行 + 8 字节语音 ID"的那个函数。

### ✅ 2026-12-08 16:xx：原生通道全线打通（`native=1` 已在副本跑通）

**CGame 全局指针（关键发现）**：`PlayChannel` 钩子只在"这句本来有配音"时才被调用，
纯缺口场景（夜歩く・弐 / 0109 整章）里它一次都不响 → `g_gameObj` 恒为 0 → F8 只会 `NATIVE-NOTHIS`。
从构造函数里挖到了全局：

```
00406026  mov dword ptr [0x5AE554], eax     ; CGame* 存进全局（RVA 0x1AE554）
0040602B  mov dword ptr [eax], 0x568cf0     ; 紧跟写 vtable（RVA 0x168CF0）
```

活进程校验：`[base+0x1AE554] = 0x24024768`，`*该指针 = base+0x168CF0` ✓。
DLL 的 `GameObj()` 现在：`g_gameObj` 为 0 时读全局 + 校验首 4 字节是 CGame vtable + SEH 兜底。

**全量原生包**：`_analysis\mkpzvpk.py`
- `ps2_voices\<AFS条目号>.ogg`（48k PCM）→ FFT 重采样 22050 → Ogg Vorbis（libsndfile，q0.1 ≈ 85kbps）
- 条目 = 44 字节 RIFF/WAVE（`data` 长度写解码后 PCM 字节数）+ OggS，格式逐字段对齐 `cdvaw\mi.vpk`
- ID = `pz%06d`（六位 = AFS 条目号）→ 运行时 `语音ID → JPVoice.idx → 条目 → pz 号`，不用额外表
- 产物：`_dist\pzpack\pz.vpk` **350.5 MB / 9,292 条**，`pz.vtb` 111,504 字节（9,292×12）

**DLL**：新增 `native=1`
- `PumpPlay()` 里：`k = LookupIdx(id)` → `NativePlay(k)`：`pz%06d` 写进 `obj+0x6ED8+ch*64` → `CallPC(obj, ch)`
- 拿不到对象/条目 → 自动回退 `voices.pak` + waveOut（原路径不变）
- 日志：`NATIVE-PLAY <ch> <pzID>`；同时保留 `AV-PLAY <条目> <语音ID>`

**实测（夜歩く・弐，全程不按键）**：7 条 `NATIVE-PLAY`（`pz006985 pz000432 pz006986 pz000433 pz000563 pz000434 pz000564`），
每条都对应真实台词、由引擎自己创建 DS 缓冲播放，无回退、无崩溃、无重叠。

**还没做**：back log 的 ♪（见上一节：记录层 hook）。



### 2026-12-08 21:xx：换句/尾音问题排查记录

- **已修**：换成"和原版语音同一个通道"（只用"真的在播语音"的 PlayChannel 调用当通道参考，
  空 ID 的清通道调用 `PC-EMPTY 2/3` 会把通道带偏到 3 号 → 上一句在 0 号通道的原版语音不会被停）。
- **已修**：`PlayMapped()` 里"有没有 voices.pak"决定是否传条目号 —— 现在 pak 为空但 native=1，
  条目号丢失导致 worker 拿不到 pz 号、退回文件路径 → 静音（`AV-NOFILE 0`）。条件改成 `g_pakN || g_native`。
- **已加**：换句前显式 `Stop()` 上一条我们播过的缓冲（`PVOICE-STOP`）。
- **未解**：某些句子末尾会多出一两个音节（`ha?` / `naa?` / `はしたたしい`）。
  已排除的证据：
  1. 源文件干净（尾部 400ms RMS 衰减到 0）；
  2. 包内条目与源逐帧一致（差 0 帧），尾部有 200ms 静音；
  3. 引擎给我们的缓冲大小 == 声明的 `data` 长度，**两段锁定区的末端实测静音**（`tailrms=0 / tailrms2=-1`）；
  4. 从包里解出来另存的 WAV 人耳确认**没有**多余尾音。
  → 结论：多余声音是引擎播放侧引入的，不在我们数据里。
- **观察钩子结论**：`0x42FAD0` 和 `0x430200` 在正常台词流程里**从未被调用**（`VCMD`/`VCMD2` 计数为 0），
  所以"走引擎正规入口"要另找入口；这两个观察钩子留着无害（只写日志）。
- **下一步建议**：dump 引擎 44.1kHz 立体声混音流缓冲（`DSBUF bytes=352800 ch=2 rate=44100`）
  在我们播放前后的内容，看多出来的声音是从哪条流混进来的。

### ✅ 2026-12-08 19:xx：音量跟游戏设置联动（音声滑条 + 静音）

**现象**：补的语音比原版响；「音声」滑条和它左边的静音 checkbox 对新语音无效。

**三步定位**：

1. **响度**：44 对"同一批录音"（PC 包里有、也能定位到 PS2 源）测 RMS：
   PC 比 PS2 源低 **中位 5.30 dB / 均值 4.49**，所以 `mkpzvpk.py` 加 `--gain-db`（默认 **-5.3**），
   **对每条乘同一个系数**（不逐条归一化，保持相对音量）；打完包抽样 200 条中位 -24.0 dBFS，PC 参考 -24.9 ✓。
2. **引擎压根不给 pz 缓冲设音量**：引擎对**认识的**语音播放前会 `SetVolume`（音声 60% 时实测 `-4000`），
   对 `pz` 前缀它最后会设回 **0 dB** —— 我们设什么都会被它盖掉。
3. **换算曲线**：引擎是线性 dB `dsvol = (pct - 100) * 100`（100%→0，60%→-4000 = -40dB），
   不是我一开始猜的 `20·log10`（差 36dB，这就是"拉了没感觉"的原因）。

**滑条/静音字段**（整进程内存快照 diff 出来的，工具 `_analysis\re\_memsnap.py` / `_volslider.py`）：

```
CGame (exe 全局 RVA 0x1AE554) + 0x364  ->  声音设置对象
      +0xF8  = 音声百分比（60..100）
      +0xFC  = 80   +0x100 = 90      （另两档，没用到）
      +0x108 = 音声静音（1=开 0=静音）
```

（「総合音量」和它的静音走 WINMM `mixer*`，进程级，本来就会连我们一起压，不用管。）

**DLL 做法**：

- `DesiredPzVol()` = pzvol 强制值 > 静音(-10000) > `(音声%-100)*100` > 沿用引擎最近一次给它自己语音设的音量；
- 建缓冲时设一次、`Lock`（引擎填完数据）后再设一次；
- **关键**：在 `IDirectSoundBuffer::SetVolume` 钩子里，只要 `self == 我们那个缓冲`，就把引擎传进来的值**改写**成
  `DesiredPzVol()`（日志 `PZVOLFIX engine-asked=0 -> forced=-4000`），否则设完就被引擎覆盖。

**实测**：夜歩く・弐（纯缺口场景）音声最左 → 和原版一样几乎听不见；最右 → 正常；静音 → 完全没声。✓

### ♪ 调查结论（2026-12-08 17:xx）：判定为"必须改引擎记录结构"，暂缓

三次实验，把可能的路都排掉了：

| 实验 | 结果 | 结论 |
|---|---|---|
| 缺口行按 F8（写槽 + `CallPC`）后看 back log | 无 ♪ | 通道槽不等于记录 |
| 缺口行 F8 后**再推进一句**，看新句的 ♪ | 无 ♪ | 记录**不是**在执行时快照通道槽 |
| 有配音行按 F8 改槽后点 ♪ | 放的是 `ka070001`（原 ID） | 记录里存了自己的 ID 副本 |

静态侧证据：

- back log 的 ♪ 点击处理在 `0x48C31F` 附近（`CCommonPrintMessage` 区域）：
  `mov ecx,[edi+0x10]` → `push 0xa / push 7` → `call [eax+0x50]` = **按"第几条"从记录管理器查**，
  所以 ID 不在按钮、不在通道槽，只在记录里。
- `0x429DCE` / `0x42B096` 的 `rep movsd`（0x80 dword = 512 B = 8×64）是
  "记录 `+0x4E0` → `CGame+0x6ED8`"（读档/恢复方向），说明记录里确实带一份通道快照，
  但写入方向（槽 → 记录）对缺口行不成立。
- `RtlCaptureStackBackTrace` 从 `JV_OnText` 里返回 **0 帧**（shim 的 TextOutA 钩子是裸汇编、
  无 unwind 信息，walker 直接放弃），所以动态抓栈这条路要用别的手段（改 shim 记录返回地址、
  或静态 xref TextOutA 的 16 个调用点）。

要做完 ♪ 只有一条路：**在记录被创建的那一刻写入 `pzNNNNNN`** —— 即 hook 引擎"每句台词入记录"
的那一步（脚本 voice 指令之外没有别的触发点），需要先把记录结构摸清楚（字段偏移、行数上限、
语音 ID 字段/标志位）。难度和风险都明显高于已完成的部分（写错结构 = 崩）。

**当前取舍**：先按"原生播放已成立、♪ 暂缺"收尾；♪ 作为已知限制写进 README。
### ✅ 2026-12-08 17:xx：48kHz 高音质包（C 项）

- _analysis\mkpzvpk.py 加了 `encode` / `stitch` / `--procs` / `--out`：
  先逐条编码到 `_tmp\<idx>.bin`（可反复重跑续做），再拼成 vpk+vtb。
- 踩的两个坑（都在脚本里注释了）：
  1. `multiprocessing.Pool` 把整条 Ogg 当返回值回传 → 管道塞满、父进程卡死（6 个 worker 全 idle）；
     改成 worker 写临时文件、只回文件名。
  2. libsndfile 的 Vorbis 编码器在长语音上把 1MB 栈打爆（`0xC00000FD`，固定死在第 3573 条 = 条目 6019，
     16.3 秒）；改成"64MB 栈线程 + 32K 块写入"后通过。
- 产物：`_dist\pz48\pz.vpk` **682.5 MB / 9,292 条**（48000Hz 单声道 Ogg，`pz.vtb` 9,292 条）。
  22050 版仍在 `_dist\pzpack`（350.5MB），两套只换 `cdvaw\pz.vpk/.vtb` + 不用改 DLL。
- 引擎侧验证：`NATIVE-PC 0 pz010411` → `LOAD … pz010411`（不是 LOADMISS）；
  48k 试听（条目 10411，6.065s / 291,133 帧 / 48000Hz）人耳确认"声音正常、音质变好" →
  **引擎按 Ogg 流声明的采样率走，WAV 头只是长度壳子**。
- 未做：整段试玩（窗口焦点/点击映射还不稳，人工确认更省时）。

**♪ 调查的额外收获（内存取证）**：新工具 `_analysis\re\_memscan.py`（跨进程读内存 + 按字节串搜索）。
用它定位到 back log 记录区：**固定 0xA0=160 字节一条**，台词以 cp932 内联存放、NUL 补齐；
记录里**没有** `ka070001` 这种明文字符串形式的语音 ID（字段是数值/哈希），
所以"记录层补 ID"要先摸清这些数值字段的语义，仍是未完成项。




通了之后的收尾（按顺序）：

1. 写 `_analysis/mkpzvpk.py`：把 `voices.pak` 9,455 条转成 `cdvaw\pz.vpk` + `pz.vtb`
   （ID `pz%06d`；OggVorbis 22050Hz 单声道；WAV 头照抄 `cdvaw\mi.vpk` 里的现成条目）
2. DLL 加 `native=1`：屏幕台词匹配到语音时 → 填 `pz%06d` 进通道 → `CallPC`，失败回退 waveOut
3. 验证 back log 的 ♪ 能出现、点 ♪ 能回放；通过后把副本的改动合回 master

## 4. 自动化点游戏（血泪经验，能省很多时间）

- 游戏**每帧都会把自己挪回右下角**，所以每次点击前都要重新 `ClientToScreen(hwnd,0,0)` 取原点；
- 必须 `SetWindowPos(SWP_NOSIZE)` 挪到固定位置（如 `(60,60)`，客户端原点 `(72,107)`）；
- 用 **长按 450ms** 的 `mouse_event`；`PostMessage`、`keybd_event`、短点击引擎都不吃；
- 菜单命中区比文字宽很多：标题「付録」要点客户端 **(150,440)**（点 244 会进「続きから」读档画面）；
- 附录-活动写真（付録画面是三排蝴蝶标本）：`写真帳`/`活動写真`(中间)/`卒業記念`，
  中间蝴蝶在 **(576,444)**；
- 活动写真格子：日向要行 × 金子光伸列 = **(824,200)**（列宽约 112 客户端像素）；
- 场景列表：`夜歩く壱` = **(436,240)**，`夜歩く弐` = **(690,240)**，翻页 ▼ = **(590,710)**；
- **别同时开两个游戏进程**：两个实例会往同一个 `%TEMP%\JPVoice.log` 写，日志会串，排查会疯。

## 5. 文件map（改这些就够）

| 文件 | 作用 |
|---|---|
| `_jp\jpvoice.c` | DLL 主体（匹配 + waveOut + 三个引擎钩子 + `probe` DirectSound 探针 + `F8` 通道模式） |
| `_jp\shim.c` / `launcher.c` | 文本抓取 shim / 启动器 |
| `_jp\build.cmd` | 一键 build（vcvars32），产物在 `_jp\out\` |
| `_analysis\引擎语音机制.md` | **本次逆向的全部结论**（第 6 章，含 6.8/6.9/6.10 最新） |
| `_analysis\NATIVE_CHANNEL.md` | 原生通道方案与当前进度 |
| `_analysis\re\*.py` | 逆向小工具（PE 解析、xref、反汇编、vpk 探包、拼 pz 包） |
| `_analysis\eval\native-run-20261208\` | 本次实跑的日志留档（含 `PC ka070001` 那份） |

## 6. 数字备忘

- PS2：17 章 / 40,178 条记录 / 14,434 条有配音 / 14,319 条可配对
- PC：39,095 条文本段 / 18,577 条对话；PC 自带配音 7,250 条（`voiceflag.tbl`）
- 补的语音：9,455 条 pak 条目 / 366 MB / 8.8 小时
- map：28,617 行；pak：24kHz IMA ADPCM 4bit

---

## （旧记录 · master 时代）2026-12-08 发布形态

- 语音不再依赖 `_analysis\ps2_voices`（6.17GB），改成单文件 `voices.pak`（只含 PC 缺口）。
- DLL 自己解码（无外部编解码器），ini 里 `pak=voices.pak`；没有 pak 才回退到逐文件。
- 整个发布包 ≈ **325MB**；生成：`python _analysis\mkvoicepack.py build`（`--rate 48000` 可出 674MB 高音质版）。
- 自测：`JVTest.exe _analysis\testlines.txt play`；包自检：`PackDump.exe 10411`。

## （旧记录）ID 编号规律

- ID = 角色码(2) + 章节(2) + 编号(4)；每个 `.vmc` 对应一个章节（0106→07、0304→09…0607→18）
- 角色码：`ka,要 / mi,幹彦 / az,あずさ / ho,抱月 / sh,繁 / ma,真弓 / mt,光伸 / nr,憲実`（见 `spt\charaname.xtx`）
- 编号跟随剧情顺序（簇内 84~93% 递增），每个事件/场景占一个编号区间

### 0.2b 尾音：其实可以"一个字都不丢"（2026-12-10 上午）

§0.2 的裁法是**把 data 缩到"最后一个非 EOS 页的 granule"**，代价是那一页的音频
整页被丢。用 `_analysis/pz_fix_tail.py audit` 审计全库 9,292 条：

| 指标 | 值 |
|---|---|
| 最后一页被丢的音频 | 中位 **367ms** / p90 558ms / 最大 **2041ms** |
| 合计 | **3,618 秒** |

（与当年记的"中位 367ms"一致。这个包是 48kHz，此前若按 22050 算毫秒会翻 2.18 倍。）

**关键发现：Ogg 载荷本身是完整的**，当年只改了 44 字节 WAV 头里的 data。
所以可以纯字节级救回来，**不用重新编码**：

* `b1`（推荐）：在流尾追加一个 **0 段的空 EOS 页**，音频就全落在非 EOS 页里，
  解码器仍能看到合法的结束标志；data 写回完整样本数。每条 +27 字节，vtb 重算。
* `b2`：只抹掉最后一页的 EOS 标志。**尺寸完全不变**，可以原地打。

两种都只动 data 字段和末页标志位（+CRC），不碰任何音频样本。

离线验证：整包 9,292 条 verify 异常 0；随机 8 条用 libsndfile 解码，
data 与解码样本数逐条一致。产物 `_dist/pz_tailfix/pz.vpk`（+0.25MB）。

**待实机确认（关键未知）**：引擎是否真的把"非 EOS 的最后一页"也解出来。
成立 → 尾部完整、无残留，而且**仍然走原生通道**（音量 / ♪ / 自动播放都不受影响），
不必退回 DLL 自播。不成立 → 才考虑自播，代价是丢掉引擎侧的
"念完再翻页 / 自动播放等待"，人物个别音量与音量联动要自己算，
backlog 的 ♪ 仍要单独做。

### 0.2c 尾音：最终解法是**自播**（2026-12-10 下午）

引擎通道在字节层救不回来。实测证据：把 `pz.vpk` 里每条的末页 EOS 清掉、再追加一个
0 段的空 EOS 页（`_analysis/pz_fix_tail.py b1`），并把 `data` 写回完整样本数
（243,560 字节 / 121,780 样本）。结构完全合法（13 页、CRC 全对、seq/serial 连续），
引擎也读到了新头（DSREG bytes=243560），但**仍然只解码到 101,824 样本**
（= 原有截断点），之后填的是上一条语音的 PCM：

| 区段 | 缓冲 RMS | 源 RMS |
|---|---|---|
| 1.75s 之前 | 3014.1 | 3014.5（一致） |
| 2.25s 之后 | **1829.7** | **1.2**（源是静音） |

→ 结论：引擎的解码边界不受页结构影响，改包无用。

**改成 DLL 自己解自己播**：

- `_analysis/mkpak_from_pz.py`：`cdvaw/pz.vpk`（Vorbis）→ PCM → `JPVPAK2` 格式
  （DLL 已有的 IMA ADPCM 解码器）。9,292 条 / **806 MB** / 0 失败 / 编码 179 秒。
  48kHz · 4bit · 二阶预测，**SNR 中位 32.1 dB**（27.4–47.7）。
- ini：`native=0` + `pak=voices48.pak`（包放在游戏根目录）。
- `PlayPakEntry()` 前加 `ApplySelfGain()`：`DesiredPzVol()` 已把「音声滑条 + 静音 +
  登場人物別音声」合成一个百分之一分贝值，自播时直接乘到样本上（waveOut 没有每块
  缓冲音量）。日志 `SELFPVOL`。
- `AutoLine` 的「音声を続ける」分支：`native=0` 时上一条在我们的 waveOut 上，
  补 `StopWave()`。

**用户实测确认：不再有截断，也没有尾音残留；音质可接受。**

已知代价：体积 806MB（Vorbis 包 631MB）；「念完再翻页」失去引擎侧基础；
backlog 的 ♪ 仍缺。若以后能拿到 Vorbis 解码器（如 `stb_vorbis.c` 放进 `_jp/`），
可换回 631MB 的 Vorbis 包，尾音问题同样不复存在。

---

## 履历 ♪ 变成"引擎眼里的原生语音"（2026-12-11，分支 `backlog-native-id`）

履历里"我们补过音"的行，现在由 **DLL 把 `pzNNNNNN` 写进引擎自己的 voice id 表**，
于是 ♪ 是引擎画的（粉色、原生列）、点击是引擎接的、播放走
`PlayVoice → LoadPack → 通道`（音量/混音/人物音量都跟着游戏设置）。
以前"自己插 ♪ + 轮询鼠标"那条路（`blbtn`）默认关掉。

结构（详见 `_analysis/履历原生通道.md` §7）：

```
行号 = (src - [CCommonBackLog+0x1DC]) >> 10     ; src = 合成钩子收到的文本指针
id 槽 = [CCommonBackLog+0x1E0] + 行号*16         ; char[16]，首字节 0 = 没语音
可见行 = [CCommonBackLog+0x1F4] .. +14
```

- ini 新开关 `blid`（默认 1）：写字；`blbtn` 默认改 0。
- 预热 `PZHEAT`：第一次写 id 时顺手让引擎加载一遍 pz 包，否则第一次点 ♪ 是 `LOADMISS`。
- 实机验证两个存档：data2（`chap=107`，有原生配音）写 3 格、data3（`chap=102`，纯缺口）
  写 4 格；点 ♪ 都是 `PV pz… / PVID … / PVRET rva=98E2C / LOAD`（不是 LOADMISS）。
- 一处顺带修：从履历点 ♪ 时先停掉我们自己那条（`blplay` 自动翻的），日志 `PV-BLCLICK`。

---

## 16. 2026-12-11 · 自动翻页（自動字幕送り）会等补丁语音播完（v1.2.0-beta）

**结论：路 C 打通。** 序章第 18 句（`pz000316`，10.95 秒）停留时间 **4.94s → 11.89s**。

机制（硬件断点 rva=0x8C143 + 静态确认）：自动翻页在**每帧递减一个"语音剩余毫秒"**，
减到 0 才翻页 —— 场景对象（`= [CGame+0x34]`）上的 `+0x1067C` / `+0x10810`：

```
0048C36B  sub [edi+0x1067c], eax      ; eax = [CGame+0x7494] = 本帧毫秒
0048C371  cmp [edi+0x1067c], 0
0048C373  setle bl                    ; 播完了没
```

引擎只在自己播语音时填这两格（脚本语音指令 `RVA 0x30200` 先写 `CGame+0x2D4`，
再由 `0x48DDCB` 的 `call [eax+0xc0]`（=`RVA 0x1110` 的 getter）拷进场景对象）。

实现：`NativePlay` 开播时 `PzDurMs()` 从 `pz.vtb/pz.vpk` 算出毫秒数 → 把两格顶上去 →
**worker 每 40ms 顶回"还剩多少"**（只写一次会被引擎的帧逻辑改回去，实测必须持续保持）。
开关 `autowait`，默认 1。日志 `AUTOWAIT <ch> dur=… old=…`。

踩到/推翻的：
- **`arm` 那套（写 `CGame` 的通道 id 槽 / 计数 / 记录指针）不是判据**，按引擎真实值
  （计数 = 2）重做也一样无效；
- `CGame+0x7360` 是**每帧 +1 的帧计数**，不是"语音播完"信号（我一度误判）；
- `autoSpeedIsVoice`（`config.fxf`）与自动翻页无关（A/B 完全相同，10ms 级）。

工具：DLL 内置硬件断点（`bpoff=` / `bpchain=`，默认关）——
⚠ 异常返回后 DR 会被清掉，必须在 VEH 里重新装，否则只有第一枪。

详细逆向与验收记录：`_analysis/判定_自动模式_等语音吗.md` §8；
交接：`_analysis/交接_2026-12-11_自动翻页等语音.md`。

---

## 17. 2026-12-11 · 「登場人物個別音声」（人物別音量）也作用到补丁语音（分支 `chara-volume`）

**结论：补丁语音现在会跟随 環境設定 第 3 页的 8 条角色滑块。** 而且是"跟随"，不是"拷一份"。

引擎给**它自己**的语音设的音量里已经含了角色分量：

```
CHARAVOL 1  id=ka020001 grp=0 engine=-3100 base=-1100 delta=-2000   ← 薫 滑条拉到最小
CHARAVOL 1  id=az020001 grp=2 engine=-1100 base=-1100 delta=0       ← あずさ 没动
```

`base` = 当时的「音声」滑条换算值，`delta` = 该角色的分量。**存 delta 才能跟着滑条走**
（旧实现存的是最终音量，玩家一改音声滑条补丁语音就错 —— 这就是"设置维持不住"的观感）。

实现（`_jp/jpvoice.c`，+112/−53）：
- `DesiredPzVol()` 统一成 `vol = 当前音声滑条值 + 该角色 delta`，`ProbeCSB` 建缓冲时调用它；
- 观察分支存 delta（跳过 `-10000`，夹 `[-9900,+2000]`），日志 `CHARAVOL`；
- 「静默预热」`CHARASEED` 实测测不出分量（引擎不按角色重算）还会挡住真表 → `chseed` 默认 0。

验收（同一存档，只拉第 1 格滑块）：`PZVOLCHARA -3100 id=22020002 grp=0 delta=-2000`
= `-1100 + -2000`，与引擎给 `ka0200xx` 的 `-3100` 一致；其他角色 `delta=0`。

覆盖：补丁语音 id 的 88.8% 能归到 8 个主角（`_analysis/chara_cover.py`）；
剩下 11.2% 是親衛隊・子供・通行人 这类路人 —— 引擎里也没有他们的滑块，不受影响才是对的。
已知限制：每个角色"说过第一句原版语音之前"没有分量可用（窗口 1〜3 句）。

踩到/推翻的：
- **直接启动 `Bara_re.exe` 补丁根本不加载**（DLL 是 `StartJP.exe` 注入的），
  看日志首行 `INIT`/`CHARA-OK` 才能确认；我因此误判过 `chara=` 这个 ini 键失效；
- 截图有两套坐标系：`_win.py shot` 是"整窗图左上 800×600"（客户区底部被切 39px），
  新增 `shotfull` 才是整窗；翻页 ▼ 的真实客户区坐标是 **(401,565)**，不是旧笔记的 (402,561)；
- 人物別音量的滑条**点条身**才动，点两端的「最小/最高」文字没反应。

详细：`_analysis/判定_人物别音量.md`；交接：`_analysis/交接_2026-12-11_人物别音量.md`。

