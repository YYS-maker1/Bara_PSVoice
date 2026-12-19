# -*- coding: utf-8 -*-
"""Generate v1.3.10 docs (VERSION.md / 安装说明.md / JPVoice.sha256)."""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
D = os.path.join(ROOT, "发布", "v1.3.10")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def short(h):
    return h[:8] + "…" + h[-7:]


def human(n):
    for unit, s in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= s:
            return "%.1f %s" % (n / s, unit)
    return "%d B" % n


def data_lines(rel):
    n = 0
    for line in open(os.path.join(D, rel), encoding="utf-8", errors="replace"):
        if line.strip() and not line.startswith("#"):
            n += 1
    return n


files = {
    "JPVoice.dll": "JPVoice.dll",
    "JPShim.dll": "JPShim.dll",
    "JPVoice.map": "JPVoice.map",
    "JPVoice.idx": "JPVoice.idx",
    "JPVoice.recs": "JPVoice.recs",
    "JPVoice.recvoice": "JPVoice.recvoice",
    "JPVoice.ini": "JPVoice.ini",
    "JPVoice.chara": "JPVoice.chara",
    "StartJP.exe": "StartJP.exe",
    "StartJPNoLocale.exe": "StartJPNoLocale.exe",
    "cdvaw/pz.vpk": "cdvaw/pz.vpk",
    "cdvaw/pz.vtb": "cdvaw/pz.vtb",
    "cdvaw/pzflac.vpk": "cdvaw/pzflac.vpk",
    "cdvaw/pzflac.vtb": "cdvaw/pzflac.vtb",
}
size = {k: os.path.getsize(os.path.join(D, v)) for k, v in files.items()}
h = {k: sha(os.path.join(D, v)) for k, v in files.items()}
n_ogg = size["cdvaw/pz.vtb"] // 12
n_flac = size["cdvaw/pzflac.vtb"] // 12
n_map = data_lines("JPVoice.map")
map_keys = len({line.split("\t")[0] for line in open(os.path.join(D, "JPVoice.map"), encoding="utf-8", errors="replace")
                if line.strip() and not line.startswith("#")})
n_idx = data_lines("JPVoice.idx")
n_recs = data_lines("JPVoice.recs")
n_rv = data_lines("JPVoice.recvoice")
n_chara = data_lines("JPVoice.chara")

