# 薔薇ノ木 復刻版 · JPVoice 当前状态（交接用）

> 最后更新：2026-12-08 21:30。**给下一个对话看的**：先读这一页的「0. 本轮进展」，再按需翻后面的章节。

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

### 0.2 唯一未解：部分句子后面多出一段"引擎自发的声音"

现象：`ha?` / `naa?` / `はしたたしい` 等句子播完后，会跟一小段**听起来像另一个角色**的声音。

已排除（都有证据）：

1. 源文件干净（尾部 400ms RMS 衰减到 0）；
2. 包内条目与源逐帧一致（差 0 帧），尾部还有 200ms 静音；
3. 引擎给我们建的缓冲大小 == 声明的 `data` 长度，**两段锁定区末端实测都是静音**（`PZTAIL tailrms=0`）；
4. 把条目从包里解出来另存 WAV → 人耳确认**没有**多余尾音；
5. 录屏音轨里切出这三段尾音（`_dist\tail_00433.wav` 等）做相关比对：
   - 与本句自身任意平移：0.01~0.23；
   - 与本包 9,292 条任一条目开头/结尾：最高 0.41；
   - 与原版 PC 包 7,058 条任一条目：>0.5 的 **0 条**。
   → 结论：**不是任何录音文件，是引擎播放侧产生的**。

**下一步的两件事：已实现，等一次实跑（2026-12-08 21:30）**

1. ✅ **混音流观察改对了**：不再按"缓冲指针"认，而是给每个 `CreateSoundBuffer` 记一条
   「创建序号 + 大小/flags/格式快照」（`RegAdd`/`RegFind`）；地址被引擎复用时**就地改写并换新序号**，
   `Lock` 时只认"该地址最近一次创建"，所以不会再把我们自己的语音缓冲误判成混音流。
   观察窗口（我们开播后 6 秒）里每次 `Lock` 都把**整段**落盘，不是抽 16 块包络：
   ```
   %TEMP%\JPVoice.mix\<ms>_s<seq>_o<off>_n<len>.raw   ; s16le 44.1k 立体声交织，无头
   MIX  <ms>\tseq=.. bytes=.. lock=<n1>+<n2> off=.. rms=<a>/<b> peak=<a>/<b> locks=.. dump=on
   DSREG   seq=.. addr=.. kind=mix|voice|other bytes=.. ch=.. rate=..   （地址复用会看到同一 addr 多次）
   ```
   （`mixdump=1` 已加进 `JPVoice.ini`，只写 6 秒窗口、总量上限 256MB，测完删掉这一行即可关。
   离线看：`python _analysis\mix_dump_report.py`）
2. ✅ **"谁在播"也一起挂上了**（原计划的第 2 条，省一轮）：窗口内所有
   `IDirectSoundBuffer::Play/Stop` 都记 `DSPLAYREG` / `DSTOPREG`，带 `seq/kind/bytes/ch/rate`。
   `kind=1` = 混音流，`2` = 引擎自己的 22.05k 语音缓冲，`0` = 其它
   （我们 48k 的 pz 缓冲落在 `0`，靠 `rate=48000` 认）。

**复现一次就够**：`StartJP.exe` 进游戏 → 走到 `ha?` / `naa?` / `はしたたしい` → 播完再停 3 秒 → 退出。
然后看 `python _analysis\mix_dump_report.py`：

- dump 里在我们语音结束**之后**还有一段有声（尤其同时有 `kind=0` 的缓冲在 `DSPLAYREG`）→ 输出路径锁定；
- 所有 dump 全是静音或只剩 BGM → 说明 44.1k 那条不是输出路径（引擎很可能"一条语音一个缓冲，
  由 DirectSound 自己混"），那就直接看 `DSPLAYREG` 里"我们结束后还有谁在 Play"。

> 回滚：新 DLL 之前的版本备份是 `JPVoice.dll.bak-20261208-2128`（494592 字节）。

参考数据：录屏 `C:\Users\Cecil\Videos\Captures\薔薇ノ木ニ薔薇ノ花咲ク_復刻版 2026-12-08 21-04-33.mp4`，
音轨已抽成 `_dist\rec.wav`（41.92s / 48k 单声道），尾音片段 `_dist\tail_*.wav`。

### 0.3 工具与数据（本轮新增）

- `_analysis\mkpzvpk.py` —— PS2 语音 → `cdvaw\pz.vpk/.vtb`（`test` / `build` / `encode` / `stitch` / `verify`）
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
