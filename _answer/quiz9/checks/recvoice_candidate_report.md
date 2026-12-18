# quiz9 → JPVoice.recvoice 候选（已按你确认的规则处理）

状态：**已采用并安装**。已覆盖游戏根目录的 `JPVoice.recvoice`；原文件备份为 `JPVoice.recvoice.bak-20261217-quiz9policy`。3 个缺失语音条目已追加进 `cdvaw/pz.vpk` / `pz.vtb` 并重排（原包备份 `*.bak-20261217-quiz9policy` 与 `*.bak-presort`），`add_pz_entries.py --dry` 目前缺 0。`JPVoice.map` / `JPVoice.recs` 未动。

规则：混合(有填有空)→用已填的 vid；rec冲突→`-`(不放音)；X共享→`-`(不放音)；全空→`-`；quiz9 未覆盖的旧 recvoice 条目保留原值。

- 当前 quiz9 可填的 `(章, rec)`：**15149** 个。按 0105(3) 更新后的数据，你确认的三类实际为：**rec 冲突 17 个**（其中 1 个同时是 X 共享）、**混合 111 个**（其中 3 个同时是 X 共享）、**X 共享 4 个**；另有全空 6,461、唯一 8,560。
- 候选分类（按你的规则先处理 X 共享，再处理剩余项）：X 共享 4 → `-`；其余 rec 冲突 16 → `-`；其余混合 108 → 已填 vid；全空 6,461 → `-`；唯一 8,560 → 已填 vid。
- 相对当前 recvoice 的变化：**240 条**
  - X共享 → `-`：3 条
  - rec冲突 → `-`：16 条
  - 全空 → `-`：58 条
  - 唯一 / 新增 key：1 条
  - 唯一 / 改换 vid：163 条
- 候选总行数：19045（当前 19044）；新增 key 1，删除 key 0
- 候选里有 **3 个语音 ID 原先不在 pz.vpk**：`ma160095`、`ma160146`、`mt070131`；已追加进 pz 包并重排，当前缺 0。
- `recvoice_candidate_diff.tsv` 是逐条差异（含章、rec、规则类别、旧值/新值、quiz9 场景和行号）。

未处理/未覆盖的输入：22 个 quiz9 行没有 PC `rec`；3,896 个当前 recvoice key 不在 quiz9 可填集合里（保留原值）。