hist = [
    "| v0.1 – v0.5 | 2026-12-07/08 | 逆向文本系统、`spt`/`vmc` 解析、`voices.pak` 打包、注入与原生通道播放、音量联动 |",
    "| v0.9 | 2026-12-09 上午 | 整章问卷（quiz3）上线；0102–0106 首批人工对齐落地；`map_check5` 五原则复查 |",
    "| v1.0.0 | 2026-12-09 夜 | 16 章全部落地；匹配器「省略号无关比较」+ 折行前缀容忍；崩溃加固 |",
    "| v1.0.1 | 2026-12-10 | 修活动写真闪退；新增 `PatchEntryN` |",
    "| v1.0.2 / v1.0.3 | 2026-12-10 | 接「音声を続ける」开关 |",
    "| v1.1.0 | 2026-12-10 | 首个发布包；`vstop` 改为 ini 固定 |",
    "| v1.1.1 | 2026-12-10 | 发布版默认不写日志 |",
    "| v1.1.2 | 2026-12-10 | 默认 `vstop=0`（播完为止） |",
    "| v1.1.3 | 2026-12-10 | 按脚本记录号播放；compose 去重修复；问卷留空行明确静音 |",
    "| **v1.1.4** | **2026-12-11** | **序章配音上线；记录号通道四处硬伤（重复块 / 整屏重刷 / 换章回退 / 单条重复）；原生语音优先不再叠音；纯标点长行能播；包 9,496 → 10,025 条** |",
    "| **v1.1.5-beta** | **2026-12-11** | **履历（追憶）界面回放上线：滚轮每翻一行播刚滚出来的那句；补过音的行行首多一个 ♪、点它就重放；打开履历不再自动播；新增 blplay/blbtn/blopen** |",
    "| **v1.1.6-beta** | **2026-12-11** | **履历 ♪ 交给引擎原生通道（写引擎的 voice id 表，blid=1、blbtn 默认关）；修 native=1 时正文开头静音（启动预热 pz 包 + 加载重试）；写 ID 前核对语音包，杜绝坏音符** |",
    "| **v1.2.0-beta** | **2026-12-11** | **自動字幕送り（自动翻页）现在会等补丁语音播完（新增 `autowait`，默认开）；序章那句 10.95s 的长语音从 4.9s 被切 → 11.9s 完整播完** |",
    "| v1.3.0 | 2026-12-12 | 登場人物個別音声（7 条滑条）真的作用于补丁语音；履历滚动默认不出声；新增非转区启动器 StartJPNoLocale.exe |",
    "| v1.3.1 | 2026-12-13 | 履历短句点 ♪ 的尾音残留修掉（PzStaleCut 第一版）；对位表重生成（recs 58,968→61,901、recvoice 18,409→19,239 条、包 10,025→10,048 条） |",
    "| **v1.3.2** | **2026-12-13** | **序章语音按新问卷重做（有语音 64→108 句，语音包 10,048→10,080 条）；履历短句尾音的 PzStaleCut 加强（历史 16 条、只认末尾连续相等、按样本精确定位切点），修掉\"每句话只讲开头\"的误伤** |",
    "| **v1.3.3** | **2026-12-15** | **自播改为直接解 cdvaw\\pz.vpk 的 48k Ogg（stb_vorbis，跳过 44 字节 WAV 头；不再经 IMA 重打包 / 不再附带 voices48.pak）；修 native=0 时 Worker 线程 PZHEAT 调引擎 LoadVoicePack 导致的 0xC0000374 堆损坏；waveOut 状态加锁并安全 unprepare/free；发布档日志开关全关** |",
    "| **v1.3.4** | **2026-12-17** | **按 quiz9 标准答案重建 `JPVoice.recvoice`（19,044→19,045 条，240 条变动；混合取已填、rec 冲突/X 共享留空）；语音包 10,080→10,083 条；发布包去掉日志/调试文件，沿用 v1.3.3 正式二进制的日志全关配置** |",
    "| **v1.3.5** | **2026-12-17** | **修复同文台词第二次出现时正文不发声：当前源码的连续重绘去重修复 + 记录号通道 200ms 兜底播放（NativeVeto 保留）；`JPVoice.dll` 更新，其余同 v1.3.4** |",
    "| **v1.3.6** | **2026-12-17** | **0105 4790 要「何故……」补 PS 557（`JPVoice.recvoice` 105/3141 → kn060544）；重新对齐 quiz9 预填与标准答案（10,715 填 / 12,541 空）；其余同 v1.3.5** |",
    "| **v1.3.7** | **2026-12-18** | **修复活动写真重放/追憶翻页后旧句没有 ♪：履历去重键加入行号（只有同一句折成两屏的相邻行号才跳过，新页/新行号照写）；同一句折屏时保留第一屏未领取的 200ms 兜底播放；新脚本/读档时清空上一场最后播放状态；`JPVoice.dll` 更新，其余同 v1.3.6** |",
    "| **v1.3.8** | **2026-12-18** | **native PC 行不再由补丁写 ♪/语音：`JPVoice.recvoice` 中 1,154 个 non-quiz9 native 键置 `-`（quiz9 答题集合内 16 个恰好同 native nvid 的非 native 键保留）；追憶只保留引擎原生 ♪，点它播 PC 原声；DLL 同 v1.3.7** |",
    "| **v1.3.9** | **2026-12-19** | **自动翻页等待可配置且只对补丁语音行跟随「自動送り速度」五档（`JPVoice.ini` `speedwait1..5`，当前默认 500/400/350/300/200 ms；原生行保持原样）；修 pz Ogg 自播用 24k 计算 48k 语音时长导致语音放完后再空等约一倍时长；修上一句原生语音切到补丁语音时不停（`stopnative=1`，DS 缓冲跟踪并 Stop）；DLL 更新，其余同 v1.3.8** |",
    "| **v1.3.10** | **2026-12-19** | **新增无损 FLAC 语音包（`cdvaw\\pzflac.vpk`，48k 源 PCM 重打，`flacplay=1` 默认优先，dr_flac 解码走同一 waveOut；FLAC 缺失自动回退 Ogg）；修 3 屏长句折行时同文重复记录被误认导致重复念开头/两个 ♪（0107 1766/1810）；DLL、INI 更新，其余同 v1.3.9** |",
]

