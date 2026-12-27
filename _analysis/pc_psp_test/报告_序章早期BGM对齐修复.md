# 序章早期 BGM 对齐修复（第一句「うわっ！」起）

> 日期：2026-12-26
> 用户报告：PC 序章进行到第 16 句 `要「うわっ！」` 时，PSP 开始播放 **track 9「それは当たり前の日々」**，但 PC 在该句和下一句都无声。
> 结论：**已修复并实机验证**。PC 序章现在按 PSP 实机顺序：
> 母の手紙 track 1 → 走廊停止 → 第一句「うわっ！」track 9，并在下一句继续保持。
> 本次只改数据表和生成器，**DLL 不需要重编译**。

## 1. 用户听到的现象与直接原因

修复前 PC 序章的 BGM 状态机：

1. PC 原脚本的 `track 1` 在 rec3 入队。因为到 rec4 之间隔着母の手紙的画面停顿（超过 1.5 秒），
   `BgmFlushStale` 把它当成 stale cue 放行，所以序章开头确实有 track1。
2. PC 原脚本在 rec10 的停止命令同样 stale 放行，track1 在 rec11 前停止。
3. PC 原脚本在 rec12 的 `a0=9`（track9）在 rec13 被逐行策略丢弃
   （序章行全部是 `common`，PC 原 cue 不保留）。
4. 旧的序章注入表从 PS2 `op` 脚本对齐，第一条播放注入挂在 **rec110**，
   而没有 rec13 的 track9。

结果：rec11 停掉 track1 后，rec13 开始只剩旧的 PC cue 被丢弃，**第一句「うわっ！」无声**；
rec110 才重新出现 track9。这与用户听感一致。

旧日志（`_analysis/JPVoice_prologue_full_red.log`）可复现：

- rec3 track1（stale pass）
- rec11 停止（stale pass）
- rec13 `bq queued=1 dropped=1`，没有 track9 注入
- rec110 才出现第一条 track9 注入

## 2. PSP 实机证据

PSP 用 PPSSPP 从新游戏开始录了两段：

| 文件 | 时长 | 主要 BGM |
|---|---:|---|
| `runs/psp_prologue_capture/prologue_open.wav` | 75s | track1 10–20s、track9 37–68s（分析窗口会滞后起播点） |
| `runs/psp_prologue_capture/prologue_cont1.wav` | 200s | track9 5–80s、track2 98–134s、track25 137–155s |

画面与时间对应（`step_020.png` / `step_040.png` / `step_080.png`）：

- 约 19s：母の手紙，track1 正在播放；
- 约 35s：`要「す、すみません…」`，已经进入 track9；
- 约 68s：`ねえ、いいじゃないか…`，仍是 track9。

所以 PSP 的实际顺序是：

```text
母の手紙：track1
走廊/第一句「うわっ！」：track9（它是当たり前の日々）
之后：track2（花）→ track2（再次）→ track25（疲れたね）→ …
```

## 3. 修复内容

### 3.1 新增 PSP 实机早期注入表

`_analysis/psp_bgm_prologue_sync.tsv`：

| rec | mode | track | 含义 |
|---:|---:|---:|---|
| 4 | 0 | 1 | 母の手紙开始播放 track1（薔薇ノ木ニ薔薇ノ花咲ク） |
| 11 | 2 | 0 | 走廊开始，停止 track1 |
| 13 | 0 | 9 | 第一句「うわっ！」开始 track9（それは当たり前の日々） |

### 3.2 抑制对应的 PC 原始早期 cue

新增 `_analysis/psp_bgm_prologue_pc_suppress.tsv`，把原 PC 脚本的 4 条早期 cue 标成 `SUPPRESS_PC`：

- `ip 2136`（track1）：避免它在母の手紙前 stale 放行，再被 rec4 注入重播一次；
- `ip 6612`、`ip 7732`（停止）：停止统一由 rec11 注入；
- `ip 8204`（track9）：track9 统一由 rec13 注入。

这样早期序章只由 PSP 对齐表驱动，`BgmFlushStale` 不会先放原曲。实测日志中
这 4 条 `BGMCALL` 都是 `act=1`，stale 时输出 `stale drop`，不再 `stale pass`。

### 3.3 生成器

`_analysis/re/bgm_event_policy.py` 新增：

- `PSP_PROLOGUE_SYNC` / `PSP_PROLOGUE_PC_SUPPRESS`；
- `apply_psp_prologue_sync()`：在 PS2 对齐的序章注入表之后合并 PSP 实机 cue；
- `write_runtime_tables()` 把 PC 抑制行并入 `bgm_runtime_override.tsv`。

重生成后的运行期表：

- `bgm_runtime_inject.tsv`：**350 条**（活动写真 332 + 序章 18）；
  - 序章 18 = PS2/PSP 脚本对齐 15 + PSP 实机早期 3；
  - 225 条活动写真 `mode=0` 行的字段号+1 逻辑不变；
- `bgm_runtime_override.tsv`：**1005 条**（原 1001 + 序章抑制 4）；
- `bgm_runtime_entry.tsv`：345 条不变；
- `bgm_runtime_pc_remap.tsv`：46 条不变；
- 启动日志：`BGMPOLICY ov=1005 remap=46 inj=350 entry=345`。

## 4. 实机验证

测试 run：`_analysis/pc_psp_test/runs/prologuefix_pc_test`。

### 4.1 早期（rec0–25）

日志：`prologue_early.raw.log`。

启动：

```text
BGMPOLICY 1 ov=1005 remap=46 inj=350 entry=345 chapters=16 lines=41696
```

