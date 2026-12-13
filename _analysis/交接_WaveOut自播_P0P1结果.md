# 交接：自播（waveOut）P0 + P1 —— **做完了**

> 分支 `waveout` ｜ 2026-12-13 21:0x ｜ 从 `58ca9a9` 往后
> 目标（上一轮定的）：把补丁语音从「引擎原生通道 `native=1`」换成「自己 `waveOut` 播」。
> **本轮结果：P0（重打 pak）✅、P1（打通 + 自动模式等语音）✅。** P2/P3 没动。

---

## 0. 一句话现状

`JPVoice.ini` 现在是 **`native=0` + `pak=voices48.pak`（新打的 10,080 条）+ `voicedir=`（空）**，
DLL 已重编并装进游戏目录。**正文语音已经全部走"我们解 IMA → 我们自己 waveOut 播"这条路**，
自动模式会按我们解出来的真实样本数等语音。原生通道和 `cdvaw\pz.vpk` 一行没动，`native=1` 随时回退。

---

## 1. P0：重打 48 kHz 自播包（验收通过）

| 项 | 值 |
|---|---|
| 产物 | `_dist\selfplay\voices48.pak` → 已安装为仓库根的 `voices48.pak` |
| 条目数 | **10,080**（`needed_entries()` = 10,078，全覆盖，多出的 2 条是 vtb 里有、没人引用的） |
| 大小 | 857,512,720 B（857 MB） |
| SHA256 | `FBAE0B795743FAEC6411B6A9C96296D01D7819D178F6EC969E7B406A054FF3F6` |
| 采样率/编码 | 48,000 Hz / IMA ADPCM 4-bit / 2-tap（`JPVPAK2` ver 2，和 DLL 里的 `DecodeIma` 对齐） |
| 旧包 | 是 9,292 条（序章 99 条里只有 7 条），已挪到 `_dist\selfplay\voices48-old-9292.pak` |

**怎么打的**（20 分钟，16 进程）：

```powershell
python _analysis\mkpak_from_pz.py --procs 16      # 逐条解 cdvaw\pz.vpk 的 Ogg → 编 IMA → stitch
```

**怎么验的**（新写的 `_analysis\verify_selfpak.py`，以后重打包都用它）：

```powershell
python _analysis\verify_selfpak.py                # 默认查 _dist\selfplay\voices48.pak
```

它查四件事，全过：

| 检查 | 结果 |
|---|---|
| 条目数 ≥ `needed_entries()`（10,078），逐条覆盖 | 10,078/10,078，缺 0 |
| 条目表**升序无重复**（DLL 的 `PakFind` 是二分查找，乱序=等于不存在） | 通过 |
| 序章（伪章 1000）那 99 条语音全在 | 99/99 |
| 抽 12 条解 IMA 与 `pz.vpk` 里同一条的**完整 Ogg 解码**逐样本对拍 | 样本数差 0 或 1（奇数补齐），SNR 32~45 dB |

> 样本数对得上这件事很关键：`pz.vpk` 里 WAV 头 `data` 声明的长度比真实 Ogg 短（引擎只能解到
> 最后一个非 EOS 页）；包里存的是**完整解码**，所以自播一句有多长就播多长 —— 尾音不再丢。

---

## 2. P1：代码改动（3 处，编译通过）

改动都在 `_jp\jpvoice.c`，`build.cmd` 全绿（只有几条第 3 方老代码的 warning）：

| # | 位置 | 改了什么 |
|---|---|---|
| 1 | `PlayPakEntry()` **2797** | 加 `int *outSamples` 出参，把 `DecodeIma` 解出来的真实样本数回给调用方（`PlayPcm` 之前赋值）。只有一个调用点。 |
| 2 | `SelfWaitBump()` **4131**（新增，紧跟 `AutoWaitBump` 之后） | 自播版的"顶住自动翻页"：`dur = n*1000/g_pakRate + 950`，然后 `AutoWaitBump(obj, dur)` + 写 `g_waitDur/g_waitUntil/g_voiceTick`，日志 `SELFWAIT dur=… old=… n=… rate=…`。**照抄 NativePlay 4184-4193 那几行**，只把 `PzDurMs(entry)` 换成 `n/g_pakRate`。 |
| 3 | `PumpPlay()` **5033** | 自播分支改成：`PlayPakEntry(entry, &samples)` → 成功就 `SelfWaitBump(samples)`。`AV-NOFILE` 只在真失败时打。 |

要点：