version = f"""# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`v1.3.10`** ｜ 发布：**2026-12-19** ｜ 分支：`master`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
| 注入模块 | `JPVoice.dll` | {human(size['JPVoice.dll'])} | `{short(h['JPVoice.dll'])}` |
| 文本→语音表 | `JPVoice.map` | {human(size['JPVoice.map'])}（**{n_map:,} 行 / {map_keys:,} 个 key**） | `{short(h['JPVoice.map'])}` |
| 语音 ID→包内条目 | `JPVoice.idx` | {human(size['JPVoice.idx'])}（{n_idx:,} 条） | `{short(h['JPVoice.idx'])}` |
| 脚本记录表 | `JPVoice.recs` | {human(size['JPVoice.recs'])}（**{n_recs:,} 行**，含序章） | `{short(h['JPVoice.recs'])}` |
| 记录号→语音 | `JPVoice.recvoice` | {human(size['JPVoice.recvoice'])}（**{n_rv:,} 条**） | `{short(h['JPVoice.recvoice'])}` |
| 运行时配置 | `JPVoice.ini` | {size['JPVoice.ini']} B | `{short(h['JPVoice.ini'])}` |
| 角色音色表 | `JPVoice.chara` | {human(size['JPVoice.chara'])}（{n_chara:,} 条） | `{short(h['JPVoice.chara'])}` |
| 启动器 | `StartJP.exe` | {size['StartJP.exe']} B | `{short(h['StartJP.exe'])}` |
| 非转区启动器 | `StartJPNoLocale.exe` | {size['StartJPNoLocale.exe']} B | `{short(h['StartJPNoLocale.exe'])}` |
| 转区/文本注入 | `JPShim.dll` | {size['JPShim.dll']} B | `{short(h['JPShim.dll'])}` |
| 原生语音包（Ogg 回退/兼容） | `cdvaw\\pz.vpk` + `pz.vtb` | {human(size['cdvaw/pz.vpk'])}（{n_ogg:,} 条） | `{short(h['cdvaw/pz.vpk'])}` |
| 无损语音包（FLAC，默认优先） | `cdvaw\\pzflac.vpk` + `pzflac.vtb` | {human(size['cdvaw/pzflac.vpk'])}（{n_flac:,} 条） | `{short(h['cdvaw/pzflac.vpk'])}` |

完整哈希见 `JPVoice.sha256`。

## 2. 这一版新做了什么（相对 v1.3.9）

### 2.1 无损 FLAC 语音包（新的默认播放路径）

- 以前补丁语音是 DLL 直接解 `cdvaw\\pz.vpk` 的 48 kHz Ogg；Ogg 本身是有损编码，等于在 PS2 源 PCM 之上又压了一层。
- v1.3.10 新增 `cdvaw\\pzflac.vpk` + `pzflac.vtb`：从 48 kHz / 16-bit 源 PCM，按与 Ogg 相同的处理
  （单声道、-5.3 dB、尾部 200 ms）重新打包成 FLAC，不再经过 Ogg 这一层有损编码。
- 运行时 `flacplay=1`（本版默认）：DLL 用 dr_flac 解 FLAC → 48 kHz 单声道 16-bit PCM →
  同一个 `PlayPcm()` / waveOut；不重采样、不二次压缩。
- FLAC 缺失或解码失败自动退回原 Ogg；`native=1` 兼容路径继续用原 Ogg 包。
- 验证：entry 11/12/13/15159 的 FLAC 解码与源 PCM 逐样本 `maxdiff=0`；测试播放入口输出
  `WAVPLAY flac 48000hz 1ch`，样本数与源 + 200 ms 尾一致。
- 规模：FLAC 包 **{n_flac:,} 条 / {human(size['cdvaw/pzflac.vpk'])}**；原 Ogg 包
  **{n_ogg:,} 条 / {human(size['cdvaw/pz.vpk'])}**（差 530 条是 v1.3.8 之后补丁不再使用的
  native 占位条目；缺条目会自动回退 Ogg）。
- 说明：PS2 AFS 里是 4-bit ADPCM，FLAC 只能保住从它解出来的 48 kHz PCM；不能还原 ADPCM
  之前的信息。

### 2.2 修复 3 屏长句折行时误认同文记录（重复念开头 / 两个 ♪）

- 0107「何も言わない」的 2694 行（rec 1766）和后面的 1810 是两份完全相同的台词，
  语音都是 `nz080076`；该句折成 3 屏。
- 旧逻辑里第二屏拼出的文本还只是整句的**前缀**，`RecIsLastFull` 要全文相等才判续屏，
  于是没拦住；16 字锚窗按“往后走”选到后面的 1810，导致第二屏重播、履历再写一个 ♪。
- 修复：新增 `RecIsLastPrefix`，对 `k>=2` 的拼接文本用头/尾锚窗检查是否为最近记录的前缀；
  是就按续屏 `hit=2` 处理，不重播、不写第二个 ♪。
- 验证：旧 DLL 600 ms 间隔日志 `1766 → 1810`；新 DLL `1766 → RECCONT 1766 → RECCONT 1766`；
  后面真正走到 1810 时仍正常认成 1810。

### 2.3 其它

- `JPVoice.ini` 增加 `flacplay` 项，本包默认 `flacplay=1`，并保留 `oggplay=1`。
- 其余映射、启动器、Ogg 包与 v1.3.9 相同。

## 3. 覆盖面

- 16 个章节 + **序章**：`op`、`0102 0103 0104 0105 0106 0107 0304 0305 0306 0307 0405 0406 0407 0506 0507 0607`
- 伪章（非剧情脚本，只参与记录号对齐）：`1001`
- `JPVoice.map`：{n_map:,} 行 / {map_keys:,} 个 key
- `JPVoice.recs`：{n_recs:,} 行（条号 = 问卷行号 − 1）
- `JPVoice.recvoice`：{n_rv:,} 条记录能按记录号直出语音
- 打包语音：Ogg **{n_ogg:,} 条**；FLAC **{n_flac:,} 条**（当前实际用到的条目）

## 4. 运行要求

- Windows（32 位游戏），需 D3D/DSound 环境；`JPVoice.dll` 为 **x86** 编译。
- 用 `StartJP.exe` 启动（负责转区与非官方 DLL 注入）。
- `JPVoice.ini` 里 **`hooks=1`** 必须保留；默认 **`native=0` + `oggplay=1` + `flacplay=1`**：
  补丁语音由 DLL 自己用 waveOut 播放，优先解 `cdvaw\\pzflac.vpk` 的 FLAC；
  FLAC 缺失/失败则解 `cdvaw\\pz.vpk` 的 48 kHz Ogg；都不走后，最后才尝试 IMA 包（本版不带）。
- `pak=` 留空（本版仍不附带 IMA 自播包）；`recplay=1` 控制记录号通道（默认开）；
  履历（追憶）界面里的 ♪ 由 **`blid=1` + `pvself=1`** 控制（引擎画 ♪、接点击，实际播放由自播接管）；
  `blplay=0` 是更早"我们自己画 ♪"的老办法，不用。
- `native=1` 旧引擎原生通道保留，但需要原 Ogg 包 `cdvaw\\pz.vpk` / `pz.vtb`。

## 5. 已知限制

- 复刻版**新增的约 8,000 句台词**原版没有录音，这些行不会有补丁语音；
- 序章有 5 句纯标点短句（「？」「！！」这类）识别不到，没有补丁语音；
- 原生语音行 / 原生无语音行的等待仍由引擎原逻辑（按「字幕表示速度」5 档表）决定，**不跟随**「自動送り速度」；
  `speedwait1..5` 只影响补丁语音行；
- 默认 `native=0` 自播：音量滑条 / 静音 / 登場人物別音声由 `ApplySelfGain` 复刻；
  `native=1` 旧引擎原生通道保留但可能有引擎解码截尾/尾音问题，仅兼容用；
- 序章的语音不跟随「登場人物個別音声」个别音量（角色表里还没有序章的 ID），只跟总音量/语音滑条；
- 路人角色（親衛隊・子供・通行人）没有滑条，只跟总音量；
- 少量 `rec` 冲突 / `X` 共享行按约定留空；`JPVoice.map` 文本回退表仍是旧表，默认 `recplay=1` 优先走记录号通道；
- 200ms 兜底只服务记录号通道；`recplay=0` 的纯文本匹配仍按 `TextOutA` 显示事件触发；
- 0105 的 `要「何故……」` 在 4846 / 4908 用 PS 485，在 4790 用 PS 557；三者 `vid` 同为 `kn060544`，只是同句不同 PS 编号；
- FLAC 包当前为 **{n_flac:,} 条 / {human(size['cdvaw/pzflac.vpk'])}**，Ogg 包为 **{n_ogg:,} 条 / {human(size['cdvaw/pz.vpk'])}**；
  同时带两份包体约 1.9 GB。无损包体积超过 Gitee 1 GB 附件额度，发布时需要按平台拆分/取舍；
- FLAC 只能保住从 PS2 AFS 的 4-bit ADPCM 解出来的 48 kHz PCM，不能还原 ADPCM 之前的信息。

## 6. 版本沿革

| 版本 | 日期 | 要点 |
|---|---|---|
{os.linesep.join(hist)}

## 7. 兼容性说明

- `JPVoice.map`、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.recvoice`、`cdvaw\\pz.vpk` / `cdvaw\\pzflac.vpk`
  **必须同版本配套**：map / recvoice 里的语音 ID 靠 idx 查条目，换包不换表会表现为随机播错或静音。
- 不想用无损包：把 `JPVoice.ini` 的 `flacplay` 改成 `0`（或删掉 `cdvaw\\pzflac.*`），就回到原 Ogg 路径。
- 只想用老办法（纯文本匹配）：把 `JPVoice.ini` 里 `recplay` 改成 `0`。

---

*详细的技术说明、复现步骤、数据字典见 `D:\\Cyc Rose\\成果归档`。*
"""