早期 BGM 注入：

```text
BGMINJ 1 ch=1000 rec=0  cmd=135   mode=2 track=0
BGMINJ 1 ch=1000 rec=4  cmd=0     mode=0 track=1
BGMINJ 1 ch=1000 rec=11 cmd=0     mode=2 track=0
BGMINJ 1 ch=1000 rec=13 cmd=0     mode=0 track=9
```

原 PC 原始 cue 已被抑制（`act=1`，stale 为 `stale drop`），所以 rec4 的 track1
不会重复重启；rec13 的原 PC `track9` cue 被逐行策略丢弃，然后由 PSP 注入起播。

rec13 画面截图：`runs/prologuefix_pc_test/rec13.png`，文字正是 `要「うわっ！」`。

rec14、rec15 的日志：

- 没有新的 `BGMINJ`；
- 没有停止/切歌；
- 因此「包括下一句」继续保持 track9，不再无声。

### 4.2 中段（rec25–245）

日志：`prologue_mid2.raw.log`。

```text
BGMINJ rec=110 mode=2 track=0   # 旧 cue 停止
BGMINJ rec=110 mode=0 track=9   # 重新起播 track9
BGMINJ rec=157 mode=2 track=0   # 停止
BGMINJ rec=176 mode=0 track=2   # 花
BGMINJ rec=200 mode=2 track=0
BGMINJ rec=201 mode=0 track=2
BGMINJ rec=222 mode=0 track=25  # 疲れたね
BGMINJ rec=243 mode=2 track=0
```

这与 PSP `timeline_cont1.tsv` 的 track9 → track2 → track25 顺序一致，也与当前
序章注入表一致。`pc_bgm_parse` 解析出的实际播放序列为：

```text
rec0 stop → rec4 track1 → rec11 stop → rec13 track9
→ rec110 track9 → rec157 stop → rec176 track2 → rec200 stop
→ rec201 track2 → rec222 track25 → rec243 stop
```

## 5. 验证脚本

- `_analysis/pc_psp_test/verify_prologuefix.py` → `verify_prologuefix.txt` **RESULT: OK**
  - 3 条 PSP 实机早期 cue；
  - 运行期序章 18 条；
  - BGMHOOK `ov=1005 inj=350`；
  - 原 PC 早期 track1 cue `act=1`；
  - rec4 track1 / rec11 stop / rec13 track9；
  - rec13 画面文字 `「うわっ！」`；
  - rec14–25 无 stop/track9 注入；
  - rec80–245 注入序列；
  - PSP 时间线含 track1/track9/track2/track25。
- `verify_bgmfix.py` → **RESULT: OK**（1001 条旧 override 不变 + 4 条序章抑制；入口/注入/remap 审计仍通过）。
- `verify_injectsync.py` → **RESULT: OK**（225 条活动写真 mode0 的字段+1 逻辑不变；3 条 PSP 序章同步另行核对）。
- `verify_rainfix.py`、`verify_entrycue.py` 仍为 **RESULT: OK**。

## 6. 本次未覆盖 / 仍待续

- 本次 PC 实机验证到 **rec245**；rec245 之后的序章行（track27/track10/track18/stop811 等）
  没有在本轮重新采集，仍沿用既有 PSP/PS2 对齐表。
- PSP 录音 cont1 到 PC 约 rec270，足以确认 track9/track2/track25，但未覆盖 rec245 之后。
- 完整 331 场活动写真 PC 重采仍未完成；那与本序章修复无关。
- 本轮未改 DLL，root `JPVoice.dll` 与 `_jp/out/JPVoice.dll` 仍一致
  （SHA-256 `38DE2D9B19C0A37331375CDCFF53949105AFE7FE26F1E4BB37E9EFBBB4DA58C9`）。

## 7. 文件清单

- 新增源数据：
  - `_analysis/psp_bgm_prologue_sync.tsv`
  - `_analysis/psp_bgm_prologue_pc_suppress.tsv`
- 修改生成器：`_analysis/re/bgm_event_policy.py`
- 重生成运行期表：
  - `_analysis/bgm_runtime_inject.tsv`（350 条）
  - `_analysis/bgm_runtime_override.tsv`（1005 条）
  - `_analysis/BGM事件级策略摘要.md`
- 新增验证：
  - `_analysis/pc_psp_test/verify_prologuefix.py` / `verify_prologuefix.txt`
  - `_analysis/pc_psp_test/scripts/pc_prologue_newgame_test.py`
  - `_analysis/pc_psp_test/scripts/pc_prologue_launch.py`
  - `_analysis/pc_psp_test/scripts/pc_prologue_early_test.py`
  - `_analysis/pc_psp_test/scripts/diagnose_psp_op_bgm.py`
- PSP 实机证据：
  - `_analysis/pc_psp_test/runs/psp_prologue_capture/timeline.tsv`
  - `_analysis/pc_psp_test/runs/psp_prologue_capture/timeline_cont1.tsv`
  - `_analysis/pc_psp_test/runs/psp_prologue_capture/step_020.png` / `step_040.png`
- PC 实机证据：
  - `_analysis/pc_psp_test/runs/prologuefix_pc_test/prologue_early.raw.log`
  - `_analysis/pc_psp_test/runs/prologuefix_pc_test/prologue_mid2.raw.log`
  - `_analysis/pc_psp_test/runs/prologuefix_pc_test/rec13.png`
- 备份：
  - `_analysis/backup_prologue_bgmfix_20261226_100000/`
  - `_analysis/backup_prologue_suppress_20261226_101500/`
