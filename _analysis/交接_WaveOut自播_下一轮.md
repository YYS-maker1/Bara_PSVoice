# 交接：把补丁语音从「引擎原生通道」换成「自己 waveOut 播」

> 分支 `waveout`（从 `chara-volume` 的 `0e4d48a` 拉出）｜2026-12-13
> 这份是**给下一轮开工用的作战计划**，代码一行没改；末尾有「下一轮开场白」，直接复制。
>
> ## ✅ 2026-12-13 晚：**P0 和 P1 都做完了**
> 新包 10,080 条已装（`voices48.pak`，SHA256 `FBAE0B79…FF3F6`），`native=0` 自播已跑通，
> 自动模式会按真实样本数等语音（66 行里 64 行放满，2 个异常都是引擎/匹配的老问题）。
> 细节、验收数据、回退方法 ⇒ **`_analysis\交接_WaveOut自播_P0P1结果.md`**。
> 下面 §1 末尾那条「两个 pak 已经很旧」的警告**只对旧包成立，现在的 `voices48.pak` 是新的**；
> 剩下的活是 P2（音量现算）和 P3（履历 ♪ 拦 `JV_OnPlayVoice`）。
> **2026-12-13 晚 21:2x：P3 也做完了**（方案 B，`JV_OnPlayVoice` 里拦 `pz*` 自播，
> UI 一行没改）⇒ `_analysis\交接_WaveOut自播_P3履历回放.md`。
> **22:5x：P2 也验完**（三个音量都实时作用于自播，一行代码没改）⇒ `_analysis\交接_WaveOut自播_P2音量.md`。
> **只剩 P4（收尾/发版）**。

---

## 0. 为什么动这个念头

原生通道（`native=1`，让引擎自己播 `cdvaw\pz.vpk`）把「音量滑条 / 静音 / 登場人物別音声 /
履历 ♪」全都白拿了，但它把**音频质量**交给了引擎，而引擎这条解码链我们已经摸到四条硬伤：

| 硬伤 | 表现 | 记录 |
|---|---|---|
| 读 Ogg 时固定截掉末尾 64 字节 | 极短句最后半个字没了（「？　それは？」） | 交接 §6.15 ~ §6.18 |
| 只解码到「最后一个非 EOS 页」 | 尾巴要靠猜 `data` 长度补，补多补少都出问题 | PROGRESS §0.2 |
| 共享解码缓冲不清零 | 短句尾巴带上一条的 PCM（"别人的声音"） | 交接 §6.9 ~ §6.13 |
| 播放长度按 WAV 头 `data` 申报 | `data` 写错就卡死/静音，只能靠 `pz_trim_tail.py` 逐条裁 | 交接 §6.16 |

**量化一下损失**（2026-12-13 实测，序章那 99 条语音）：

| | 合计 | 每条 |
|---|---|---|
| 引擎实际播（WAV 头 `data` 声明的长度） | 304.5 s | — |
| 文件里真正有的（完整 Ogg 解码） | 341.5 s | — |
| **差** | **37.0 s** | 平均 **374 ms**／中位 370 ms／最大 634 ms |

其中 200 ms 是我们打包时故意补的尾部静音，也就是说**每条平均还有约 170 ms 的真声音被引擎吃掉**
（全部 99 条都 >100 ms）。这就是"尾音没了 / 切得早 / 短句只剩开头"这些症状的物理来源 ——
不是我们没配到，是引擎只解到"最后一个非 EOS 页"。

外加两件事让调试成本变得很高：
- 引擎的解码/混音全是异步的，日志只能看到"我们喂进去的 id"和"引擎建出来的缓冲"，**它到底有没有出声、出了几声，我们看不到**；
- `cdvaw\pz.vpk` 的格式/查表规则一半是猜的（最近一次翻车就是 `.vtb` 的 ID 顺序，见 §6.21）。

**自己播就没有这些**：我们读文件、我们解码、我们 `waveOut`。一条语音多长就播多长。

---

## 1. 好消息：自播这条路**本来就是通的**，代码都在

`_jp\jpvoice.c` 里现成的部件（行号以 `0e4d48a` 为准）：

