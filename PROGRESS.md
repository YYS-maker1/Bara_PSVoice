# 薔薇ノ木 復刻版 · JPVoice 当前状态（2026-12-08 晚）

> **✅ `.vmc` 已解开，「屏幕台词 → PS2 语音」配对完成，并且已经接进游戏自动播放。**
> 详细结论见 `_analysis\PROGRESS.md` 追加 7~10 与 `_analysis\JPVoice_设计.md`；
> 本文件后面保留的是旧假设记录，**不要**再按它去"逆向 ELF 找解释器"，那条路已经不需要了。

## 三句话结论

1. `.vmc` 代码区 = `[op][固定个数参数]` 的扁平流，15 个 opcode，
   常量池按**字地址**引用（值为 V → 池项起始字节 `4V+8`）。
2. 一行台词的记录里，`3 <池指针→语音ID>` 和 `3 <池指针→台词>` 同属一条记录
   → **配对直接可读**，不需要推理。
3. 运行时：`JPVoice.dll` 抓屏幕文本 → 查 `JPVoice.map` → 播
   `_analysis\ps2_voices\<条目号>.ogg`（PCM WAV，waveOut），PC 已有配音的行自动跳过。

## 数字

- 17 章 / 40,178 条行记录 / 13,555 条带语音 ID / 13,442 条同时有 ID+文本
- 字/秒校验：中位 5.19，96.4% 在 2~10（配对正确的外部证据）
- PC 已配音 4,436 行（32.7%）；**可补 9,119 行 / 8,541 个唯一 ID / 7.80 小时**
- `0109` 章 PC 一条配音都没有，最适合当 demo
- **全章离线验证：召回 97.17%、精确 99.63%**（13,411 条带 ID 的行，见 `_analysis/eval/summary.json`）

## 分发形态（2026-12-08 追加：已完成）

- 语音不再依赖 `_analysis\ps2_voices`（6.17GB），改成单文件 **`voices.pak`**：
  只含 PC 缺口的 8,476 条，24kHz IMA ADPCM 4bit，**337MB**（7.80 小时）。
- DLL 自己解码（无外部编解码器），ini 里 `pak=voices.pak`；没有 pak 才回退到逐文件。
- 整个发布包 = `StartJP.exe` + `JPShim.dll` + `JPVoice.dll` + `JPVoice.ini`
  + `JPVoice.map` + `JPVoice.idx` + `voices.pak` ≈ **325MB**。
- 生成：`python _analysis\mkvoicepack.py build`（可选 `--rate 48000` 换 674MB 高音质版）。

## 怎么测

- 双击 `StartJP.exe` 进游戏，走到有台词的地方就会自动出声
- 日志 `%TEMP%\JPVoice.log`：`AV-PLAY` 命中并播放 / `AV-PC` PC 本来就有 / `AV-AMBIG` 候选不唯一
- 离线自测：`JVTest.exe _analysis\testlines.txt play`
- 语音包自检：`PackDump.exe 10411` → `%TEMP%\pak_10411.wav`

---

## （旧记录）2026-12-08 追加 7：ID 编号规律（已被上面的结论取代）

- ID = 角色码(2) + 章节(2) + 编号(4)；每个 .vmc 正好对应一个章节（0106→07、0304→09…0607→18）
- 编号范围都是 1..~1020，而每文件文本 1000~2900 条 → 编号不是全章台词序号
- ID 序列按池内顺序约 80% 递增（簇内 84~93%）→ 编号跟随剧情顺序
- 对照 PS2 场景表：mn070040 夜歩く・弐 → mn070089 追跡 → mn070135 → mn070168 …
  → 每个事件/场景分配一个编号区间，区间内按行递增
- **强假设（已废）**：ID 编号 = 场景基址 + 行号；不必再验证，直接走指令流
- 新增脚本：id_numbers.py / id_order.py / num_span.py / spk_matrix.py（说话人与前缀共现矩阵）
