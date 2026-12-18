# quiz9 答案 → 游戏 recvoice：19 个 rec 冲突 / 111 个混合项 / 4 个 X 共享 rec

本报告基于当前 quiz9 预填（标准答案）。**没有改动任何预填、答案、JPVoice.recs/recvoice/map。**

口径：同一 `(章, PC rec)` 在整个游戏运行中只有一份 `recvoice`，所以同一个 rec 只能对应一个语音 ID；空白对应 `-`（明确不播）。

- **rec 冲突**：同一 rec 的不同活动写真里出现 **多个语音 ID**，共 **19 个 rec**。这些不能静态共存；每个 rec 需要选一个 vid。
- **混合项**：同一 rec 有明确语音答案、但也有场景留空（同一 vid 出现多种处理），共 **111 个 rec**（不含上面的冲突 rec）。需要决定「有填优先」还是「留空优先」。
- **X 共享 rec**：同时出现在 `X陵辱X使用` 场景和其他场景、且其他场景有语音答案的 rec，共 **4 个**。只按 rec 写映射无法做到“X 场景不播、其他场景播”；需要选一边，或另做场景级 runtime key。

## 文件
- `rec_mapping_conflicts_19.tsv`：19 个冲突 rec；`chosen_vid` 留空可填。
- `rec_mapping_mixed_111.tsv`：111 个混合 rec；`chosen_policy_or_vid` 留空。
- `rec_mapping_x_shared_4.tsv`：4 个 X 共享 rec。
- `rec_mapping_issue_details.tsv`：所有受影响的 quiz9 行逐条明细。

## 建议
- 19 个冲突：每个 rec 选一个 vid；如果暂时不想动，也可以选当前 `current_recvoice` 的值。
- 111 个混合：非 X 项通常可以按「有填优先」处理；但若你当时是刻意留空，请按场景判断。
- 4 个 X 共享：rec 级只能二选一；要两边都满足，需要 DLL 运行时知道当前活动写真（目前没有这个 key）。

你可以在对应 TSV 的最后一列填 `chosen_vid` / `chosen_policy`，或直接告诉我选择；我再生成新的 recvoice 候选。
