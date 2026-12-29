# -*- coding: utf-8 -*-
"""Generate v1.4.4 release docs + hashes and update root docs.

Run after stage_release_144.py has populated 发布/v1.4.4.
"""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REL = os.path.join(ROOT, "发布")
D = os.path.join(REL, "v1.4.4")

RUNTIME_FILES = [
    ("JPVoice.dll", "注入模块（x86）"),
    ("JPVoice.map", "文本 → 语音 ID"),
    ("JPVoice.idx", "语音 ID → 包内条目"),
    ("JPVoice.recs", "脚本记录表（含序章）"),
    ("JPVoice.recvoice", "记录号 → 语音"),
    ("JPVoice.ini", "运行时配置"),
    ("JPVoice.chara", "角色音色表"),
    ("StartJP.exe", "转区启动器"),
    ("StartJPNoLocale.exe", "非转区启动器"),
    ("JPShim.dll", "转区/文本注入"),
    ("cdvaw/pz.vpk", "Ogg 语音包 / 回退（含 pz.vtb）"),
    ("cdvaw/pzflac.vpk", "无损 FLAC 语音包（含 pzflac.vtb）"),
]
BGM_FILES = [
    "bgm_runtime_chapters.tsv", "bgm_runtime_entry.tsv", "bgm_runtime_inject.tsv",
    "bgm_runtime_linepolicy.tsv", "bgm_runtime_override.tsv",
    "bgm_runtime_pc_remap.tsv",
]
SHA_FILES = [
    "JPVoice.dll", "JPShim.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
    "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
    "StartJPNoLocale.exe", "cdvaw/pz.vpk", "cdvaw/pz.vtb", "cdvaw/pzflac.vpk",
    "cdvaw/pzflac.vtb",
] + ["_analysis/" + f for f in BGM_FILES]

VERSION = "v1.4.4"
DATE = "2026-12-29"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def short(h):
    return h[:8] + "…" + h[-7:]


