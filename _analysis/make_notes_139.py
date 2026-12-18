# -*- coding: utf-8 -*-
import os

ROOT = r"D:\Cyc Rose\Bara_re"
hist = os.path.join(ROOT, "发布", "history.tsv")
rows = []
for line in open(hist, encoding="utf-8"):
    t = line.strip()
    if not t or t.startswith("#"):
        continue
    if not t.startswith("|"):
        t = "| " + t + " |"
    rows.append(t)
table = "\n".join(rows)

body = """**正式版（非预发布）** · 替换 v1.3.8 成为最新版。

## 1. 这一版的重点

### 自动翻页等待可配置（只影响补丁语音行）

- 补丁语音播放结束后的额外等待，现在由 `JPVoice.ini` 的 `speedwait1..5` 控制；
  当前发布档默认值：**500 / 400 / 350 / 300 / 200 ms**（「自動送り速度」最低 → 最高）。
- 原生语音行完全保持引擎原样，不修改 `useAutoModeWait`，仍走引擎原来的等待表。
- 引擎的两个倒计时分别维护：
  - `1067C = 语音时长 + speedwait[档位]`
  - `10810 = 语音时长 + autoMessageVoiceLastWait`

### 修复补丁语音“话讲完还要干等”的时长计算

- `cdvaw\\pz.vpk` 的 Ogg 是 **48 kHz**，但旧代码用 IMA 包时代的 24 kHz
  计算自播等待，算出的语音时长是实际的两倍：实际 5.5 秒的语音会被当作 11 秒，
  语音放完后还要空等约 5.5 秒。
- 现已改用 `PlayPcm` 的实际采样率：48 kHz vpk 按 48 kHz、24 kHz IMA 回退按 24 kHz；
  `SELFWAIT` / `WAVSTOP` 日志也会显示真实采样率。

### 修复上一句原生语音切到补丁语音时的叠音

- 默认用 DirectSound 缓冲钩子跟踪引擎正在播的原生语音缓冲（22050 单声道）。
- 补丁语音开播前调用 `StopNativeVoice()` 停掉上一条原生语音；
  原生语音开始时照旧停掉补丁 waveOut。
- 新增 `JPVoice.ini` 开关 `stopnative=1`（默认开）。
- 已在序章 `sav7` 验证：补丁→原生、原生→补丁两个方向都不再叠音。

### 其它

- `JPVoice.dll` 更新；`JPVoice.ini` 新增 `speedwait1..5` 和 `stopnative=1`；
- 其余语音表、语音包、启动器与 v1.3.8 相同；发布档日志 `verbose=0`。

## 2. 安装

解压 zip，把里面的文件**覆盖到游戏根目录**（`Bara_re.exe` 所在文件夹），以后用 `StartJP.exe`
（已在日文环境里就用 `StartJPNoLocale.exe`）启动。**不需要删除任何文件**，也不改动游戏本体。

> 从 v1.3.8 升级：覆盖 `JPVoice.dll`、`JPVoice.ini` 即可；
> 其余文件与 v1.3.8 相同（保留即可）。

## 3. 附件

- `voice_patch_v1.3.9.zip` —— 补丁本体（约 679 MB；Gitee 因单文件限制分为 `.part01`–`.part07`）
- `locale_patch_v1.3.9.zip` —— 只要转区/启动、不要语音时使用
- `source_v1.3.9.zip` —— 源码与脚本

> Gitee 分卷合并：把 7 个分卷放在同一目录，执行
> `copy /b voice_patch_v1.3.9.zip.part0* voice_patch_v1.3.9.zip`（Windows）；
> 或用 7-Zip 直接打开 `part01` 解压。

## 4. 完整版本更新表（从 v0.1 到 v1.3.9）

| 版本 | 日期 | 要点 |
|---|---|---|
%s

## 5. 已知限制

- 复刻版**新增的约 8,000 句台词**原版没有录音，这些行不会有补丁语音；
- 序章有 5 句纯标点短句（「？」「！！」这类）识别不到，没有补丁语音；
- **原生语音行 / 原生无语音行的等待保持引擎原逻辑（按「字幕表示速度」5 档表），不跟随「自動送り速度」**；
  `speedwait1..5` 只影响补丁语音行；
- 默认 `native=0` 自播：音量滑条 / 静音 / 登場人物別音声由 DLL 自己处理；
  `native=1` 旧引擎原生通道保留但可能有引擎解码截尾/尾音问题，仅兼容用；
- 序章语音不跟随「登場人物個別音声」个别音量，只跟总音量/语音滑条；
- 路人角色（親衛隊・子供・通行人）没有滑条，只跟总音量；
- 少量 `rec` 冲突 / `X` 共享行按约定留空；`JPVoice.map` 文本回退表仍是旧表；
- 0105 的 `要「何故……」` 在 4846 / 4908 用 PS 485，在 4790 用 PS 557；三者 `vid` 同为 `kn060544`。

## 6. 校验

- 版本文件清单与 SHA256 见包内 `JPVoice.sha256`、`VERSION.md`；
- 本次发布资产：
  - `voice_patch_v1.3.9.zip` — `17C1B7B618E1B9242F35A0B32C80B17CBA96548BF93EE7EF74F8B1CBA550CE37`
  - `locale_patch_v1.3.9.zip` — `3D74BDB0E3C4FB972DA451D6D81B22EE46F9E7129BAC0BC5329FCDE9B9C326E9`
  - `source_v1.3.9.zip` — `CBACCFBB029660B05351F3CFD0CCCF991C3F065EF13F3093A31E3E87F66F7E33`
- Gitee 上旧版语音补丁 v1.3.8 已删除。
""" % table

out = os.path.join(ROOT, "发布", "notes", "v1.3.9.release.md")
open(out, "w", encoding="utf-8", newline="\n").write(body)
print("wrote", out, len(body), "chars")
print("rows", len(rows))