- **worker 每 40ms 保着倒计时的那段（6136 一带）一行没改**，我们只是给它喂了 `g_waitUntil`；
  所以"引擎会把写进去的值改回去"那个坑不用重新踩。
- `dur` 的余量还是 950 ms（和原生通道同一个口径）。自播的 PCM 尾部本身已含打包时补的静音，
  所以实际"念完 → 翻页"的空档会比原生通道略长 ~200 ms，实测节奏正常，没有"等太久"的感觉。
- `g_pzOrigId` 的赋值（`SafeCopy`）在两条路之前，`CharaDeltaPct`（人物別音量）照旧能查到角色。

**`JPVoice.ini` 改了三行**（文件是 GBK，汉字注释没动）：

```ini
voicedir=              ; 原来是 D:\Cyc Rose\Bara_re\_analysis\ps2_voices
pak=voices48.pak       ; 原来是空（默认 voices.pak 24k）
native=0               ; 原来是 1
```

其余开关没动：`autovoice=1`、`autowait=1`、`vstop=0`、`recplay=1`、`blid=1`、`blplay=0`、`arm=0`。

备份（改之前）：`_jp\backup-20261213-2102-p1\`（`JPVoice.dll` + `JPVoice.ini` + 新 DLL 副本）。

---

## 3. P1 验收：读 data5.sav（chap 105）跑了 66 行

启动 → 读 `data5.sav`（chap 105）→ 手动推进 30 句 → 开自动模式跑了约 8 分钟（中途换到 chap 103）→ 结束。

### 3.1 日志计数（整局）

| 日志 | 次数 | 含义 |
|---|---|---|
| `SELFPVOL` / `WAVPLAY` / `SELFWAIT` | **77 / 77 / 77** | 自播：算增益 → waveOut 开播 → 顶住自动翻页（一一对应） |
| `PAK-MISS` | **0** | 没有一条查不到条目 |
| `PAK-NOFILE` / `PAK-BAD` | 0 | 包加载正常（`PAK-OK 10080`） |
| `AV-NOFILE` / `AV-NOIDX` | **0** | 没有一条放不出来 |
| `WAV-OPENFAIL` / `WAV-WRITEFAIL` / `WAV-BAD` | **0** | waveOut 全程没失败（和游戏 BGM 的 DS 混音并存） |
| `NATIVE-PLAY` | **0** | 确认已完全不走引擎通道 |
| `VSTOP` | 0 | `vstop=0`，没有"推进时掐掉上一句"的行为 |

一条典型的三连（`verbose=1`）：

```
298953  WAVPLAY   0  pak 48000hz 1ch 983732b
298953  SELFWAIT  0  dur=11197 old=-148 n=491866 rate=48000
          ↑ n=491866 样本 @48k = 10.25s，dur = 10.25s + 0.95s
