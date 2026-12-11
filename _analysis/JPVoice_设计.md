# JPVoice 注入模块 · 现状与设计（2026-12-08 第二轮更新）

## 一句话现状

**「屏幕台词 → PS2 语音」的映射已经解出来了，并且已经接进 DLL 自动播放。**
进游戏不用按任何键：台词一出现在屏幕上，DLL 就匹配并放对应的 PS2 录音。

## 已经能做什么

| 能力 | 状态 |
|---|---|
| PS2 侧「台词 ↔ 语音 ID」配对 | ✅ 17 章全解出（13,442 条带 ID 的记录） |
| 语音 ID → 音频文件 | ✅ AFS 名字表下标映射修正后与 PC 侧逐条对齐（误差 0.0001） |
| 屏幕文本捕获 | ✅ `JPShim` 的 `TextOutA` 钩子 → `LINE` 日志（上一轮已验证） |
| 文本 → ID → 播放 | ✅ 本模块新增（`AutoLine` / `PlayMapped` / `PumpPlay`） |
| PC 本来就有配音的行 | ✅ 跳过（不重复播），只补 PC 的缺口 9,119 句 |

## 文件与数据

游戏目录：

| 文件 | 作用 |
|---|---|
| `JPVoice.dll` | 注入模块：三个历史 hook（观察用）+ 文本 sink + 匹配器 + waveOut 放音 |
| `JPVoice.ini` | 配置：`autovoice` / `map` / `idx` / `pak` / `voicedir` / `minlen` / `window` |
| `JPVoice.map` | 文本 → 语音 ID（26,709 行，见下） |
| `JPVoice.idx` | 语音 ID → AFS 条目号（15,170 行） |
| **`voices.pak`** | **紧凑语音包：8,476 条 PC 缺口语音，24kHz IMA ADPCM，337MB** |
| `StartJP.exe` / `JPShim.dll` | 转区 + 注入（上一轮已交付） |
| `_analysis\ps2_voices\NNNNN.ogg` | 15,204 条 PS2 语音全量（PCM WAV，6.2GB，本机调试才需要） |

优先级：**有 `voices.pak` 就用它**；没有才回退到 `voicedir` 下的逐文件播放。
发布包里只放 pak，不带 `ps2_voices`。

`JPVoice.map` 每行：

```
<归一化文本> \t <语音ID> \t <1=PC没有配音,可以补> \t <章节号> \t <记录序号>
```

归一化 = 去掉空格、全角空格、换行；同一句同时收录「带说话人名」和「只有正文」两种键。

## 匹配算法（实际在 DLL 里跑的逻辑）

游戏是**按显示行**逐行输出的（一行约 24 字，超长会折行），而且**章节是已知的**：
游戏读 `spt\0105.spt` 时 `JPShim` 会回调 `JpShim_SetScriptSink`，DLL 立刻把
`g_curFile` 设成 105（`.spt` 名去掉前导零就是 map 里的章号）。于是：

1. 每来一条屏幕行 → 归一化 → 接到"累积缓冲"后面。
2. 一级：在本章、**记录号 > 当前进度**的条目里找「以累积文本开头」的键，
   先只看前 8 条，再放到 80 条；候选唯一就播。
3. 二级：累积不成立时，把本行当成新语句，同样在本章 + 进度之后找。
4. 三级：本章内**不限记录号**找（应对分支跳转、读档）；本章找不到才退到全文唯一匹配
   （这时才允许换章）。
5. 播完记住 (章节, 记录号)，下一句的搜索窗口基于它 —— 这一步把「……」「！！」
   这种靠文本根本分不出来的短句也解对了。
6. 文本不足 `minlen`（默认 6 字节 ≈ 2 个日文字）不出声；候选不唯一也不出声
   （宁可漏，不放错）。

离线全量验证（17 章 13,411 条带 ID 的行）：**召回 97.17%、精确 99.63%、AMBIG 2 条**。
剩下的漏配基本是同一角色连着好几条一模一样的「…………」，文本层面无法区分。
工具：`_analysis/eval_chapters.py`（结果在 `_analysis/eval/`）。

播放放在独立工作线程（`PumpPlay`），渲染线程只负责入队，避免读盘/开设备卡帧。

## 日志（`%TEMP%\JPVoice.log`）

```
AV-PLAY  <AFS条目号> <语音ID>   命中并播放
AV-PC    <语音ID>              这一句 PC 就有配音，跳过
AV-AMBIG <窗口>                文本命中但候选不唯一
AV-DRY   <AFS条目号> <语音ID>   自测（只记不播）
WAVPLAY  file 48000hz 1ch N b  设备开始吃这块 PCM
```

## 离线自测

```
JVTest.exe _analysis\testlines.txt        # 只匹配，不发声
JVTest.exe _analysis\testlines.txt play   # 连播放一起验证
```

`testlines.txt` 由 `_analysis\gen_testlines.py <章> <起> <止>` 生成：
按剧本自带的换行拆成屏幕行，等价于游戏实际输出的文本流。
当前基线：0106 记录 3340..3362 → 12 条带 ID 的行，12/12 全部匹配正确。

## 这一轮修掉的 bug（都影响真实运行）

1. **`PlayWavBuffer` 释放了 data 块内部指针** → 第二次播放必然
   `STATUS_HEAP_CORRUPTION (0xC0000374)`。旧版 F9 只放过一条所以没暴露。
   现在保留整块缓冲的指针（`g_pcmBuf = base`），并在 `waveOutUnprepareHeader`
   成功后才 free。
2. **`InstallHooks` 不检查地址是否在主模块镜像内** → 自测宿主进程读越界崩溃。
   现在先读 PE 的 `SizeOfImage`，RVA 超界就跳过。
3. **INI 键名是前缀匹配**（`idx=` 被当成 `id=`）。改成整键匹配。
4. 语音时长表下标错位（见 `PROGRESS.md` 的追加 7）：`mn070040` 原来是条目
   10295，正确是 **10411**；旧 demo 放的一直是别人的录音。

## 下一步可做

1. **全量试玩验证**：跑几个不同章节，看 `AV-AMBIG` 和漏配率，必要时调 `minlen`/`window`。
2. **音质选项**：现在是 24kHz / 337MB（对 48k 原音 SNR 中位 28.6dB）。
   想要更接近原声可以重建 48kHz 版（约 674MB）：
   `python mkvoicepack.py build --rate 48000`，DLL 不用改（pak 头里带 rate/order）。
3. **台词文本微差**：PC 文本与 PS2 文本目前逐字一致（抽样验证过），若某处遇到
   改词，可加一个"片段包含"兜底匹配。

## 卸载

删 `JPVoice.dll` / `JPVoice.ini` / `JPVoice.map` / `JPVoice.idx` / `voices.pak` 即可，
`StartJP.exe` + `JPShim.dll` 是转区用的，保留。