| 部件 | 位置 | 说明 |
|---|---|---|
| `PlayPcm()` / `StopWave()` | 2519 / 2495 | `waveOutOpen` + `PrepareHeader` + `Write`；换句先 Reset |
| `PlayFile()` | ~2500 行区（搜 `static int PlayFile`） | 读 `voicedir\NNNNN.ogg`（其实是 PCM WAV）直接播 |
| `PlayPakEntry()` | ~2790 | 从 `voices.pak` 解 IMA ADPCM 再播 |
| `DecodeIma()` | ~2725 | IMA 4-bit + 2-tap predictor 解码器 |
| `ApplySelfGain()` | 2771 | **音量/静音/人物別音量**：把 PCM 乘增益 |
| `DesiredPzVol()` | ~3790 | 现读引擎的「音声%」「静音」「登場人物別音声 5 位值」，算出 1/100 dB |
| `StopOnAdvance()` / `g_vstop` | ~3840 | 「音声を続ける」开关 |
| `AutoWaitBump()` | 4095 | 把引擎的「自動字幕送り」计时器顶住（**目前只在 NativePlay 里调**，4184） |
| `PumpPlay()` | 4981 | worker：`native=1` → 引擎播；否则 `PlayPakEntry` / `PlayFile` |
| `g_pakPath` / `voices.pak` | 仓库根 | 24kHz IMA 包 **384 MB / 9,455 条**（`voices48.pak` 是 48kHz 版，**2026-12-13 重打为 10,080 条 / 857 MB**） |
| `blplay=1` | ini | 老方案：**我们自己画 ♪、自己处理点击**（`g_blBtn`） |

> ✅ **2026-12-13 已重打**：`voices48.pak` 现在是 10,080 条（`needed_entries()` 10,078 全覆盖，
> 序章 99 条全在，逐样本与 `pz.vpk` 完整解码对得上）。验收工具 `_analysis\verify_selfpak.py`。
> 下面这段警告保留当历史：~~旧 `voices48.pak` 只有 9,292 条、序章 99 条里只装了 7 条。~~

> ⚠ **这两个 pak 已经很旧了**（历史）：`needed_entries()` 现在需要 10,078 条，
> 而旧 `voices48.pak` 只有 9,292 条 —— 序章那 99 条语音里**只装了 7 条**（`voices.pak` 是 11 条）。
> **2026-12-13 已按 10,078 条重打并通过验收**，见文首的完成说明。

也就是说：**把 `native` 改成 0，正文就已经是自播了**（v1.1.x 一直是这么发的）。
这一轮要做的不是"从零写播放器"，而是把自播这条路**补齐到能替代原生通道**。

---

## 2. 你问的两个难点：结论

### 2.1 自动模式（自動字幕送り）——**不难，反而更好办**

现在的机制不是"我们拖住游戏"，而是 `NativePlay()` 里调 `AutoWaitBump(obj, dur)`：
把引擎那个"自动翻页倒计时"直接改写成一个我们给的毫秒数（`dur = PzDurMs(entry) + 950`）。

自播只要在 `PumpPlay()` 的自播分支里**同样调一次** `AutoWaitBump`，`dur` 换成"我们真正要播的样本数
÷ 采样率 + 余量"。而且自播的时长是**确定的**（我们自己的 PCM 数组长度，`n / rate`），
不像现在要拿 `data` 反推，不会出现"句子刚出声就翻页"或"多等 7 秒"。

> 注意一个坑：`AutoWaitBump` 需要 `GameObj()`（CGame 实例）。自播路径如果跑在 worker 线程，
> 要在**画帧线程**里先把 dur 记下来（`g_waitDur/g_waitUntil` 已经在 NativePlay 里这么干了），
> 或者直接照抄 NativePlay 那段（4184-4193），把 `PzDurMs(entry)` 换成自播的样本数。

### 2.2 登場人物別音声（人物別音量）——**已经有了，而且比原生通道更可控**

`ApplySelfGain()` → `DesiredPzVol()` 已经把三样乘好了：
1. 「音声」滑条（引擎 `+0xF8`，`ReadVoicePct`）
2. 「音声を消す」（`+0x108`，`ReadVoiceMuted`）
3. 「登場人物別音声」：**每次现读**引擎里那个 5 位值（`CharaDeltaPct`），`pct = 音声% + val*scale` 夹到 0..100

读不到时才退回"观察引擎学到的分量"表（`SeedOneChara` + `JPVoice.chara`）。
自播的好处是：**滑条一拖，下一句立刻变**（我们是每条播放前现算增益），
而原生通道要靠引擎在它自己的混音里算，路人是没有滑条的。

> 唯一要注意：`g_pzOrigId`（当前这条的语音 ID）在自播分支里也要赋值，
> 否则 `CharaDeltaPct` 不知道查哪个角色（`PumpPlay` 里已经有 `SafeCopy(g_pzOrigId, id, ...)`，行 4994）。

