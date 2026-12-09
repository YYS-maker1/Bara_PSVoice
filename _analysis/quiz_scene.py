"""quiz_scene.py — 出「一章」的台词对比问卷（一页一场景）。

场景边界这次不用"猜 rec 区间"，而是**以 PC 为骨架**：
  1) 每条 PS 记录先算最像的 PC 单元（落点）；
  2) 每个场景的活动写真锚点句也有落点 → 按落点排序，相邻两个锚点的中点就是场景分界；
  3) 于是每个场景 = PC 上的一段 + 落点落在这一段里的 PS 记录（记录内部保持 rec 顺序）。

这样左右两边天然是一一对应的两段，不会互相串场。

用法: python _analysis/quiz_scene.py 0103
输出: _analysis/quiz4/<章>.html + _analysis/align/<章>.tsv
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz_full as qf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def build(ch):
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    answers = qb.load_answers()
    anchor = qb.load_anchor()
    mapkeys = qb.load_map_keys()
    units = qb.pc_units(ch, names)
    hits = qf.best_hits(ch, units, tab)
    recs = sorted(r[0] for r in tab.get(ch, []))
    by_rec = {r[0]: r for r in tab.get(ch, [])}

    # 场景清单：问卷答案里在这个章的场景
    scenes = []
    for a in answers:
        key = (a["pair"], a["pc_index"])
        if key not in anchor:
            continue
        c, rec = anchor[key]
        if c != ch or not a["ps_index"].isdigit() or int(a["ps_index"]) <= 0:
            continue
        scenes.append({"rec": rec, "pair": a["pair"], "pc_index": a["pc_index"],
                       "pc_title": a["pc_title"], "ps_title": a.get("ps_title", "")})
    # 同一 rec 的多个条目合并成一场
    groups = collections.OrderedDict()
    for s in scenes:
        groups.setdefault(s["rec"], []).append(s)

    slots = []
    for rec, ms in groups.items():
        h = hits.get(rec)
        if not h:
            # 锚点句没匹配上：用这场里别的记录找落点
            a0, b0 = rec, rec + 40
            cand = [hits[r][0] for r in recs if a0 <= r <= b0 and r in hits]
            if not cand:
                continue
            p = min(cand)
        else:
            p = h[0]
        slots.append({"p": p, "rec": rec, "metas": ms})
    slots.sort(key=lambda x: x["p"])
    for i, s in enumerate(slots):
        s["lo"] = 0 if i == 0 else (slots[i - 1]["p"] + s["p"]) // 2
        s["hi"] = len(units) if i == len(slots) - 1 else (s["p"] + slots[i + 1]["p"]) // 2
    # 同一落点/极近的场次合并区间，避免空页
    for i in range(len(slots) - 1):
        if slots[i]["hi"] <= slots[i]["lo"]:
            slots[i]["hi"] = slots[i]["lo"] + 1

    ps_all, pc_all, out_scenes = [], [], []
    for s in slots:
        lo, hi = s["lo"], s["hi"]
        pc_blk = units[lo:hi]
        prs = [recs_r for recs_r in recs
               if lo <= hits.get(recs_r, (10 ** 9, 0))[0] < hi]
        ps_blk = [by_rec[r] for r in prs if by_rec[r][2].strip()]
        if not ps_blk or not pc_blk:
            continue
        ps_at = len(ps_all)
        num = 0
        rows = []
        for rec, vid, text in ps_blk:
            sp, body, kind = qb.ps_info(text)
            if not body or body.startswith("bg"):
                continue
            n = None
            if vid and not vid.startswith("!"):
                num += 1
                n = num
            rows.append({"rec": rec, "vid": vid, "spk": sp, "text": body, "kind": kind, "n": n})
        if not rows:
            continue
        ps_all.extend(rows)
        pc_at = len(pc_all)
        for u in pc_blk:
            voiced = u["key"] in mapkeys
            pc_all.append({"no": u["no"], "spk": u["speaker"] or "", "text": u["text"],
                           "kind": u["kind"], "voiced": voiced,
                           "mapped": u["kind"] in ("line", "psych") and not voiced,
                           "key": u["key"]})
        psn = [(r["n"], r["spk"], r["text"], r["kind"]) for r in rows if r["n"]]
        pre = qb.prefill(pc_blk, psn)
        for m in s["metas"]:
            out_scenes.append({"title": "PC%02d %s" % (m["pc_index"], m["pc_title"]),
                               "pair": m["pair"], "ps_title": m["ps_title"], "rec": s["rec"],
                               "ps_at": ps_at, "ps_end": len(ps_all),
                               "pc_at": pc_at, "pc_end": len(pc_all),
                               "pre": {str(k): [v[0], round(v[1], 3)] for k, v in pre.items()}})
    pre_all = {}
    for sc in out_scenes:
        pre_all.update(sc.pop("pre"))
    for e in pc_all:
        e.pop("key", None)
    return {"chapter": ch, "ps": ps_all, "pc": pc_all, "scenes": out_scenes, "pre": pre_all}


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "0103"
    data = build(ch)
    qf.OUT = os.path.join(qb.A, "quiz4")
    p = qf.gen(ch, data)
    n = qf.write_tsv(ch, data)
    print("写出 %s（%d 场景 / 待补 %d / 预填 %d / PS %d 行 / PC %d 行 / 对齐表 %d 行）"
          % (p, len(data["scenes"]), sum(1 for e in data["pc"] if e["mapped"]),
             len(data["pre"]), len(data["ps"]), len(data["pc"]), n))
    for s in data["scenes"]:
        print("   %-22s %-10s PS %3d 行  PC %3d 行" % (
            s["title"], s["pair"], s["ps_end"] - s["ps_at"], s["pc_end"] - s["pc_at"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
