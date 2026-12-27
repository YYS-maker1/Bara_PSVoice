# -*- coding: utf-8 -*-
"""Generate a readable Markdown report for chapter 0102 from the TSV reports."""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C

BASE = os.path.dirname(__file__)
REP = os.path.join(BASE, "reports")
OUT = os.path.join(BASE, "报告_0102.md")

manifest = {}
for r in csv.DictReader(open(os.path.join(BASE, "psp_manifest.tsv"), encoding="utf-8"), delimiter="\t"):
    if r["group_id"] == "6":
        manifest[int(r["scene_idx"])] = r


def title_of(sc):
    r = manifest.get(sc)
    if not r:
        return ""
    return r.get("title_full") or r.get("title") or ""


bgm = list(csv.DictReader(open(os.path.join(REP, "bgm_detail_0102_pc_test.tsv"), encoding="utf-8"), delimiter="\t"))
voice = list(csv.DictReader(open(os.path.join(REP, "voice_summary_0102_pc_test.tsv"), encoding="utf-8"), delimiter="\t"))
voice.sort(key=lambda r: int(r["scene_idx"]))

lines = []
lines.append("# PC/PSP 0102 活动写真 BGM/语音对比报告")
lines.append("")
lines.append("生成时间：%s" % time.strftime("%Y-%m-%d %H:%M:%S"))
lines.append("")
lines.append("## 范围")
lines.append("")
lines.append("- PC 组 6「要＆幹彦」41 场，其中 28 场在 PSP 有对应；13 场 PC-only 不做 PSP 比较。")
lines.append("- BGM：PC 为当前补丁（newbgm=1）实际运行日志；PSP 为 PPSSPP 实机录音，按 PC 单 loop BGM 模板识别。")
lines.append("- 语音：PC 实际 `AV-PLAY` 的 voice id 顺序与 quiz9 最终答案的 `ps_vid` 顺序对比。")
lines.append("- 不测试 PS2。")
lines.append("")
lines.append("## 总览")
lines.append("")
n_bgm = len(bgm)
ok = sum(1 for r in bgm if r["status"] == "ok")
em = sum(1 for r in bgm if r["status"] == "entry_mismatch")
sm = sum(1 for r in bgm if r["status"] == "seq_mismatch")
unk = sum(1 for r in bgm if r["status"] == "unknown_psp")
orig_ok = sum(1 for r in bgm if r["orig_seq_ok"] == "True")
comparable = [r for r in voice if r.get("seq_status") != "no_quiz9"]
noquiz = [r for r in voice if r.get("seq_status") == "no_quiz9"]
seq_equal = sum(1 for r in comparable if r["seq_equal"] == "1")
diff_n = len(comparable) - seq_equal
exp_total = sum(int(r["expected_voiced"]) for r in voice)
act_total = sum(int(r["act_seq_n"]) for r in voice)
lines.append("- **BGM（28 场 PS 对应）**：`ok` %d，`entry_mismatch` %d，`seq_mismatch` %d，`unknown_psp` %d。"
             % (ok, em, sm, unk))
lines.append("  - 参考诊断：若忽略补丁的 PS2 同步覆盖、直接使用 PC 原脚本 `BGMCALL` 曲目序列，与 PSP 音轨序列一致的场次为 **%d/%d**。"
             % (orig_ok, n_bgm))
lines.append("- **语音（%d 场，其中 %d 场 quiz9 可对比；%d 场 quiz9 无对应行）**：期望有音 %d 条，实际 `AV-PLAY` %d 条；按 voice id 顺序 **%d/%d 场完全一致**。"
             % (len(voice), len(comparable), len(noquiz), exp_total, act_total, seq_equal, len(comparable)))
lines.append("- PSP 音频分析：5 秒 chroma 窗口，score≥0.55 且 margin≥0.04 记为 confident；仅用于曲目类型识别，不把停止/静音作为独立可判定项。")
lines.append("")
lines.append("## BGM 明细（28 场）")
lines.append("")
lines.append("| PC场 | PC标题 | PC当前实际(rec:track, 0=stop) | PC原脚本BGMCALL曲目 | PSP实机 track@相对秒 | 判定 |")
lines.append("|---:|---|---|---|---|---|")
for r in sorted(bgm, key=lambda x: int(x["scene"])):
    orig = r.get("pc_orig_play_seq", "")
    lines.append("| %s | %s | %s | %s | %s | %s |" % (
        r["scene"], title_of(int(r["scene"])), r["pc_full"], orig,
        r["psp_runs"], r["status"]))