install = f"""# 语音补丁 v1.3.10 — 安装说明

适用：《薔薇ノ木ニ薔薇ノ花咲ク 復刻版》（PC 复刻版，2023-04-19 的 `Bara_re.exe`）

---

## 一、怎么装（3 步，2 分钟）

1. **解压**本压缩包，得到 `JPVoice.*`、`StartJP.exe`、`JPShim.dll`、`cdvaw\\` 等文件
2. **全部拖进游戏根目录**（`Bara_re.exe` 所在的那个文件夹），提示"是否覆盖"时选**是**
3. **以后只用 `StartJP.exe` 启动游戏**

> 安装**不需要删除任何文件**，也不会改动游戏本体的任何东西。
> 如果之前装过旧版，直接覆盖即可 —— **`JPVoice.recs` / `JPVoice.recvoice` / `cdvaw\\pz.vpk`
> 必须一起覆盖**（本版 Ogg 包仍为 10,083 条）。

### 装完应该长这样

```
Bara_re\\
├─ Bara_re.exe            ← 游戏本体（不动）
├─ StartJP.exe            ← 用这个启动（转区 + 注入）
├─ JPShim.dll             ← 转区与文本注入（必须和 StartJP.exe 同目录）
├─ JPVoice.dll            ← 语音补丁
├─ JPVoice.map            ← 字幕 → 语音的对应表（{n_map:,} 行）
├─ JPVoice.idx            ← 语音 ID → 包内条目
├─ JPVoice.recs           ← 原版脚本记录原文（按记录号播放用）
├─ JPVoice.recvoice       ← 记录号 → 语音 ID
├─ JPVoice.chara          ← 角色音量修正
├─ JPVoice.ini            ← 配置
├─ JPVoice.sha256         ← 校验用
└─ cdvaw\\
   ├─ pa.vpk / pb.vpk …   ← 游戏原有，别动
   ├─ pz.vpk              ← Ogg 语音包 / 回退（{human(size['cdvaw/pz.vpk'])}）
   ├─ pz.vtb              ← 上者的索引
   ├─ pzflac.vpk          ← 无损 FLAC 语音包（{human(size['cdvaw/pzflac.vpk'])}，默认优先）
   └─ pzflac.vtb          ← 上者的索引
```

---

## 二、要用什么启动

双击 **`StartJP.exe`** 就行。它做两件事：把进程切成日文区域（否则游戏乱码/打不开），再把 `JPVoice.dll` 注入进去。

如果杀毒软件拦它，把 `StartJP.exe`、`JPShim.dll`、`JPVoice.dll` 加进白名单。
`StartJP.exe -novoice` 可以**不加载语音补丁**启动（用来对比"有没有补丁"）。

---

## 三、这一版有什么

- 新增无损 FLAC 语音包：默认优先播放 `cdvaw\\pzflac.vpk`（48 kHz 源 PCM 重打，不再多一层 Ogg 有损编码）；
- 修复长句折成 3 屏时、同文后面还有一份记录时会把第二屏误认成另一条，导致重复念开头、履历多一个 ♪；
- 其余语音表、启动器、Ogg 回退包与 v1.3.9 相同。

## 四、排错

| 现象 | 处理 |
|---|---|
| 游戏打不开 / 乱码 | 必须用 `StartJP.exe` 启动，不要直接双击 `Bara_re.exe` |
| 完全没有补丁声音 | 确认 `JPVoice.ini` 里 `autovoice=1`、`native=0`、`oggplay=1`、`recplay=1`；确认 `cdvaw\\pz.vpk`、`pz.vtb` 在位；如果 `flacplay=1`，再确认 `cdvaw\\pzflac.vpk`、`pzflac.vtb` 也在位（FLAC 缺失会自动回退 Ogg） |
| 想关掉无损、只用 Ogg | 把 `JPVoice.ini` 的 `flacplay` 改成 `0` |
| 履历（追憶）界面里没声音 | 确认 `JPVoice.ini` 里 `blid=1`、`pvself=1`（默认开） |
| 某一句没声音 | 多半是原版那句本来就没录音（复刻版新增台词约 8,000 句）；也可能是问卷留空 |
| 想关掉补丁对比 | `StartJP.exe -novoice` |
| 声音叠在一起 | 请更新到最新版（旧版有原生语音与补丁同时响的问题） |

## 五、来源与声明

- 语音来自原版 PS2 / PSP 版本，本补丁只做"对位 + 播放"，**不包含游戏本体**
- 请配合正版游戏使用
"""

sha_lines = ["# v1.3.10 校验（SHA256  file）"]
for name in ["JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
             "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
             "StartJPNoLocale.exe", "cdvaw/pz.vpk", "cdvaw/pz.vtb",
             "cdvaw/pzflac.vpk", "cdvaw/pzflac.vtb"]:
    sha_lines.append("%s  %s" % (h[name], name))

for name, text in (("VERSION.md", version), ("安装说明.md", install), ("JPVoice.sha256", "\n".join(sha_lines) + "\n")):
    with open(os.path.join(D, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
print("wrote docs to", D)
print("n_ogg", n_ogg, "n_flac", n_flac, "map", n_map, "keys", map_keys, "recs", n_recs, "rv", n_rv)