```

### 3.2 自动模式：等不等？（`_analysis\_selfgap.py`，本轮新写）

```powershell
python _analysis\_selfgap.py                 # 读 %TEMP%\JPVoice.log
```

它按 `REC2` 切行，把「这一行停留了多久」和「这一行语音多久 / 我们写进去的 dur」摆一起：

| 判定 | 行数 |
|---|---|
| 停留 ≥ 语音时长（**放完了**） | 64 |
| 停留 < 语音时长 | 2（见下） |
| 无补丁语音的行 | 其余（4~9 s 的文字延时，正常） |

放完的那些，停留时间几乎**精确等于** `dur`（差 0.1~0.2 s），例如
`rec 365 kn060091 11.51s / dur 12.46 / 停留 12.61`、
`rec 423 kn060112 7.64s / dur 8.59 / 停留 8.75`。
⇒ **自动模式真的按我们写进去的"真实样本数"在等**，不是按 WAV 头的 `data`，也不是按字数。

### 3.3 两个异常（都不是"自播"引入的，但要记着）

1. **`rec 382`（`kn060097` 10.25 s）只等了 8.83 s。**
   那一屏是**两行文字同一个消息框**（298828 第一行、299172 第二行，`a4` 465→497），
   8.7 s 后引擎自己翻了框 —— 我们 worker 当时还在保着倒计时（`old=2353` 是证据：那一刻还剩 2.4 s）。
   即：**这个"框翻页"没走 `+0x10810` 那个闸**。原生通道下同样会在这里换缓冲（听感上一样被下一句接走），
   所以是**引擎行为**，不是这一版的回归；但如果以后要"绝对不截断"，就得盯多行框的翻页路径。
2. **`rec 384` 只放了 0.05 s。** 一个框里连出三条 `REC2`（383 `my060045`、384 `vid=-`、385 `kn060098`），
   两条都命中语音 → 第二句开播时 `PlayPcm → StopWave` 把第一句顶掉。
   这是**记录号匹配**在一个框里认出两句语音的副作用（`native=1` 时引擎也是后一句顶前一句），
   与自播无关。要治得改匹配（只认框里第一句有语音的）。

---

## 4. 怎么回退（三条路，随便挑）

| 想回到 | 做法 |
|---|---|
| 引擎原生通道（v1.3.2 行为） | `JPVoice.ini`: `native=1`、`pak=`（留空）、`voicedir=` 指回 ogg 目录；`cdvaw\pz.vpk` 一直在，没动过 |
| 只关"自动模式等语音" | `autowait=0`（自播和原生通道都不用） |
| 24 kHz 老包 | `pak=voices.pak`（384 MB，9,455 条 —— **缺序章等新条目，别用于验收**） |

DLL 回退：`_jp\backup-20261213-2102-p1\JPVoice.dll` 拷回仓库根即可。

---

## 5. 下一轮（P2 / P3）

**P2（音量，半小时的事）**：`ApplySelfGain → DesiredPzVol` 现算，理论上"拖滑条下一句立刻变"。
做法：进正文 → `MENU` → `環境設定` 把「音声」拖到 0 再拖回 100，看 `SELFPVOL` 的 `pct=` 与 `db=`
是否立刻跟着变（日志已有 `pct=… muted=… db=…`）。再验「音声を消す」= 静音（`db<=-10000` → 全零）。

**P3（履历 ♪，方案 B）**：`blid=1` 依旧让引擎画 ♪（实测有效：本局 `BLID-W` 5 条，追憶里四句都有 ♪），
但点 ♪ 走的是引擎 `PlayVoice → LoadPack`，`native=0` 时那一路**不会出声**（引擎去 `pz.vpk` 里找，
我们没给它播放权）。所以要按计划在 `JV_OnPlayVoice`（2359 一带）拦 `pz*`：
**先做副本确认返回值语义**（naked 转跳在 510 的 `CallPV`），别直接改工作树。

**P4（收尾）**：`PzStaleCut` / `pz_trim_tail` 那套兜底只在 `native=1` 时才有意义；
切自播后发版体积 857 MB（vs `pz.vpk` 705 MB），发布前决定要不要留 24k 版。

---

## 6. 踩到的坑（自动化操作，已写进 `自动开游戏读档_操作手册.md`）

| 坑 | 说明 |
|---|---|
| **菜单坐标会漂** | 同一局里窗口会自己挪/改尺寸，量好的「自動字幕送り」坐标一段时间后落到「回想」上（本轮真踩了）。**点之前先用 `_win.py move` 移过去截图，看高亮的是哪一行再点。** |
| 开菜单 | `PostMessage VK_M`（新脚本 `_analysis\re\_pkey.py 0x4D`）；`SendInput`/`keybd_event` 无效 |
| **关自动模式** | **正文里点一下屏幕就行**（不用进菜单）。右下角出现「自動」= 开着，消失 = 关了 |
| 判自动模式开没开 | 只认「3 秒内 `REC2` 的 (chap,rec) 有没有变」；那颗红玫瑰是**鼠标光标**，不是指示灯 |
| 退出游戏 | `Stop-Process -Name Bara_re -Force` 就够（菜单「終了」会弹一个「保存をしない…はい/いいえ」确认框，坐标还得再量一遍，不值得） |
| 日志 | `%TEMP%\JPVoice.log`，每次启动重写；换 DLL/换包必须重启游戏 |

---

## 7. 本轮新增/改动的文件

| 文件 | 说明 |
|---|---|
| `_jp\jpvoice.c` | P1 的三处改动 |
| `JPVoice.ini` | `native=0` / `pak=voices48.pak` / `voicedir=` |
| `_analysis\verify_selfpak.py` | **新**：自播 pak 验收（条数/覆盖/升序/序章/逐样本对拍） |
| `_analysis\_selfgap.py` | **新**：自动模式"等没等语音"的日志分析（停留 vs 语音时长 vs dur） |
| `_analysis\re\_pkey.py` | **新**：给游戏窗口 `PostMessage` 按键（开系统菜单用） |
| `_analysis\mkpak_from_pz.py` | 没改，直接用（`--procs 16`） |
| 仓库根 `voices48.pak` | 换成新的 10,080 条（旧包在 `_dist\selfplay\voices48-old-9292.pak`） |
| `cdvaw\pz.vpk` / `pz.vtb` | **没动**（原生通道回退要用） |