def data_lines(p):
    n = 0
    with open(p, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                n += 1
    return n


def sizes():
    st = {}
    for name in ("JPVoice.dll", "JPVoice.map", "JPVoice.idx", "JPVoice.recs",
                 "JPVoice.recvoice", "JPVoice.ini", "JPVoice.chara", "StartJP.exe",
                 "StartJPNoLocale.exe", "JPShim.dll", "cdvaw/pz.vpk",
                 "cdvaw/pzvtb", "cdvaw/pzflac.vpk", "cdvaw/pzflac.vtb"):
        p = os.path.join(D, name.replace("/", os.sep))
        if name == "cdvaw/pzvtb":
            p = os.path.join(D, "cdvaw", "pz.vtb")
        st[name] = (os.path.getsize(p), sha(p))
    for f in BGM_FILES:
        p = os.path.join(D, "_analysis", f)
        st["_analysis/" + f] = (os.path.getsize(p), sha(p))
    return st


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def make_version(st):
    rows = [
        ("注入模块", "JPVoice.dll", "805,376 B", short(st["JPVoice.dll"][1])),
        ("文本→语音表", "JPVoice.map", "4.3 MB（**55,003 行 / 30,480 个 key**）", short(st["JPVoice.map"][1])),
        ("语音 ID→包内条目", "JPVoice.idx", "226.1 KB（15,193 条）", short(st["JPVoice.idx"][1])),
        ("脚本记录表", "JPVoice.recs", "4.3 MB（**61,909 行**，含序章）", short(st["JPVoice.recs"][1])),
        ("记录号→语音", "JPVoice.recvoice", "291.5 KB（**22,389 条**）", short(st["JPVoice.recvoice"][1])),
        ("运行时配置", "JPVoice.ini", "4,834 B", short(st["JPVoice.ini"][1])),
        ("角色音色表", "JPVoice.chara", "212.6 KB（11,715 条）", short(st["JPVoice.chara"][1])),
        ("启动器", "StartJP.exe", "122,880 B", short(st["StartJP.exe"][1])),
        ("非转区启动器", "StartJPNoLocale.exe", "122,880 B", short(st["StartJPNoLocale.exe"][1])),
        ("转区/文本注入", "JPShim.dll", "98,304 B", short(st["JPShim.dll"][1])),
        ("Ogg 语音包", "cdvaw\\pz.vpk", "673.2 MB（**10,090 条**）+ pz.vtb", short(st["cdvaw/pz.vpk"][1])),
        ("无损语音包", "cdvaw\\pzflac.vpk", "1.1 GB（**9,574 条**）+ pzflac.vtb", short(st["cdvaw/pzflac.vpk"][1])),
    ]
    table = "\n".join("| %s | `%s` | %s | `%s` |" % r for r in rows)
    bgm_size = sum(st["_analysis/" + f][0] for f in BGM_FILES)
    bgm_rows = sum(data_lines(os.path.join(D, "_analysis", f)) for f in BGM_FILES)
    return f"""# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 — PS2/PSP 语音移植补丁

**版本号：`{VERSION}`** ｜ 发布：**{DATE}** ｜ 分支：`master`

一句话：把 PS2/PSP 原版的角色语音，按「PC 这句台词 ↔ 原版那句录音」的对应关系重新挂回去，
并用一个注入式 DLL 在 PC 复刻版运行时按字幕自动播放；本版包含 PC×PS2/PSP BGM 事件级对齐，
v1.4.1 的 BGM 共享 rec 入口同步修复、v1.4.2 的環境設定玫瑰开关仅在首页显示修复，
v1.4.3 的最终对决共享台词 BGM 误播修复，以及 v1.4.4 的 quiz10 原生语音口径修正。

---

## 1. 这一版包含什么

| 组件 | 文件 | 大小 | SHA256 |
|---|---|---|---|
{table}
| BGM 运行时表 | `_analysis\\bgm_runtime_*.tsv` | {bgm_size/1024/1024:.1f} MB（6 个，{bgm_rows:,} 行） | 见 `JPVoice.sha256` |

完整哈希见 `JPVoice.sha256`。**`_analysis\\bgm_runtime_*.tsv` 是运行时文件，必须随 DLL 一起
放到游戏根目录的 `_analysis\\` 下**；缺少时 BGM 事件策略不会生效，会退回 PC 原 BGM。
完整安装文件见 `voice_patch_v1.4.4.zip`（内含 `_analysis` 目录）。

## 2. 这一版包含什么（v1.4.0 内容 + v1.4.1/v1.4.2/v1.4.3/v1.4.4 修复）

### 2.1 v1.4.4 修正：quiz10 原生语音被误标

- 现象：0307 スリ场景（10:11）在 quiz10 中被标出 37 条 PC 原生语音，但该场景除あずさ、憲兵外
  应该没有原版语音；实际只有 30 条原生，另 7 条掏摸男台词应补 PSP 语音。
- 原因：quiz10 曾把旧 `voice_detail` 的 `actual_native` 叠加到静态 native 标记上。PC 的原生语音
  事件出现在下一条 `REC2` 之前，报告归因会落到上一条 quiz9 rec，于是上一条被误标 native。
- 修复：删除 `actual_native` 叠加层（`quiz10_build.py`）；quiz10 的 native 状态只采用 quiz9 HTML /
  `scene_lines.tsv` 的静态 `pc_vid` / `avdry_vid`。全库共 14 章 204 行误标被清除，147 条恢复为
  PSP 目标，57 条留空但仍为非原生；native 唯一键 6,908 → **6,751**。
- 重新生成 quiz10 预填/HTML/答案、`JPVoice.recvoice`（22,389 行）与 `JPVoice.map`
  （55,003 行 / 30,480 key）。0307 スリ：native 37→30，目标 6→**13**。
- 本版不更新 DLL、语音包、BGM 运行时表、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.chara` 与启动器。

### 2.2 v1.4.3 修复：最终对决共享台词 BGM 误播

- 现象：红 BGM 模式下，あずさ编 / 真弓编最终对决到「要は月明かりの中、幹彦の教授室の中に立った。」时响起 track 1「薔薇ノ木ニ薔薇ノ花咲ク」，但这两条分支此处应静音。
- 原因一：`0102/2934` 的 BGM 入口只属于 `g06_s040`（心中END），但同一 rec 也是其余五条最终对决分支的共享台词；旧 `SYNC_PS` 会在分支中途强切到 track 1。
- 原因二：该句前 PC 的 BGM 停止命令 `ip=374408` 被逐行 `common` 策略丢弃，所以原有曲子不会停。
- 修复：入口改为 `SYNC_PS_FRESH`，只在本场第一句应用；`bgm_linepolicy_overrides.tsv` 把 `0102/2934` 设为 `pc_only`，让 PC 停止命令通过。同类 13 条共享台词入口也统一改为 `SYNC_PS_FRESH` / `SYNC_PC_FRESH`。
- 实测：`g01_s046`（あずさ编）、`g03_s043`（真弓编）在 rec2934 `BGMQ policy=2 applied=1`、`BGMENTRY fresh-only skipped`，不再播 track 1；`g06_s040` 干净入口仍 `BGMENTRY want=1 apply`，正常播 track 1。
- 本版更新 `JPVoice.dll` 与 6 个 `bgm_runtime_*.tsv`；语音包、语音映射、quiz10 均同 v1.4.2。

### 2.3 v1.4.2 修复：環境設定玫瑰开关只在第 1 页显示

- `CGame+0x219C` 实际是環境設定の現在页号（1/2/3）。旧代码把它当布尔标志（`!=0`），
  导致翻到第 2/3 页时两朵蔷薇还显示。
- 改为第 1 页（`==1`）才显示；第 2/3 页隐藏，翻回第 1 页恢复。
- 实测：第 1 页两个 overlay `vis=1`，第 2/3 页 `vis=0`，回第 1 页 `vis=1`。
- 本版仅重新编译 `JPVoice.dll`；BGM 入口表与语音包同 v1.4.1。

### 2.4 v1.4.1 修复：BGM 共享 rec 入口同步

- 修复 `ENTRY_SYNC` 在 common / PC-only 共享台词（`linepolicy=mixed`）上错误强制同步 BGM：
  `0103/1979`（`1:32「無視」`）不再把 track 25 切到 track 9；`0607/1809` 等同类入口一并处理。
- 生成器对 8 条 mixed 入口降级为 `CONFLICT`（不强制同步）；`JPVoice.dll` 与 v1.4.0 相同，
  仅 `_analysis\\bgm_runtime_entry.tsv` 等运行时表更新。
- 发布默认保持：新语音=红（`newvoice=1`，开），新 BGM=白（`newbgm=0`，关）；
  想开 BGM 在「環境設定」把音乐蔷薇点红，或改 `newbgm=1`。

### 2.5 quiz10：按 PSP VMC 重建活动写真语音映射（v1.4.4 原生口径修正）

- PS 侧改为**PSP VMC**（实际台词和 voice id），不再沿用 quiz9 的 PS2 voice id；PC 侧仍使用
  quiz9 问卷的完整 PC 行（64,685 行）。
- **PC 原生语音优先**：native 只认静态 `pc_vid` / `avdry_vid`；全库 native 行 10,612 条，
  6,751 个 native `(章, rec)` 键在 `JPVoice.recvoice` 中写 `-`。
- 活动写真预填 **10,948** 条目标（含 op 共 11,003）；5 条旧答案经同 voice id 回退补回；
  0102 的手写表只保留 spoken 行；旧 quiz9 的 10,724 条目标全部保留，另有 279 条新目标。
- v1.4.4 定向复测 0307 スリ（10:11）：目标 **13/13**、native 30 条、0 条 AV-PLAY 违规、
  `seq_equal=1`；此前被误标 native 的 7 条掏摸男台词已由 recvoice 恢复播放。
- 482 场全量 run 是 v1.4.4 之前的数据（旧 native 口径），本版未重跑；旧的
  `10,801 目标 / 10,524 native / 398 seq_equal` 等数字仅作历史记录。
- 语音包在 v1.4.0 已补齐并沿用：Ogg 10,083 → **10,090** 条，FLAC 9,553 → **9,574** 条。
  `nr180015`（AFS 13543）不在 FLAC 包但 Ogg 包有；它同时因 `native_key` 冲突被 recvoice
  写为 `-`，不属于可播目标。
- quiz10 的 HTML、预填、答案、验证报告和原始测试数据已归档（见 `成果归档`）。

### 2.6 PC×PS2/PSP BGM 事件级对齐

- 新增 PC/PS2/PSP BGM 事件对齐：按事件台词对齐 PS BGM cue，按事件入口做 ENTRY_SYNC，
  在运行时覆盖/抑制 PC BGM 并用 PS BGM 注入；包含序章、雨场景、事件入口曲目等修复。
- 运行时使用 6 个 `_analysis\\bgm_runtime_*.tsv` 表（共 {bgm_rows:,} 行），由 `bgm=1` 打开；
  `bgmdebug=1` 只控制 BGM 调试日志（仍需要 `verbose=1`）。
- 「環境設定」界面新增两枚玫瑰开关：**新 BGM** 与 **新语音**；红=开、白=关，点击立即写入
  `JPVoice.ini` 的 `newbgm=` / `newvoice=`，重启后保持。关闭新 BGM 会回到 PC 原 BGM；
  关闭新语音会停止补丁语音和履历里的新增 ♪。
- **发布档默认：新语音=红（`newvoice=1`，开），新 BGM=白（`newbgm=0`，关）**；
  想听本版 BGM 对齐，在「環境設定」把音乐旁的玫瑰点成红色，或把 `newbgm` 改成 `1`。
  `bgm` 主开关保持 `1`，`bgmconflict` 默认 0（mixed 点保守按 PC）。

### 2.7 其它

- 补上 v1.3.11 之后 0306 的 4 条 quiz9 语音答案；该提交随 v1.4.0 首次进入正式包。
- v1.4.0 更新了 `JPVoice.dll`（quiz10 matcher 修复 + BGM/设置界面）、`JPVoice.map`、
  `JPVoice.recvoice`、`JPVoice.ini`、`cdvaw\\pz.vpk` / `pzflac.vpk`；v1.4.1 沿用同一 DLL；
  v1.4.2 为「玫瑰只在環境設定第 1 页显示」更新了 `JPVoice.dll`；v1.4.3 为最终对决共享台词 BGM 修复更新了 `JPVoice.dll` 与 BGM 运行时表；v1.4.4 只更新 quiz10 映射（`JPVoice.recvoice` / `JPVoice.map`）与相关问卷/期望表。
- `JPVoice.idx`、`JPVoice.recs`、`JPVoice.chara`、启动器仍为 v1.3.11 配套版本。

## 3. 覆盖面

- 16 个正章 + **序章**：`op`、`0102 0103 0104 0105 0106 0107 0304 0305 0306 0307 0405 0406 0407 0506 0507 0607`
- `JPVoice.map`：55,003 行 / 30,480 个 key
- `JPVoice.recs`：61,909 行
- `JPVoice.recvoice`：22,389 条
- `JPVoice.idx`：15,193 条；`JPVoice.chara`：11,715 条
- 活动写真：482 场 / 64,685 个 PC 行；quiz10 目标 10,948（含 op 11,003），native 10,612
- Ogg 语音包：10,090 条；FLAC 语音包：9,574 条
- BGM 运行时策略表：6 个文件 / {bgm_rows:,} 行；BGM 调研与事件表也在归档中

## 4. 运行要求

- Windows（32 位游戏），需 D3D/DSound 环境；`JPVoice.dll` 为 **x86** 编译。
- 用 `StartJP.exe` 启动（负责转区与非官方 DLL 注入）。
- `JPVoice.ini` 里 **`hooks=1`** 必须保留；默认 **`native=0` + `oggplay=1` + `flacplay=1`**：
  补丁语音由 DLL 自己用 waveOut 播放，优先解 `cdvaw\\pzflac.vpk` 的 FLAC；缺失或失败回退
  `cdvaw\\pz.vpk` 的 48 kHz Ogg。
- BGM：`bgm=1` + `newbgm=0`（发布默认，蔷薇白色；点红或改成 1 打开）；需要 `_analysis\\bgm_runtime_*.tsv`。
  新增语音：`newvoice=1`（发布默认，蔷薇红色）。两个开关可在游戏「環境設定」界面点击切换。
- `JPVoice.recs` / `JPVoice.recvoice` / `JPVoice.map` / `JPVoice.idx` / `cdvaw\\pz.vpk` /
  `cdvaw\\pzflac.vpk` 必须同版本配套；从 v1.3.x 升级建议整套覆盖（本版 `_analysis` 也要复制）。

## 5. 已知限制

- quiz10 的 482 场全量 run 早于 v1.4.4 native 修正，本版未重跑；0307 スリ已定向复测通过。
  旧 run 的历史差异主要是逐 rec 错位、13 条 `no_rec`、52 条 recvoice 冲突
  （32 rec_conflict / 12 native_key / 8 x_shared）、9 个 mixed rec，以及少量分支 voice/覆盖缺失；
  group16 `16:12` 的 27180018 等问题仍在。详见 `_analysis/pc_psp_test/报告_quiz10全量验证.md`
  （已标注为历史口径）。
- BGM 事件策略初版的 mixed（PC 5 / PS 2）与 unresolved（PC 12 / PS 11）点采用保守处理；
  共享 rec 的入口同步在 v1.4.1 已对 8 条 mixed 入口降级为 `CONFLICT`，v1.4.3 又把 13 条分支共享入口改为 fresh-only，并放行 `0102/2934` 的 PC 停止命令；
  其余共享 rec 分支仍需运行时状态推导；详见 `_analysis/BGM事件级策略摘要.md`。
- 复刻版新增的约 8,000 句台词原版没有录音，这些行不会有补丁语音。
- 原生语音行 / 原生无语音行的等待保持引擎原逻辑（按「字幕表示速度」5 档表）；
  `speedwait1..5` 只影响补丁语音行。
- 默认 `native=0` 自播；`native=1` 旧引擎原生通道保留但需原 Ogg 包，仅兼容用。
- 序章语音不跟随「登場人物個別音声」个别音量，只跟总音量/语音滑条。
- 少量 `rec` 冲突 / `X` 共享行按约定留空。

## 6. 版本沿革

| 版本 | 日期 | 要点 |
|---|---|---|
| v0.1 – v0.5 | 2026-12-07/08 | 逆向文本系统、`spt`/`vmc` 解析、`voices.pak` 打包、注入与原生通道播放、音量联动 |
| v0.9 | 2026-12-09 上午 | 整章问卷（quiz3）上线；0102–0106 首批人工对齐落地；`map_check5` 五原则复查 |
| v1.0.0 | 2026-12-09 夜 | 16 章全部落地；匹配器「省略号无关比较」+ 折行前缀容忍；崩溃加固 |
| v1.0.1 | 2026-12-10 | 修活动写真闪退；新增 `PatchEntryN` |
| v1.0.2 / v1.0.3 | 2026-12-10 | 接「音声を続ける」开关 |
| v1.1.0 | 2026-12-10 | 首个发布包；`vstop` 改为 ini 固定 |
| v1.1.1 | 2026-12-10 | 发布版默认不写日志 |
| v1.1.2 | 2026-12-10 | 默认 `vstop=0`（播完为止） |
| v1.1.3 | 2026-12-10 | 按脚本记录号播放；compose 去重修复；问卷留空行明确静音 |
| **v1.1.4** | **2026-12-11** | **序章配音上线；记录号通道四处硬伤（重复块 / 整屏重刷 / 换章回退 / 单条重复）；原生语音优先不再叠音；纯标点长行能播；包 9,496 → 10,025 条** |
| **v1.1.5-beta** | **2026-12-11** | **履历（追憶）界面回放上线：滚轮每翻一行播刚滚出来的那句；补过音的行行首多一个 ♪、点它就重放；打开履历不再自动播；新增 blplay/blbtn/blopen** |
| **v1.1.6-beta** | **2026-12-11** | **履历 ♪ 交给引擎原生通道（写引擎的 voice id 表，blid=1、blbtn 默认关）；修 native=1 时正文开头静音（启动预热 pz 包 + 加载重试）；写 ID 前核对语音包，杜绝坏音符** |
| **v1.2.0-beta** | **2026-12-11** | **自動字幕送り（自动翻页）现在会等补丁语音播完（新增 `autowait`，默认开）；序章那句 10.95s 的长语音从 4.9s 被切 → 11.9s 完整播完** |
| v1.3.0 | 2026-12-12 | 登場人物個別音声（7 条滑条）真的作用于补丁语音；履历滚动默认不出声；新增非转区启动器 StartJPNoLocale.exe |
| v1.3.1 | 2026-12-13 | 履历短句点 ♪ 的尾音残留修掉（PzStaleCut 第一版）；对位表重生成（recs 58,968→61,901、recvoice 18,409→19,239 条、包 10,025→10,048 条） |
| **v1.3.2** | **2026-12-13** | **序章语音按新问卷重做（有语音 64→108 句，语音包 10,048→10,080 条）；履历短句尾音的 PzStaleCut 加强（历史 16 条、只认末尾连续相等、按样本精确定位切点），修掉\"每句话只讲开头\"的误伤** |
| **v1.3.3** | **2026-12-15** | **自播改为直接解 cdvaw\\pz.vpk 的 48k Ogg（stb_vorbis，跳过 44 字节 WAV 头；不再经 IMA 重打包 / 不再附带 voices48.pak）；修 native=0 时 Worker 线程 PZHEAT 调引擎 LoadVoicePack 导致的 0xC0000374 堆损坏；waveOut 状态加锁并安全 unprepare/free；发布档日志开关全关** |
| **v1.3.4** | **2026-12-17** | **按 quiz9 标准答案重建 `JPVoice.recvoice`（19,044→19,045 条，240 条变动；混合取已填、rec 冲突/X 共享留空）；语音包 10,080→10,083 条；发布包去掉日志/调试文件，沿用 v1.3.3 正式二进制的日志全关配置** |
| **v1.3.5** | **2026-12-17** | **修复同文台词第二次出现时正文不发声：当前源码的连续重绘去重修复 + 记录号通道 200ms 兜底播放（NativeVeto 保留）；`JPVoice.dll` 更新，其余同 v1.3.4** |
| **v1.3.6** | **2026-12-17** | **0105 4790 要「何故……」补 PS 557（`JPVoice.recvoice` 105/3141 → kn060544）；重新对齐 quiz9 预填与标准答案（10,715 填 / 12,541 空）；其余同 v1.3.5** |
| **v1.3.7** | **2026-12-18** | **修复活动写真重放/追憶翻页后旧句没有 ♪：履历去重键加入行号（只有同一句折成两屏的相邻行号才跳过，新页/新行号照写）；同一句折屏时保留第一屏未领取的 200ms 兜底播放；新脚本/读档时清空上一场最后播放状态；`JPVoice.dll` 更新，其余同 v1.3.6** |
| **v1.3.8** | **2026-12-18** | **native PC 行不再由补丁写 ♪/语音：`JPVoice.recvoice` 中 1,154 个 non-quiz9 native 键置 `-`（quiz9 答题集合内 16 个恰好同 native nvid 的非 native 键保留）；追憶只保留引擎原生 ♪，点它播 PC 原声；DLL 同 v1.3.7** |
| **v1.3.9** | **2026-12-19** | **自动翻页等待可配置且只对补丁语音行跟随「自動送り速度」五档（`JPVoice.ini` `speedwait1..5`，当前默认 500/400/350/300/200 ms；原生行保持原样）；修 pz Ogg 自播用 24k 计算 48k 语音时长导致语音放完后再空等约一倍时长；修上一句原生语音切到补丁语音时不停（`stopnative=1`，DS 缓冲跟踪并 Stop）；DLL 更新，其余同 v1.3.8** |
| **v1.3.10** | **2026-12-19** | **新增无损 FLAC 语音包（`cdvaw\\pzflac.vpk`，48k 源 PCM 重打，`flacplay=1` 默认优先，dr_flac 解码走同一 waveOut；FLAC 缺失自动回退 Ogg）；修 3 屏长句折行时同文重复记录被误认导致重复念开头/两个 ♪（0107 1766/1810）；DLL、INI 更新，其余同 v1.3.9** |
| **v1.3.11** | **2026-12-21** | **0306 章「無視（憲実監禁中）」（あずさ＆光伸 / 金×火）补齐 5 句语音；`JPVoice.recvoice` 5 条唯一映射；DLL/INI/语音包同 v1.3.10** |
| **v1.4.0** | **2026-12-27** | **quiz10 按 PSP VMC 重做（发布时 10,801 目标 / 10,524 native；v1.4.4 修正为 10,948 / 10,612；全量 482 场验证，group13 回退修复）；PC×PS2/PSP BGM 事件级对齐（含序章/雨场景、运行时策略、设置界面玫瑰开关）；补齐 21 条语音包条目；`JPVoice.dll`/map/recvoice/INI/包更新** |
| **v1.4.1** | **2026-12-27** | **修复 BGM ENTRY_SYNC 在 common/pc_only 共享 rec 上的误切（0103/1979 不再切到 track 9；8 条 mixed 入口降级 `CONFLICT`）；运行时表更新，DLL 同 v1.4.0；默认新 BGM 白/关、新语音 红/开** |
| **v1.4.2** | **2026-12-27** | **修复環境設定两枚蔷薇在翻到第 2/3 页时仍显示：`CGame+0x219C` 实际是页号，改为只判断 `==1`；DLL 更新，其余同 v1.4.1；默认新 BGM 白/关、新语音 红/开** |
| **v1.4.3** | **2026-12-27** | **修复最终对决共享台词 BGM 误播：`0102/2934` 入口只对 `g06_s040` 生效（`SYNC_PS_FRESH`），13 条共享入口统一 fresh-only；放行该句 PC 停止命令，あずさ/真弓分支不再误播 track 1；DLL 与 BGM 运行时表更新，其余同 v1.4.2；默认新 BGM 白/关、新语音 红/开** |
| **v1.4.4** | **2026-12-29** | **修正 quiz10 原生语音误标：删除旧 `voice_detail` 的 `actual_native` 叠加层，native 只认静态 `pc_vid`/`avdry_vid`；14 章 204 行误标清除，147 条目标恢复；0307 スリ native 37→30、目标 6→13；重建 recvoice/map/HTML/期望表；DLL 与语音包同 v1.4.3；默认新 BGM 白/关、新语音 红/开** |

## 7. 兼容性说明

- `JPVoice.map`、`JPVoice.idx`、`JPVoice.recs`、`JPVoice.recvoice`、`cdvaw\\pz.vpk` /
  `cdvaw\\pzflac.vpk`、`_analysis\\bgm_runtime_*.tsv` **必须同版本配套**：语音 ID 靠 idx 查条目，
  换包不换表会表现为随机播错或静音；缺 BGM 表时 BGM 事件策略退回 PC 原 BGM。
- 从 v1.3.x 升级建议整套覆盖（包括 `_analysis` 目录）；只覆盖 `recvoice` 不够。
- 不想用无损包：把 `JPVoice.ini` 的 `flacplay` 改成 `0`（或删掉 `cdvaw\\pzflac.*`）。
- BGM 事件策略发布默认关闭（`newbgm=0`，白玫瑰）；想用就把 `newbgm` 改成 `1`
  （或点设置界面的音乐玫瑰）。总开关 `bgm` 默认保持 1。
- 不想用新增语音：把 `newvoice` 改成 `0`。

---

*详细的技术说明、复现步骤、数据字典见 `D:\\Cyc Rose\\成果归档`。*
"""


def make_install(st):
    return f"""# 语音补丁 {VERSION} — 安装说明

适用：《薔薇ノ木ニ薔薇ノ花咲ク 復刻版》（PC 复刻版，2023-04-19 的 `Bara_re.exe`）

---

## 一、怎么装（3 步，2 分钟）

1. **解压**本压缩包，得到 `JPVoice.*`、`StartJP.exe`、`JPShim.dll`、`cdvaw\\`、`_analysis\\` 等文件和文件夹
2. **全部拖进游戏根目录**（`Bara_re.exe` 所在的那个文件夹），提示"是否覆盖"时选**是**
3. **以后只用 `StartJP.exe` 启动游戏**

> 安装**不需要删除任何文件**，也不会改动游戏本体的任何东西。
> **本版必须整套覆盖**（不能只换 `recvoice`）：`JPVoice.dll`、`JPVoice.map`、
> `JPVoice.recvoice`、`JPVoice.ini`、`cdvaw\\pz.vpk`、`cdvaw\\pzflac.vpk`、
> `_analysis\\bgm_runtime_*.tsv` 都要同版本配套。
> `_analysis\\bgm_runtime_*.tsv` 是 BGM 事件策略的运行时表；少了它 BGM 新功能会退回 PC 原曲。

### 装完应该长这样

```
Bara_re\\
├─ Bara_re.exe            ← 游戏本体（不动）
├─ StartJP.exe            ← 用这个启动（转区 + 注入）
├─ JPShim.dll             ← 转区与文本注入（必须和 StartJP.exe 同目录）
├─ JPVoice.dll            ← 语音补丁
├─ JPVoice.map            ← 字幕 → 语音的对应表（55,003 行）
├─ JPVoice.idx            ← 语音 ID → 包内条目
├─ JPVoice.recs           ← 原版脚本记录原文（按记录号播放用）
├─ JPVoice.recvoice       ← 记录号 → 语音 ID
├─ JPVoice.chara          ← 角色音量修正
├─ JPVoice.ini            ← 配置
├─ JPVoice.sha256         ← 校验用
├─ _analysis\\
│  ├─ bgm_runtime_chapters.tsv
│  ├─ bgm_runtime_entry.tsv
│  ├─ bgm_runtime_inject.tsv
│  ├─ bgm_runtime_linepolicy.tsv
│  ├─ bgm_runtime_override.tsv
│  └─ bgm_runtime_pc_remap.tsv
└─ cdvaw\\
   ├─ pa.vpk / pb.vpk …   ← 游戏原有，别动
   ├─ pz.vpk              ← Ogg 语音包 / 回退（10,090 条）
   ├─ pz.vtb
   ├─ pzflac.vpk          ← 无损 FLAC 语音包（9,574 条，默认优先）
   └─ pzflac.vtb
```

---

## 二、要用什么启动

双击 **`StartJP.exe`** 就行。它做两件事：把进程切成日文区域（否则游戏乱码/打不开），再把 `JPVoice.dll` 注入进去。

如果杀毒软件拦它，把 `StartJP.exe`、`JPShim.dll`、`JPVoice.dll` 加进白名单。
`StartJP.exe -novoice` 可以**不加载语音补丁**启动（用来对比"有没有补丁"）。

---

## 三、这一版有什么

- **v1.4.4 修正**：quiz10 原生语音只认静态档；0307 スリ由 37 native / 6 目标改为 30 native / 13 目标，全库 14 章 204 行误标清除；重建 recvoice/map/HTML/期望表。
- **v1.4.3 修复**：BGM 红模式下，あずさ编 / 真弓编最终对决共享台词不再误播 track 1；入口只对 `g06_s040` 生效，且该句 PC 停止命令已放行。
- **v1.4.2 修复**：環境設定两枚玫瑰开关现在只在第 1 页显示；翻到第 2/3 页会隐藏，
  翻回第 1 页恢复（`CGame+0x219C` 实际是页号 1/2/3）。
- **v1.4.1 修复**：BGM `ENTRY_SYNC` 在 common / PC-only 共享台词上不再强制同步；
  `0103/1979`（`1:32「無視」`）不再把 track 25 切到 track 9，0103/25 等同类 8 条入口
  已降级为 `CONFLICT`（详见发布说明）。
- **quiz10 重制**：活动写真 482 场按 PSP VMC 重新对位，v1.4.4 修正后 10,948 个目标；PC 原生 10,612 行不补音；
  group13 重复 `「…………」` 回退问题已修。
- **PC×PS2/PSP BGM 事件级对齐**：事件级 BGM 策略、入口同步、序章与雨场景修复；
  需要 `_analysis\\bgm_runtime_*.tsv`。
- **環境設定新增两枚玫瑰开关**：**新 BGM** / **新语音**；红=开、白=关，立即生效并写回 `JPVoice.ini`
  （`newbgm` / `newvoice`），重启后保持。**发布默认：新语音=红（开），新 BGM=白（关）**。
- **语音包补齐（v1.4.0）**：Ogg 10,083→10,090 条，FLAC 9,553→9,574 条；21 条 quiz10 新语音已全部入包；v1.4.4 沿用。
- 无损 FLAC 默认播放 / Ogg 回退、音量与履历功能保持 v1.3.11 的行为。

## 四、排错

| 现象 | 处理 |
|---|---|
| 游戏打不开 / 乱码 | 必须用 `StartJP.exe` 启动，不要直接双击 `Bara_re.exe` |
| 完全没有补丁声音 | 确认 `JPVoice.ini` 里 `autovoice=1`、`native=0`、`oggplay=1`、`recplay=1`；确认 `cdvaw\\pz.vpk`、`pz.vtb` 在位；如果 `flacplay=1`，再确认 `cdvaw\\pzflac.vpk`、`pzflac.vtb` 也在位（FLAC 缺失会自动回退 Ogg）；确认 `_analysis\\bgm_runtime_*.tsv` 已复制 |
| BGM 还是 PC 原曲 | **发布默认新 BGM=白（关）**；在「環境設定」点成红色或把 `newbgm` 改成 `1`。仍不行时确认 `bgm=1`、`_analysis\\bgm_runtime_*.tsv` 六个表在位 |
| 想关掉无损、只用 Ogg | 把 `JPVoice.ini` 的 `flacplay` 改成 `0` |
| 想关掉新增 BGM / 新增语音 | 在「環境設定」点对应玫瑰，或改 ini 的 `newbgm=0` / `newvoice=0` |
| 履历（追憶）界面里没声音 | 确认 `JPVoice.ini` 里 `blid=1`、`pvself=1`（默认开） |
| 某一句没声音 | 多半是原版那句本来就没录音（复刻版新增台词约 8,000 句）；也可能是问卷留空或已知的 rec 冲突 |
| 想关掉补丁对比 | `StartJP.exe -novoice` |
| 声音叠在一起 | 请更新到最新版（旧版有原生语音与补丁同时响的问题） |

## 五、来源与声明

- 语音来自原版 PS2 / PSP 版本，本补丁只做"对位 + 播放"，**不包含游戏本体**
- 请配合正版游戏使用
"""


def update_readme():
    p = os.path.join(ROOT, "README.md")
    s = open(p, encoding="utf-8").read()
    s = s.replace(
        "到本仓库 **Releases** 页面下载最新的补丁 zip（v1.4.3 为 `voice_patch_v1.4.3.zip`，",
        "到本仓库 **Releases** 页面下载最新的补丁 zip（v1.4.4 为 `voice_patch_v1.4.4.zip`，")
    import re
    # Replace only the v1.4.4 section on reruns; keep v1.4.3/v1.4.2/v1.4.1/v1.4.0 history.
    s = re.sub(r"## v1\.4\.4：.*?(?=## v1\.4\.3：|## v1\.4\.2：|## v1\.4\.1：|## v1\.4\.0：|## 目录\n)", "", s, flags=re.S)
    section = """## v1.4.4：quiz10 原生语音误标修正

- 删除 quiz10 中旧 `voice_detail` 的 `actual_native` 叠加层；PC 原生语音事件在下一句 `REC2` 之前，报告归因会落到上一条 quiz9 rec，导致 14 章 204 行误标。
- native 只认 quiz9 HTML / `scene_lines.tsv` 的静态 `pc_vid` / `avdry_vid`；147 条恢复为 PSP 目标，57 条留空但仍为非原生；native 唯一键 6,908 → 6,751。
- 0307 スリ（10:11）：native 37 → 30，目标 6 → 13；定向复测 13/13 目标、0 条 AV-PLAY 违规、`seq_equal`。
- 重建 quiz10 预填/HTML/答案、`JPVoice.recvoice`（22,389 行）与 `JPVoice.map`（55,003 行 / 30,480 key）；DLL、语音包与 BGM 表同 v1.4.3；默认新语音=红（`newvoice=1`）、新 BGM=白（`newbgm=0`）。

"""
    anchor = "## v1.4.3：最终对决共享台词 BGM 修复\n"
    if anchor in s:
        s = s.replace(anchor, section + anchor, 1)
    else:
        s = s.replace("## 目录\n", section + "## 目录\n", 1)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def main():
    st = sizes()
    ver = make_version(st)
    ins = make_install(st)
    write(os.path.join(D, "VERSION.md"), ver)
    write(os.path.join(ROOT, "VERSION.md"), ver)
    write(os.path.join(D, "安装说明.md"), ins)
    write(os.path.join(ROOT, "安装说明.md"), ins)
    lines = ["# v1.4.4 校验（SHA256  file）"]
    for name in SHA_FILES:
        p = os.path.join(D, name.replace("/", os.sep))
        lines.append("%s  %s" % (sha(p), name))
    sha_text = "\n".join(lines) + "\n"
    write(os.path.join(D, "JPVoice.sha256"), sha_text)
    write(os.path.join(ROOT, "JPVoice.sha256"), sha_text)
    update_readme()
    print("wrote VERSION/安装说明/JPVoice.sha256; files", len(SHA_FILES))
    print("JPVoice.dll", st["JPVoice.dll"])
    print("JPVoice.map", st["JPVoice.map"])
    print("JPVoice.recvoice", st["JPVoice.recvoice"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
