# PC 活动写真 BGM 入口同步修复（PSP 实测对齐）

> 日期：2026-12-25
> 范围：331 个 PC/PSP 对应活动写真场景的 **入口 BGM**；不改 PSP 音频基准，不改语音。
> 结论：**可确认的 330 场入口已全部对齐 PSP 实测入口曲**；6:11 的 PSP 录音没有可确认的音轨，保留原状。
> 影响数据：`psp_bgm_entry_sync.tsv` 255 条、`psp_bgm_inject_sync.tsv` 1 条（入口修复当时）、`psp_bgm_pc_remap.tsv` 1 条。
>
> **2026-12-25 23:xx 后续**：`psp_bgm_inject_sync.tsv` 又增加了 `0304/631 23→24`（雨 7:15 中段 BGM），
> 见 `报告_雨场景BGM修复.md`。本报告的入口修复结论不变。
>
> **2026-12-26 08:xx 后续**：新增 `psp_bgm_entry_cue_remap.tsv`（45 条）解决开场首句前原曲泄露；
> 运行期 `bgm_runtime_pc_remap.tsv` 现为 46 条（含本报告的 0102/279504）。见
> `报告_开场原曲泄露修复.md`。
>
> **2026-12-26 注入表字段索引修正**：`bgm_runtime_inject.tsv` 的 225 条 mode0 注入 track 全部按
> “脚本字段号+1”转成实际曲目（涉及活动写真与序章）；本报告的入口表不受影响。见
> `报告_注入表全量字段索引修正.md` 与 `verify_injectsync.txt`。

## 1. 问题

修复前，331 场中只有 66 场入口正确（本报告把 patch 实际入口与 PSP 录音首条可信音轨对比）：

- baseline `报告_全量.md`：`ok` 17、`entry_mismatch` 264、`seq_mismatch` 49、`unknown_psp` 1。
- 根因不是 DLL 加载失败，而是入口表的值来自 PS2 脚本推导，和 PSP 实机在活动写真场景实际播放的入口曲不同。
  - 例：group15 全部被写成 track 7/0/5，PSP 实际为 track 6/9。
  - 共享入口行对应多个分支时，两个分支需要不同入口曲（0102/2017、0307/0、0307/362）。
  - 同一入口行上的 PS cue 注入可能覆盖入口同步（0507/1177）。

## 2. 修复内容

1. **新增 PSP 实测入口覆盖表** `_analysis/psp_bgm_entry_sync.tsv`
   - 从 `bgm_detail_all_groups.tsv`（已完成的全量 PSP 实测对比）和 `bgm_runtime_entry.tsv` 推导，共 255 行。
   - 252 行 `SYNC_PS`：`desired_track` 直接采用该入口组对应场景的 PSP 首条可信入口曲。
     - 其中 213 行确实改变了原 desired；39 行原本已正确。
   - 3 行 `SKIP_PC_ENTRY`：共享入口行的两个分支 PSP 入口不同，不能让一个固定 track 覆盖两个分支；
     交回 PC 原 cue。
     - `0102/2017`（6:32=10，6:37=27）
     - `0307/0`（10:7=4，10:16=9）
     - `0307/362`（10:8=4，10:15=9）
   - 未覆盖：
     - `6:11`：PSP 无可确认的入口音轨（`unknown_psp`），不能凭空填值。
     - `0102/161`：CONFLICT 行同时覆盖 PC-only 6:21，PSP 数据只说明 6:3，为避免误伤保留原状；6:3 当前入口 9 与 PSP 一致。
2. **扩展生成器** `_analysis/re/bgm_event_policy.py`
   - 新增 `apply_psp_entry_overrides()`，在 `event_bgm_entry_runtime.tsv` 之后应用；
     写入 `event_bgm_entry.tsv` 与 `bgm_runtime_entry.tsv`。
   - 新增 `apply_psp_inject_overrides()`：PS cue 注入覆盖。
     - `0507/1177` 的注入 track 5→6，保证 15:19 入口不被同 rec 注入改回 5。
   - 新增 `write_pc_remap_table()`：写 `bgm_runtime_pc_remap.tsv`。
3. **DLL：PC BGM 命令 remap**
   - 新增可选表 `bgm_runtime_pc_remap.tsv`（INI 键 `bgm_pcremap` 可改路径）。
   - 在 `JV_OnBgmCmd` 入队前按 `(chapter, pc_ip)` 改 argv[0]；日志 `BGMCALL` 增加 `remap=N`。
   - 当前 1 行：`0102 / ip=279504 / 10→27`。
   - 该 IP 同时出现在 6:36、6:37；两场 PSP 入口都是 27，所以都修正。
     - 6:37 与 6:32 共享 0102/2017：6:32 走未 remap 的 ip=253104，保留 10；6:37 走 ip=279504，得到 27。
