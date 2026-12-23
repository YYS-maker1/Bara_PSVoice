# PC × PS2/PSP BGM 事件级策略（初版）

生成脚本：`_analysis/re/bgm_event_policy.py`；主表：`_analysis/event_bgm_policy.tsv`；冲突：`_analysis/event_bgm_conflicts.tsv`。

事件真值来自 `_answer/scene_match.tsv`；事件内台词来自 `_analysis/quiz9_all_obs/lines.tsv`；旧条号来自 `JPVoice.recs`。运行时只需要 `(章, IP/msg)`，不需要活动写真 event ID。

## 总数（16 个正章，事件范围内）

| 类型 | 总数 | common | PC-only | mixed/冲突 | unresolved |
|---|---:|---:|---:|---:|---:|
| PC BGM cue | 1001 | 737 | 247 | 5 | 12 |
| PS BGM cue | 779 | 742 | 20 | 6 | 11 |

说明：`event_bgm_events.tsv` 里的每事件计数是**候选归属**计数；同一 cue 若候选事件有多个，会在每个候选事件里各计一次，不要把它当成唯一 cue 总数。

动作定义：PC 点的 `common` 为 `SUPPRESS_PC`（该事件改用 PS 时间线），`pc_only` 为 `PASS_PC`；PS 点的 `common` 为 `INJECT_PS`，`pc_only` 为 `SKIP_PS_PC_ONLY`。`mixed` 是同一记录/指令点同时属于 common 与 PC-only 事件，需要运行时用路径状态或剧情 flag 消歧，不能仅凭这条台词决定。

## 事件范围外

- PC BGM cue：23 条（`op`/`ROSE_backscript`/`syuki` 或 PS-only 脚本；主表中标 `PASS_PC` / `SKIP_PS_ONLY` / `NO_EVENT_OP`）。
- PS BGM cue：157 条（`op`/`ROSE_backscript`/`syuki` 或 PS-only 脚本；主表中标 `PASS_PC` / `SKIP_PS_ONLY` / `NO_EVENT_OP`）。

## 新曲（20～30）

- 事件范围内 PS 新曲 cue：83 条
  - common：74
  - pc_only：8
  - mixed：1
  - unresolved：0

## 冲突事件对

- `g10_s022 + g10_s021`：8 个 cue
- `g06_s003 + g06_s021`：3 个 cue

## 已验证：两个「雨」变体

- PC IP 298208：common，SUPPRESS_PC，候选 `g07_s015,g07_s016`
- PC IP 323632：common，SUPPRESS_PC，候选 `g07_s015,g07_s016`

## 脚本差较大的 common 事件：お願い（水×火／火×水）

- `g07_s018` お願い：PC cue 4 条 / 全部 4；PS cue 4 条 / 全部 4；PC fallback 0，PS fallback 0，PS 新曲 0 条。
- `g07_s019` お願い：PC cue 4 条 / 全部 4；PS cue 4 条 / 全部 4；PC fallback 0，PS fallback 0，PS 新曲 0 条。

PC 比 PS 多出来的床戏段也按事件政策处理：事件仍是 common，该事件内的 PC cue 一律 `SUPPRESS_PC`，PS cue 一律 `INJECT_PS`；即使 PC 的脚本更长，也不会因为多出来的台词/段落在本地改回 PC。

## 当前限制

- 初版只做 cue 级动作；事件入口的 BGM 状态同步（`ENTRY_SYNC`）还没写入；下一步需要把每个事件第一句的 PC/PS 目标曲目补上。

- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。

- `op`、`ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，已放入 `event_bgm_out_of_scope.tsv`。

