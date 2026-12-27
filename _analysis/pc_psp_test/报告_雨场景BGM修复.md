# 雨（光伸在学中）BGM 修复：自鳴琴 → おもいわずらい

> 日期：2026-12-25 23:xx
> 场景：PC 组7 场景15「雨 光伸在学中」（`0304/631`，PSP 7:15）。
> 用户报告：开头 track9「それは当たり前の日々」正确，后面却响 track23「自鳴琴」；PSP 应是 track24「おもいわずらい」。
> 结论：**已确认并修复**。PC 现在为 track9 → stop → track24 → stop，场景内序列 **9,24**。
> 另：2026-12-26 的开场入口 remap 也覆盖 `0304/74552`（原4→9），因此进入本场景时也不会先响 PC 原曲4。
> 2026-12-26 又发现并修正所有 inject 的同一字段索引问题（脚本 track 是0-based字段号，实际曲目=+1）；
> `0304/631` 的原始字段23对应实际 track24，已由全量修正覆盖，见 `报告_注入表全量字段索引修正.md`。

## 1. 确认 PSP 到底是哪首

PSP 录音分析（`runs/all_psp_test/analysis/7_15_summary.json` + `7_15_timeline.tsv`）实测：

| PSP 检测 run | 时间 | 窗口数 | 平均分 |
|---|---:|---:|---:|
| 9 | 1.0–15.0s | 14 | 0.706 |
| 24 | 49.0–336.0s | 205 | 0.747 |
| 29 | 337.0–338.0s | 2 | 0.616 |
| 1 | 21.0s | 1 | 0.637 |
| 29 | 48.0s | 1 | 0.554 |

- `psp_bgm_map.tsv`：**track24 = おもいわずらい**，**track23 = 自鳴琴**。
- PSP 主段 49–336s 的每 5 秒窗口由 track24 主导（例如 50s: 0.779/24；60s: 0.653/24；
  300s: 0.644/24；330s: 0.962/24）；track23 在这段不是可信 run。
- 因此用户听感正确：PSP 应播 track24，不是 track23。

### 1.1 关于 PSP 尾部的 track29

PSP 7:15 录音在 337.0–338.0s 还有 2 个可信窗口的 track29。结合：

- 7:16「雨 光伸退学後」结束段（331s 后）同样出现 track29 候选，但只有 1 个/无 margin 窗口；
- 该段在雨场景最后一句 BGM 之后、录音停止之前，且只有约 2 秒；
- 7:16 的 PC 脚本同样没有 track29。

判断这是**场景结束回到活动写真列表后的列表 BGM/转场尾音**，不属于雨场景正片的 BGM 序列。
因此本次不把 track29 注入游戏场景；场景内目标序列是 **9 → 24**。
（全量报告里的 `psp_play_seq 9,24,29` 仍包含这个尾音；它不改变本次修复结论。）

## 2. 原因

`_analysis/bgm_runtime_inject.tsv` 的 `0304/631` 行仍使用 PS2 脚本推导的 **track 23**：

```text
0304  631  7109  0  23  INJECT_PS  common  common  event_align  events=g07_s015,g07_s016
```

- 这是中段注入，不是入口同步；上一次入口同步修复只覆盖了 `rec=590` 的入口（9），没有改这条中间 cue。
- PS2 与 PSP 在这里选了不同曲目：PS2 脚本 track23，PSP 实机 track24。
- 历史摘要/手工记录里曾写“PSP 实测 rec631 为 track23（自鳴琴）”，这是**错误的旧记录**；全量最终 PSP 报告其实已经识别为 track24。
  本次同时把摘要和更新脚本里的旧文字改成 track24。

## 3. 修复

1. 在 `_analysis/psp_bgm_inject_sync.tsv` 增加一条实测覆盖：

```text
0304  631  7109  0  24  PSP audio: rain scene/7:15 uses track 24 (おもいわずらい), not PS2-script track 23
```

2. 运行 `_analysis/re/bgm_event_policy.py` 重生成运行期表：
   - `_analysis/bgm_runtime_inject.tsv` 的 `0304/631/7109` 现在 `track=24`。
   - 生成器重启日志为 `inj=347`；DLL 不需要重新编译，它启动时读取新的 inject 表。
3. 更新 `_analysis/BGM事件级策略摘要.md`（生成部分和手工附录）、`_analysis/_update_summary_rain.py`
   中的 rain 记录为 track24「おもいわずらい」。

## 4. 实机测试

- 测试 run：`rainfix_pc_test`，会话 `20261225_230746`，`--groups 7 --scenes 15`。
- 游戏 PID 15236，加载的 DLL 仍是 22:12 构建版本（`remap=1`, `inj=347`）。
- 实际日志 `runs/rainfix_pc_test/7_15.raw.log`：

| rec | 事件 |
|---:|---|
| 590 | `BGMENTRY want=9`（入口 9，正确） |
| 603 | `BGMINJ mode=2 track=0` 停止 |
| 631 | `BGMINJ mode=0 track=24` ← 已从 23 改为 24 |
| 942 | `BGMINJ mode=2 track=0` 停止 |

- 实际播放序列：**9,24**（`pc_bgm_parse.py`）。
- 在 rec631 之后、rec942 之前，用 `_analysis/read_bgmfield.py` 读运行中的游戏：
  `CGame+0x6DB4=23`，即 **track24**（`reports/rainfix_bgmfield_evidence.txt`）。
- 校验脚本：`_analysis/pc_psp_test/verify_rainfix.py` → `verify_rainfix.txt` **RESULT: OK**：
  - PSP 有 track24 主 run（n=205, avg=0.747）；
  - PSP 没有可信 track23 run；
  - track24 标题 = おもいわずらい，track23 = 自鳴琴；
  - PC 事件为 590:9、603:0、631:24、942:0，play 序列 9,24；
  - 源表/运行期表 0304/631 = 24；
  - 现场 CGame 字段证据 track=24。

## 5. 未解决 / 相关

- **雨 光伸退学後（7:16）**：PSP 也是 9→24，但 PC 分支不显示 rec603（stop）与 rec631（track24），
  所以 PC 目前仍是 9（缺 stop 和 24）。这不是 23→24 的曲目号错误，而是该分支的 stop/中间 cue 对齐问题；
  若用户需要，下一步可把 7:16 的 stop/24 重新对齐到它实际显示的 rec（该场景在 rec688 附近有同一句台词）。
- **PSP 尾部 track29**：如上，判断是场景结束后的列表 BGM/转场尾音，未注入；如果实际试听确认它是正片内容，
  需要另做 PSP 场景结束点裁剪/尾部判断。
- 全量 331 场重采仍未完成；本场景已单独实机验证通过。

## 6. 文件

- 源覆盖表：`_analysis/psp_bgm_inject_sync.tsv`
- 运行期表：`_analysis/bgm_runtime_inject.tsv`
- 生成器：`_analysis/re/bgm_event_policy.py`
- 实机日志：`_analysis/pc_psp_test/runs/rainfix_pc_test/7_15.raw.log`
- 现场字段证据：`_analysis/pc_psp_test/reports/rainfix_bgmfield_evidence.txt`
- 校验：`_analysis/pc_psp_test/verify_rainfix.txt`
- 摘要更新脚本：`_analysis/_update_summary_rain.py`