4. **解析器** `_analysis/pc_psp_test/pc_bgm_parse.py`
   - `BGMCALL` 的 `remap=N` 用于“当前实际 BGM 状态”；原始 cue 诊断仍用原始 `a0`，因此 `pc_orig_play_seq` 不变。
5. **构建**
   - `_jp/jpvoice.c` 新增 remap 表加载/查找；`_jp/_build_jpvoice_only.cmd` 编译成功。
   - root `JPVoice.dll` 与 `_jp/out/JPVoice.dll` 一致，SHA-256：
     `38DE2D9B19C0A37331375CDCFF53949105AFE7FE26F1E4BB37E9EFBBB4DA58C9`。
   - 启动日志实测：`BGMPOLICY ov=1001 remap=1 inj=347 entry=345 chapters=16 lines=41696`。

## 3. 数据级校验（全部 331 场）

- `psp_bgm_entry_sync.tsv`：255 行，252 `SYNC_PS` + 3 `SKIP_PC_ENTRY`。
- 对 330 个 PSP 有可确认入口的场景，逐场核对运行时入口行：目标 track 均等于 PSP 实测入口。
- 6:11 是唯一 `unknown_psp`；其余 330 场不再有入口目标缺失。
- 6:3（0102/161 CONFLICT）入口 9 与 PSP 9 一致。
- 运行期表：`bgm_runtime_entry.tsv` 345 行；`SKIP_PC_ENTRY` 3 行；`bgm_runtime_inject.tsv` 1 行 track 6；
  `bgm_runtime_pc_remap.tsv` 1 行。

## 4. 实机验证（11 场，覆盖全部修复机制）

实际运行新 DLL 后的 PC 日志；`pc_entry` 为补丁实际首个 BGM 状态，`psp_entry` 为 PSP 实测入口。
`pc_play`/`psp_play` 为忽略 stop 后的整场曲目序列，入口修复不保证中段序列也一致。

| 场景 | 标题 | 修复前 pc_entry | 修复后 pc_entry | psp_entry | 修复后 pc_play | psp_play | 机制 |
|---|---|---:|---:|---:|---|---|---|
| 1:1 | 嫌悪感壱 | 0 | 9 | 9 | 9,10 | 9,10 | 普通 uniform 入口 |
| 1:2 | 猫 | 9 | 4 | 4 | 4 | 4 | 带 PS cue 的 uniform 入口（0103/66） |
| 6:10 | 誠司のこと | 25 | 10 | 10 | 10,9,8 | 10,9 | PSP 晚起（首个可信窗口 7s） |
| 6:32 | 純愛分岐後 | 25 | 10 | 10 | 10 | 10,11 | 共享入口 0102/2017 SKIP，PC cue 10 |
| 6:36 | どうして 水川先生以外 | 25 | 27 | 27 | 27 | 27,3 | 共享入口 SKIP + ip279504 remap 10→27 |
| 6:37 | どうして 水川先生 | 25 | 27 | 27 | 27 | 27 | 共享入口 SKIP + ip279504 remap 10→27 |
| 10:7 | 苦手な先輩 | 0 | 4 | 4 | 4 | 4 | 共享入口 0307/0 SKIP，PC cue 4 |
| 10:8 | 苦手な先輩 | 8 | 4 | 4 | 4 | 4 | 共享入口 0307/362 SKIP，PC cue 4 |
| 10:15 | 憧れの先輩 | 8 | 9 | 9 | 9,6,3 | 9,7,4 | 共享入口 0307/362 SKIP，PC cue 9 |
| 10:16 | 憧れの先輩 | 0 | 9 | 9 | 9,3 | 9,4 | 共享入口 0307/0 SKIP，PC cue 9 |
| 15:19 | エンディング 要誰かと、他 | 5 | 6 | 6 | 6,7,16 | 6,8,17 | uniform 入口 6 + 0507/1177 注入 5→6 |

说明：

- 11 场的入口全部命中 PSP 实测入口；上表覆盖普通 uniform、带 PS cue、晚起、3 个共享入口冲突、PC remap、注入覆盖。
- 1:1、1:2、6:37、10:7、10:8 的整场序列也一致；其余场的**中段** BGM 序列差异仍在（例 6:36 的 3、6:32 的 11、15:19 的 8/17），属于后续序列对齐任务，不是入口同步未生效。
- 11 场原始日志归档在 `_analysis/pc_psp_test/reports/targeted_bgm_entry_fix_logs/`；
  汇总表 `_analysis/pc_psp_test/reports/bgm_entry_fix_actual_verification.tsv`。
