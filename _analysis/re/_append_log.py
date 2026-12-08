# -*- coding: utf-8 -*-
"""Append this session's work log to 对话记录.md (UTF-8, CRLF)."""
import io

p = r"D:\Cyc Rose\Bara_re\对话记录.md"
entry = """

---

# 2026-12-08 夜 · native-channel 分支（原生通道）

## 这一轮要做什么

目标：让 JPVoice 补上的 PS2 语音**走引擎自己的通道**播放，这样 back log 会出现 ♪ 按钮、
点 ♪ 能回放、音量跟游戏设置联动。现在 DLL 用自己那条 waveOut，所以这三样都没有。

## 结论（都有日志证据）

1. 引擎音频栈是 **DirectSound**：`Bara_re.exe` 只从 `WINMM` 导入 `mixer*`/`timeGetTime`，
   `DSOUND.dll` 只导入 1 个函数且是**序号 11 = `DirectSoundCreate8`**。
2. `LoadVoicePack`（RVA `0xFF880`）只取 ID 前两位 → `sprintf("cdvaw\\%s.vtb")`，**前缀无白名单**
   → 放 `cdvaw\\pz.vtb` + `pz.vpk` 即可用 `pzNNNNNN`。
3. `PlayChannel`（RVA `0x30AF0`）就是每句配音入口，ID 在 `obj+0x6ED8+ch*64`。
   实跑证据（附录-活动写真 → 夜歩く壱）：`PC 0 ka070001` + `LOAD ... ka070001`。
   > 早期"三个钩子不在配音路径上"的结论**错误**，那两次实跑只是没走到有配音的台词。
4. `.spt` 的 VM 分发器在 `0x6EE00–0x6F300`，操作码就是 `0x3333xxxx/0x6666xxxx/0x2222xxxx`。
5. `nya\\scenevoice.xtx` 是活动写真/场景回想的表（`@sc场景 语音ID 或 !占位 说明`）；
   `spt\\voiceflag.tbl` 是语音鉴赏用的，都不是每句台词的表。
6. `init2\\*.fxf`、`spt\\*.spt` 都是 XOR 0xFF 明文；`init2\\game.fxf` 是引擎配置。

## 做了什么

- DLL 加 `probe=1`：IAT 钩 `DirectSoundCreate8` + 每个 DS 缓冲的
  `Lock/Play/SetCurrentPosition/SetVolume/Stop` vtable 打桩 + `RtlCaptureStackBackTrace` RVA 栈；
  抓到 BGM / 按钮音 / 台词三条放音栈。
- 做了一个合法的 `cdvaw\\pz.vpk` + `pz.vtb` 测试包（2 条，从 `mi.vpk` 原样搬）。
- `F8` 改成"通道模式"：把 ID 写进通道槽再 `CallPC`。
- 自动化点游戏的坐标全部实测记录（付録 150,440；中间蝴蝶 576,444；格子 824,200；
  夜歩く壱 436,240；夜歩く弐 690,240）——关键是**每次点击前重取客户端原点**，
  以及**用长按 450ms 的 mouse_event**。

## 踩的坑

- `F8` 通道模式第一次实测**崩溃**：`0xc0000005`，fault offset `0x6` —— 硬编码通道 7 越界，
  引擎只用通道 0。已改成 `g_lastCh`（缺省 0），commit `a43b631`。
- 同时开两个游戏进程会共写同一个 `%TEMP%\\JPVoice.log`，日志串得没法看，必须杀干净。

## 下一步

进「夜歩く壱」→ 等 `PC ka070001` → 按 F8 → 期待 `NATIVE-PC 0 pz000001` + `LOAD ... pz000001`。
通了以后：写 `_analysis/mkpzvpk.py` 全量转包 → DLL 加 `native=1` → 验证 ♪ → 合回 master。

## 交接

详细状态见仓库根目录 `PROGRESS.md`；逆向细节见 `_analysis\\引擎语音机制.md`（第 6 章）；
方案与进度见 `_analysis\\NATIVE_CHANNEL.md`。
**master 分支（`4e45f53`）是稳定版，不要动**；新工作都在 `native-channel`。
"""

with io.open(p, "a", encoding="utf-8", newline="") as f:
    f.write(entry.replace("\n", "\r\n"))
print("appended", len(entry))
