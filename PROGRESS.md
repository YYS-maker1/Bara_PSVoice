# 薔薇ノ木 復刻版 · JPVoice 当前状态（交接用）

> 最后更新：2026-12-08 深夜。**给下一个对话看的**，先读这一页再动手。

## 0. 两条线，别搞混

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