- 此外，完整 331 场重采需要数小时，本次未跑完；只完成了上述 11 场实机验证 + 全部 331 场的表级核对。
  后续可从 `state/pc_checkpoint_bgmfix_pc_test.json` 续跑；该 checkpoint 已 seeded 151 个 PC-only 场。

## 5. 未解决 / 仍需注意

- **6:11**：PSP 录音无 2 个以上可信 5s 窗口；可能为弱音/短音/静音，无法确认入口。保持原值（当前 track 25）。
- **中段序列**：本修复只对齐入口。baseline 的 `seq_mismatch` 主要来自 PSP 与 PC 的中段 cue 差异；
  例如 `10:15` 的 PC 注入为 6/3，PSP 为 7/4。
- **PC-only 151 场**：本次未重新采集；入口/注入/remap 覆盖表只针对 PSP 对应行，PC-only 行及其他表未改。
- **重复 REC2 文本**：入口查询键仍是 `(chapter, rec)`；实际入口可能因补丁文本匹配到重复 rec 而行号变化。
  已验证的 6:36/6:37 两种入口 rec 都能得到 27，但其他场景仍受既有文本匹配规则约束。
- **晚起场景**：34 场 PSP 首个可信窗口在 5s 之后；本次用该首条可信音轨作为入口值（如 6:10）。这符合“可确认的 PSP 入口”口径，但不等同于 0s 处可能存在但置信度不足的弱音。
- **全量报告**：`_analysis/pc_psp_test/报告_全量.md` 的 BGM 表是修复前 baseline；本次修复的验证见本文件。
  全量 331 场重采后再刷新主报告。

## 6. 复现命令

```powershell
$py='C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
# 1) 重新推导入口覆盖（输入为 bgm_detail_all_groups.tsv + bgm_runtime_entry.tsv）
& $py _analysis\pc_psp_test\scripts\derive_psp_entry_sync.py
# 2) 重生成入口/注入/remap 运行期表
& $py _analysis\re\bgm_event_policy.py
# 3) 重新构建 DLL，再把 _jp\out\JPVoice.dll 复制到根目录
cmd /c "cd /d D:\Cyc Rose\Bara_re\_jp && _build_jpvoice_only.cmd"
Copy-Item _jp\out\JPVoice.dll .\JPVoice.dll -Force
# 4) 重采 PC（从 checkpoint 续跑；或先把要重测的 key 从 checkpoint 删掉）
& $py _analysis\pc_psp_test\pc_runner.py --run bgmfix_pc_test --groups 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
# 5) 全 331 场对比/报告（完成后）
& $py _analysis\pc_psp_test\run_bgm_compare.py --pc-run bgmfix_pc_test --psp-run all_psp_test
```

> 注意：`bgm_event_policy.py` 会覆盖 `BGM事件级策略摘要.md` 的生成部分，并丢掉历史上手工追加的附录；
> 重生成后需从备份恢复附录（或把附录并入脚本）。

## 7. 文件清单

- 新增源数据：`_analysis/psp_bgm_entry_sync.tsv`、`_analysis/psp_bgm_inject_sync.tsv`、`_analysis/psp_bgm_pc_remap.tsv`
- 修改：`_analysis/re/bgm_event_policy.py`、`_jp/jpvoice.c`、`_analysis/pc_psp_test/pc_bgm_parse.py`
- 新增运行期表：`_analysis/bgm_runtime_pc_remap.tsv`
- 修改运行期表：`_analysis/bgm_runtime_entry.tsv`、`_analysis/bgm_runtime_inject.tsv`
- 新增验证脚本：`_analysis/pc_psp_test/scripts/derive_psp_entry_sync.py`、
  `_analysis/pc_psp_test/scripts/summarize_targeted_bgmfix.py`、
  `_analysis/pc_psp_test/scripts/expected_entry_check.py`、
  `_analysis/pc_psp_test/run_bgm_compare.py`、`_analysis/pc_psp_test/verify_bgmfix.py`
- 校验结果：`_analysis/pc_psp_test/verify_bgmfix.txt`（RESULT: OK，范围=表级审计 + 11 场实机；全量331重采待续跑）
- 验证数据：`_analysis/pc_psp_test/reports/bgm_entry_fix_actual_verification.tsv`、
  `_analysis/pc_psp_test/reports/targeted_bgm_entry_fix_logs/`
- 修复前备份：`_analysis/backup_bgm_entry_sync_20261225_221107/`
  （运行期表、DLL、生成器、报告、checkpoint；基线报告另存为
  `_analysis/pc_psp_test/报告_全量_before_entryfix.md`）。