### 2.3 履历（追憶）里的 ♪——**这是唯一"要设计"的地方**

现在 `blid=1`：我们把 `pzNNNNNN` 写进引擎的 id 表 → **引擎自己画 ♪、自己接点击、自己播**。
换成自播之后，引擎"自己播"这一步要拦下来。

两条路，推荐 B：

**A. `blplay=1`（老自绘方案）**
我们自己往履历文字里插 ♪、自己算点击坐标、自己播。
- 优点：完全不依赖引擎播放。
- 缺点：`blplay` 那条路是 v1.1.5 的，后来因为"滚动时机/行号对不上"才换成 `blid`；
  要重新调 UI 同步（`_analysis\履历回放.md` 里有全部结论）。

**B. 保留 `blid=1`，只拦播放（推荐）**
继续把 `pzNNNNNN` 写进引擎的 id 表（♪ 照旧由引擎画、点击照旧由引擎处理），
但在 **`JV_OnPlayVoice()`（钩子，2359 行）** 里判断：id 是 `pz` 开头 →
**我们不把请求转给引擎**，改成 `PlayPakEntry(entry)` 自己播，然后返回"已处理"。
- 优点：UI 一行不改；音量/自动模式全走我们自己的逻辑；顺带把"引擎到底有没有播"变确定。
- 注意：`JV_OnPlayVoice` 现在是"观察 + 记账"，改成"拦截"要小心 **调用约定/返回值**
  （naked 转跳那一套在 510 行的 `CallPV`），需要先在副本上确认引擎对返回值的期望。

---

## 3. 差异对照（决定要不要切）

| 维度 | 原生通道（现在） | 自播（waveOut） |
|---|---|---|
| 音质 | 引擎解码：截 64B、只解到最后一个非 EOS 页、共享缓冲残留 | **我们自己的完整 PCM**，一句多长播多长 |
| 尾音/截断 | 一堆兜底（`PzStaleCut`、`pz_trim_tail`、`data` 重写） | 不需要兜底 |
| 音量/静音 | 引擎算（白拿） | `ApplySelfGain` 现算（同样白拿，且更即时） |
| 人物別音量 | 引擎按 id 前缀算 | `CharaDeltaPct` 现读（已有） |
| 自动模式 | `AutoWaitBump` | 同（要把调用搬进自播分支） |
| 履历 ♪ | 引擎画+引擎播 | 方案 A 自绘 / 方案 B 拦 PlayVoice |
| 混音 | 进游戏 DS 混音（和 BGM 同一路） | **独立 waveOut 设备**，和 BGM 并行；不占游戏混音通道 |
| 依赖 | `cdvaw\pz.vpk` 705 MB + vtb 查表规则（半猜） | `voices48.pak` 806 MB 或 `voices.pak` 384 MB（自己的格式，全知道） |
| 发布体积 | 705 MB | 384 MB（24k）～806 MB（48k） |
| 调试可见性 | 只能看"喂进去的 id" | 每个样本都在我们手里，可 dump 可对拍 |

> 24kHz 包（384 MB）比现在的 48kHz 包听感会差一点；`voices48.pak` 806 MB 是 48kHz 母版。
> 如果切自播，建议**先 48k 验证音质**，确认没问题再决定发布用哪个。

---

## 4. 分阶段计划（每阶段都能单独回退）

| 阶段 | 做什么 | 验收 |
|---|---|---|
| **P0 重打 pak** ✅ | 用现在的 `needed_entries()`（10,078 条）重打 48kHz 自播包：`_analysis\mkpak_from_pz.py` 或 `encode_all.py` 那套（`_tmp_pc\ps2\*.bin` → `stitch`）。旧 `voices48.pak` 只有 9,292 条、序章 99 条里只 7 条 | ✅ 新 pak 10,080 条、序章 99 条全在、逐样本对拍通过、SHA256 `FBAE0B79…FF3F6` |
| **P1 打通** ✅ | `native=0` + `pak=` 新包，`PumpPlay` 自播分支加 `AutoWaitBump`（dur 用真实样本数）；跑一遍 chap105 存档 | ✅ 77 句全出声、无 `PAK-MISS`/`AV-NOFILE`/`WAV-OPENFAIL`；自动模式 66 行里 64 行放满且停留≈dur；日志有 `SELFPVOL`+`WAVPLAY`+`SELFWAIT` |
| **P2 音量** ✅ | 确认 `DesiredPzVol` 在自播里跟着滑条/静音/人物別音量实时变（拖滑条再说话） | ✅ 音声 100→60 立刻 `db=-4000`；静音 `db=-10000 muted=1`；月村 val=-9 → 同场景只有月村的句子 `dsvol=-1800`、日向仍 0；补丁 vs 原生响度中位差 **+0.0 dB**。见 `_analysis\交接_WaveOut自播_P2音量.md` |
| **P3 履历 ♪** ✅ | 方案 B：`JV_OnPlayVoice` 拦 `pz*` → 自播（先在副本上确认返回值语义）；不行退方案 A（`blplay=1`） | ✅ 点 ♪ 有声（`PV-SELF`+`WAVPLAY`，引擎的 `LOAD` 完全不出现）、连点不叠、滚动不重播、退出后正文照播。见 `_analysis\交接_WaveOut自播_P3履历回放.md` |
| **P4 收尾** | 删掉不再需要的兜底（`PzStaleCut`/`pz_trim_tail` 只在 `native=1` 时保留）；文档/发版 | 发 v1.4.0 |

