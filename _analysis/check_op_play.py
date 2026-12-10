# -*- coding: utf-8 -*-
"""check_op_play.py — 离线验证序章（伪章 1000）落地后的播放结果。

把 op.spt 的 824 个单元按"引擎会 compose 的样子"（先说话人名字，再台词正文）喂给
sim_recplay 里那套 RecProbe 复刻，和 JPVoice.recvoice 对照：
   · 问卷填了语音的行  → 应该播，且 ID 要对
   · PC 原生就有语音的行 → 不该补音（recvoice 里是 "-"）
   · 问卷留空的行      → 不播
"""
import io
import sys

sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")

import quiz_build as qb
import quiz5_build as q5
import sim_recplay as sr

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
qb.spt_records = q5.spt_records_relaxed
names = qb.ps_speakers(qb.ps_records())
units = q5.chapter_units("op", names)

full, text = sr.load_recs(ROOT + r"\JPVoice.recs")
voice = sr.load_voice(ROOT + r"\JPVoice.recvoice")
win = sr.win_index(text, {1000})
sim = sr.Sim(full, text, voice, win)
sim.hint = 1000
sim.last = {}

ms = 0
wrong = []
stats = {"filled": 0, "native": 0, "blank": 0, "ok": 0, "miss": 0}
for u in units:
    rec = u["no"]
    want = voice.get((1000, rec))
    if want is None:
        continue                      # 旁白，不参与
    kind = "filled" if want != "-" else ("blank" if (1000, rec) not in voice else "native")
    stats[kind] += 1
    # 引擎顺序：名字框 -> 台词
    if u["speaker"]:
        ms += 400
        sim.probe(u["speaker"], ms)
    ms += 500
    r = sim.probe(u["text"], ms)
    got = None
    if r and r[0] == "HIT":
        got = r[1][4]
    if want == "-":
        ok = (got in (None, "-"))
    else:
        ok = (got == want)
    if ok:
        stats["ok"] += 1
    else:
        stats["miss"] += 1
        wrong.append((rec, u["kind"], u["speaker"] or "-", want, got,
                      u["text"][:40].replace("\n", "|")))

print("序章单元 %d 条；参与判定 %d 条" % (len(units), sum(stats[k] for k in ("filled", "native", "blank"))))
print("  问卷填了语音 %d / PC 原生 %d / 问卷留空 %d" % (stats["filled"], stats["native"], stats["blank"]))
print("  复算结果对上的 %d，对不上 %d" % (stats["ok"], stats["miss"]))
for w in wrong[:25]:
    print("   ✗ rec=%-4d %-5s %-6s 期望=%-9s 实得=%-9s %s" % w)