lines.append("")
lines.append("说明：")
lines.append("- `PC当前实际` 是补丁运行后的实际状态序列（`BGMENTRY`/`BGMINJ`/policy 队列）。`0` 表示停止。")
lines.append("- `PC原脚本BGMCALL曲目` 是把日志里的 `BGMCALL a0` 当作 newbgm=0 时的原始曲目序列（去掉 stop、连续重复合并）；仅作诊断，不等同于已验证的原版播放。")
lines.append("- PSP 序列只列 confident 音轨；`6:11` 无声/弱音且未识别出 confident 曲目，记为 `unknown_psp`。")
lines.append("")
lines.append("## 语音差异场（%d 场）" % diff_n)
lines.append("")
lines.append("| PC场 | 标题 | 期望条数 | 实际条数 | 期望/实际差异（E=期望，A=实际） |")
lines.append("|---:|---|---:|---:|---|")
for r in voice:
    if r["seq_equal"] == "1" or r.get("seq_status") == "no_quiz9":
        continue
    ops = r.get("seq_ops", "").replace("||", "; ")
    lines.append("| %s | %s | %s | %s | %s |" % (
        r["scene_idx"], title_of(int(r["scene_idx"])),
        r["exp_seq_n"], r["act_seq_n"], ops))
lines.append("")
lines.append("其余 %d 场（可对比场）的语音 ID 顺序与 quiz9 完全一致。" % seq_equal)
if noquiz:
    lines.append("")
    lines.append("quiz9 无对应行、无法判定语音的场景：%s。" %
                 "、".join(str(r["scene_idx"]) for r in noquiz))
lines.append("")
lines.append("## 主要发现与原因")
lines.append("")
lines.append("1. **BGM 入口同步大面积不符**：28 场 PS 对应场中，当前补丁只有 6:3 的入口和序列完全一致；24 场入口曲目不同，2 场入口相同但后续序列不同，1 场未识别。")
lines.append("2. **PC 原脚本 cue 更接近 PSP**：忽略 stop 后，PC 原 `BGMCALL` 曲目序列有 17/28 场与 PSP 一致（含 6:4/6:5/6:8/6:10/6:16/6:17/6:32/6:38 等）。")
lines.append("   - 典型：6:2 PC 原 cue 9，PSP 9，但补丁 entry sync 改为 25；6:4 PC 原 cue 9→10，PSP 9→10，补丁改成 25→9；6:5 PC 原 cue 10，PSP 10，补丁改成 25。")
lines.append("   - 这说明当前 `bgm_runtime_entry.tsv` 的 PS2 脚本入口同步在活动写真场景上经常覆盖掉正确的 PC 原曲；后续应优先按 PSP 实机校正活动写真的入口/事件表。")
lines.append("3. **PSP 与 PC 原曲仍不同的场次**：6:1（PSP 26；PC 原 9→10）、6:6（PSP 18→27）、6:9（PSP 9→22→10→3→23→25）、6:11（PSP 未识别）、6:12（PSP 24；PC 原 10）、6:18（PSP 22；PC 原 9）、6:34（PSP 23；PC 原 10）、6:36/6:37（PSP 27/3；PC 原 10）、6:39（PSP 9→1→11；PC 原 9→11）、6:40（PSP 1→10→1→18→11→18；PC 原 10→18→11→18）。这些需要逐场查 PSP 脚本/事件，不能只改入口表。")
lines.append("4. **语音短行漏播**：`「？」「！！」「……？」` 等极短行没有 REC2 / 没有 `AV-PLAY`。6:1 rec5/rec68、6:9 rec415、6:12 rec645/rec667、6:18 rec750、6:20 rec2345、6:32 等均有缺失。")
lines.append("5. **跨场景重复文本错配**：6:17 前三行被匹配到 rec209/211/435，实际播 kn030062/11030001/kn030113，期望 kn030192/11030005/kn030193；6:38、6:40 也有类似 replace。")
lines.append("6. **quiz9 空白却播放补丁音**：6:15 的 rec676/679/689 实际播 kn030184/185/186，而 quiz9 对应 `ps_vid` 为空；需要确认 quiz9 是否缺这 3 条还是补丁多播。")
lines.append("")
lines.append("## 文件")
lines.append("")
lines.append("- BGM 明细：`_analysis/pc_psp_test/reports/bgm_detail_0102_pc_test.tsv`")
lines.append("- BGM 汇总：`_analysis/pc_psp_test/reports/bgm_summary_0102_pc_test.tsv`")
lines.append("- 语音明细：`_analysis/pc_psp_test/reports/voice_detail_0102_pc_test.tsv`")
lines.append("- 语音汇总：`_analysis/pc_psp_test/reports/voice_summary_0102_pc_test.tsv`")
lines.append("- PSP 序列：`_analysis/pc_psp_test/runs/0102_psp_test/analysis/psp_bgm_sequences.tsv`")
lines.append("- PSP 录音/元数据：`_analysis/pc_psp_test/runs/0102_psp_test/` 与 `audio/`")
lines.append("- PC 原始日志切片：`_analysis/pc_psp_test/runs/0102_pc_test/`")
lines.append("- 交接文档：`_analysis/PC_PSP全部场景测试_交接.md`")
lines.append("")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", OUT)
