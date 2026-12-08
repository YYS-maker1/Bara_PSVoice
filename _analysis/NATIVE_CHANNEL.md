# 让新语音走游戏原生通道（目标：back log 的音符按钮可以回放）

## 结论先行

**不用改 `spt` 脚本也能做到。** 依据和细节写在
[引擎语音机制.md](引擎语音机制.md)，这里只留结论和下一步。

- `LoadVoicePack`（RVA `0xFF880`）只是把 ID 的**前两位**当前缀，去 `sprintf("cdvaw\%s.vtb")`，
  没有任何白名单 → 我们自己放 `cdvaw\pz.vtb` + `pz.vpk`，`pz000001` 就是合法语音。
- 引擎的 `PlayVoice(this, id)` / `PlayChannel(this, ch)` 入口我们已经知道，DLL 里也有跳板
  （`CallPV`/`CallPC`，`hooks=1` 时可用，F8 = 原生 `PlayVoice`）。
- 没配音的台词在引擎里用 `!` 当占位符（日志里的 `PC-EMPTY`）。
  如果 `PlayChannel` 对没配音的句子也会被调用一次，那么把占位符换成 `pzNNNNNN`
  就等于"引擎自己播我们的语音"——back log 的 ♪、音量、混音全都自动生效。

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