**回退**：`JPVoice.ini` 里 `native=1` + `voicedir=` 就回到现在的原生通道，包（`pz.vpk`）继续留在
发布目录里即可 —— 两条路可以同时存在，用 ini 切。

---

## 5. 具体改动点（下一轮照着改）

1. `PumpPlay()`（4981）：
   - 自播分支里，`PlayPakEntry(entry)` 成功后拿到实际样本数 `n` 与采样率 `g_pakRate`，
     存进 `g_waitDur/g_waitUntil`（照抄 4184-4193），并调 `AutoWaitBump(obj, ms + 950)`。
     注意 `GameObj()` 只能在有对象时拿；拿不到就只记日志。
2. `PlayPakEntry()`（~2790）：目前返回 `int`（成功/失败），要**多回一个样本数**（加个 out 参数）。
3. `JV_OnPlayVoice()`（2359）：加 `pz` 前缀拦截（P2）。
4. `PlayFile()` / `PlayWavBuffer()`：如果要支持"逐条 ogg 目录"，注意现在是当 WAV 播的（PCM），
   ogg 文件那条路要真解码（现在没接 Vorbis 解码器）→ **优先用 pak，不要走目录**。
5. ini 新增（可选）：`selfwait=1`（自播也等）、`selfpak=`（包路径），方便 A/B。

---

## 6. 已知风险

- 自播走独立 waveOut 设备：**独占模式**的设备（极少）可能打不开 → `WAV-OPENFAIL` 日志；
- 自播不进游戏混音 → 「BGM 压低/闪避」这类效果不会带动语音（原生通道会）；
- `voices48.pak` 806 MB，发布体积比现在大；
- 履历 ♪ 方案 B 要动 `JV_OnPlayVoice` 的返回值语义，**务必先做副本验证**，别直接改工作树。

---

## 7. 下一轮开场白（直接复制给新会话）

```
接着做分支 waveout（上一轮从 chara-volume 0e4d48a 拉出来的）。
目标：把补丁语音从「引擎原生通道 native=1」换成「自己 waveOut 播」，先做 P0+P1。

先读这两份文档：
  _analysis\交接_WaveOut自播_下一轮.md      （作战计划，§1 有现成部件、§2 有你问的两个难点、§5 是改动点）
  _analysis\自动开游戏读档_操作手册.md      （怎么自动开游戏、读 sav 里的存档、推进/开追忆/点 ♪）

P0 要做的：
  1. 先重打自播包：needed_entries() 现在要 10,078 条，旧 voices48.pak 只有 9,292 条
     （序章 99 条里只装了 7 条）。用 _analysis\mkpak_from_pz.py（或 encode_all.py 那套）
     把 _tmp_pc\ps2\*.bin 重新 stitch 成 48kHz 的 pak，确认条数 ≥ 10,078
  2. JPVoice.ini 改 native=0；pak 指到新包；voicedir 留空
  3. PumpPlay() 的自播分支补 AutoWaitBump（时长用自播样本数，照抄 NativePlay 4184-4193）
  4. 编 DLL（_jp\build.cmd）→ 拷到游戏目录 → 用操作手册里的流程读 chap105 存档推进
  5. 验收：每句完整、无截断/残留、自动模式会等语音；日志有 SELFPVOL、没有 AV-NOFILE/PAK-MISS

P1 过了再谈 P3（履历 ♪ 拦截 JV_OnPlayVoice）。
改之前先备份 JPVoice.dll / JPVoice.ini；不要动 cdvaw\pz.vpk（原生通道回退要用）。
```
