# 让新语音走游戏原生通道（目标：back log 的音符按钮可以回放）

## 结论先行

**不用改 `spt` 脚本也能做到，入口已经基本确定。** 依据和细节写在
[引擎语音机制.md](引擎语音机制.md)。

| 事实 | 证据 |
|---|---|
| 引擎音频走 **DirectSound**，不碰 waveOut | `Bara_re.exe` 只从 `WINMM` 导入 `mixer*`/`timeGetTime`；`DSOUND` 只导入序号 11（`DirectSoundCreate8`） |
| 语音包前缀**没有白名单** | `LoadVoicePack`（RVA `0xFF880`）取 ID 前两位，`sprintf("cdvaw\%s.vtb")`；放 `cdvaw\pz.*` 即可 |
| `PlayChannel`（RVA `0x30AF0`）**在放音路径上** | 实跑抓栈：`rva 30A70: call 0x430AF0`，ID 在 `obj+0x6ED8+ch*64` |
| `.spt` 操作码就是 `0x3333xxxx / 0x6666xxxx / 0x2222xxxx` | VM 分发器在 `0x6EE00–0x6F300`，`cmp edi,0x33330009` / `push 0x33330008` |
| `init2\*.fxf` 是 XOR 0xFF 的**明文配置** | `init2\game.fxf` 解出来就是 `name game` / `startMessageFlag 0` / `autoDebugMode` 之类 |

## 现在做到哪一步

- DLL 里已有 `probe=1`（IAT 钩 `DirectSoundCreate8` + 每个缓冲的
  `Lock/Play/SetCurrentPosition/SetVolume/Stop` vtable 打桩 + `RtlCaptureStackBackTrace` 栈），
  实跑抓到三条放音栈（BGM / 按钮音 / 语音），见文档 6.7 节。
- DLL 里已有 `F8` = **通道模式**：把 ID 写进 `obj+0x6ED8+7*64` 再 `CallPC`，
  也就是"照引擎自己的办法放音"。
- `cdvaw\pz.vpk` + `pz.vtb`（2 条测试语音）已经放在副本里。

## 还差最后一步验证

带 `probe=1 + hooks=1` 进对话，按 `F8`，看：

1. 日志有没有 `NATIVE-PC 7 pz000001`；
2. 有没有 `LOAD … pz000001`（说明引擎真的去加载了我们的包）；
3. back log 里那句台词左边有没有 ♪，点 ♪ 能不能回放。

两次实跑都卡在"程序模拟点击进不去对话"（`g_gameObj` 一直是 0，钩子没被调用）。
下一轮改用引擎自己的开关让游戏自己跑：`init2\game.fxf` 里加 `autoDebugMode 1` +
`autoDebugWait 1000`，或用 `startMessageFlag 1` + `startMessage` 直接跳进正文。

## 2026-12-08 实测结果：通道通了，♪ 还差一环

`Bara_re-native` + `hooks=1 probe=1`，引擎自己续在「夜歩く壱」，人手按 F8：

```
NATIVE-PC  0  pz000001
LOAD  625489656  pz000001
DSBUF   800673544  bytes=113932 flags=180C8 tag=1 ch=1 rate=22050 bits=16
DSLOCK  113932  30D91
```

通道 0（`g_lastCh`）→ 引擎按前缀 `pz` 懒加载我们的包 → 自己建 DS 缓冲、填数据，**出声、不崩**。
`pz000001` = 从 `mi.vpk` 搬的 `mi020001`，2.58s，听感是幹彦。

**但 ♪ 回放走的是另一条路**：点 ♪ 的日志是 `PV 617566296 ka070001`（`PlayVoice(self, id)`，
栈 `298BF …`），不是通道槽里的 `pz000001`。即 back log 记录**自己存了一份 ID**（脚本 voice 命令写的）。
缺口行脚本里没有 voice 命令 → 记录里 ID 空 → 没有 ♪。

→ 最后一环：hook「台词入 back log 时写 ID」的那个函数，ID 为空时改写为 `pzNNNNNN`。


## 机制验证通过后

- 写 `_analysis/mkpzvpk.py`：把 `voices.pak` 的 9,455 条按 `cdvaw` 格式转成
  `cdvaw\pz.vpk` + `pz.vtb`（ID `pz%06d`，OggVorbis，22050Hz 单声道，WAV 头照抄现成条目）。
- DLL 里加 `native=1`：屏幕台词匹配到语音时，把 `pz%06d` 写进空闲通道再 `CallPC`，
  失败再回退到现在的 waveOut。

## 之前查过的死路（不要再走）

- 想靠"改 `.spt` 里那句的语音 ID"补语音：**不可行**。每句配音在脚本里是一条独立命令，
  没配音的句子根本没有这条命令；而代码区和各种表全是绝对偏移，插不进新指令。
- 想找"每句台词 → 语音 ID"的数据表：不存在。`voiceflag.tbl` 是语音鉴赏用的，
  `nya\sceneVoice.xtx` 是场景回想用的。
- 想靠 `!` 占位符替换：实测没配音的台词引擎根本不会走配音调用，没有占位符可换。

## 试验环境

- 游戏副本：`D:\Cyc Rose\Bara_re-native`（含全部数据 + 当前补丁 + pz 测试包）
- 主目录 `D:\Cyc Rose\Bara_re` 保持现状（稳定版 DLL 472064 字节，waveOut 方案，未改动）
- git 分支：`native-channel`
