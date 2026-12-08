# 让新语音走游戏原生通道（目标：back log 的音符按钮可以回放）

## 结论先行

**不用改 `spt` 脚本也能做到——但老钩子选错了，得重找入口。** 依据和细节写在
[引擎语音机制.md](引擎语音机制.md)。

- `LoadVoicePack`（RVA `0xFF880`）只是把 ID 的**前两位**当前缀，去 `sprintf("cdvaw\%s.vtb")`，
  没有任何白名单 → 理论上我们自己放 `cdvaw\pz.vtb` + `pz.vpk`，`pz000001` 就是合法语音。
- **但是**（2026-12-08 实测）DLL 里现有的三个钩子（`PlayVoice` 0x29810 / `LoadVoicePack`
  0xFF880 / `PlayChannel` 0x30AF0）**完全不在每句台词的配音路径上**：
  实跑 100 多句、其中 71 句 PC 自带配音，三个钩子一次都没响。
  所以"hook 到 `PlayChannel` 里换 ID"这条路不通。
- 真正的入口应该是有 log 串 `CScriptVoiceControl::Play %d` 那个类的方法，参数是**整数**
  （很可能是 spt 字符串池的索引）。release 版把那条 log 删了，所以没有字符串引用。
- 没配音的台词在数据里用 `!` 当占位符（`nya\scenevoice.xtx` 里大量 `!az000000`），
  但实测没配音的台词引擎根本不会走配音调用。

## 下一步（二选一）

**最新进展（见 `引擎语音机制.md` 第 6.6 节）**：引擎音频栈是 **DirectSound**
（`DSOUND.dll` 序号 11 = `DirectSoundCreate8`，`WINMM.dll` 里连 waveOut 都没有）。
DLL 里已加 `probe=1`：IAT 钩 `DirectSoundCreate8` + 补 `CreateSoundBuffer` / `Play` 的 vtable，
Play 时用 `RtlCaptureStackBackTrace` 打 RVA 栈。
实测 `backtrace-ok`、钩子都装上了，但**引擎一次都没走补过的 `Play` 槽**
（它大概把 `lpVtbl->Play` 缓存在自己的结构里了）。

接下来：

1. 补 `IDirectSoundBuffer::Lock`/`Unlock`（vtable[11]/[19]）——填数据必经之路，
   栈里能看到"填充语音"的函数；要按缓冲大小/格式过滤，避开频繁调用。
2. 记 `DSBUFFERDESC`，先认出哪几个缓冲是"语音"，再单独打桩。
3. 换思路：追"spt 字符串池下标 → ID 字符串 → (包, 槽位)"这个消费者函数。

拿到入口之后再回到"填 `pzNNNNNN`"的方案（`pz` 包格式已经验证过合法）。

## 之前查过的死路（不要再走）

- 想靠"改 `.spt` 里那句的语音 ID"补语音：**不可行**。每句配音在脚本里是一条独立命令，
  没配音的句子根本没有这条命令；而代码区和各种表全是绝对偏移，插不进新指令。
- 想找"每句台词 → 语音 ID"的数据表：不存在。`voiceflag.tbl` 是语音鉴赏用的，
  `nya\sceneVoice.xtx` 是场景回想用的。

## 下一步

1. 先做实验确认机制（见 `引擎语音机制.md` 第 7 节）：副本里已放好 `pz.vpk`（2 条）和测试 ini。
2. 机制确认后：
   - 写 `_analysis/mkpzvpk.py`：把 `voices.pak` 的 9,455 条按 `cdvaw` 格式转成
     `cdvaw\pz.vpk` + `pz.vtb`（ID `pz%06d`，OggVorbis 编码，22050Hz 单声道）。
   - DLL 里加 `native=1`：`PlayChannel` 钩子遇到 `!` 占位符时，按当前屏幕台词查到的
     语音条目号填 `pz%06d` 再交给原函数。
3. 验证 ♪ 与回放；通过后主目录再切换。

## 试验环境

- 游戏副本：`D:\Cyc Rose\Bara_re-native`（含全部数据 + 当前补丁 + pz 测试包）
- 主目录 `D:\Cyc Rose\Bara_re` 保持现状（稳定版，waveOut 方案）
- git 分支：`native-channel`
