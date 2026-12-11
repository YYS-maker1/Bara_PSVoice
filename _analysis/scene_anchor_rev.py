"""scene_anchor_rev.py — 用问卷结果反推 PC 场景的 (章, rec)。

链路：PC 场景 --(问卷连的 PS 编号)--> PS 场景 --(它的语音ID)--> vmc_pairs 里的 (章, rec)
两侧共用章结构，所以 PS 的锚点可以直接给 PC 场景用。

输出 `_analysis/scene_anchor_rev.tsv`：pair / pc_index / pc_title / ps_index / ps_title / chapter / rec / 来源
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
ANS = os.path.join(ROOT, "_answer", "scene_match.tsv")


def load_pages():
    h = open(os.path.join(A, "scene_quiz.html"), encoding="utf-8").read()
    return {p["pair"]: p for p in json.loads(
        re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))}


def load_vid():
    m = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        m[p[4]].append((p[0], int(p[1])))
    return m


def main():
    pages = load_pages()
    vid = load_vid()
    rows = []
    stat = collections.Counter()
    for r in open(ANS, encoding="utf-8"):
        p = r.rstrip("\n").split("\t")
        if len(p) < 6 or p[0] == "pair":
            continue
        pair, pci, pct, pcid, psi = p[0], int(p[1]), p[2], p[3], p[4].strip()
        ch = rec = ""
        src = "none"
        if psi.isdigit() and int(psi) > 0:
            pg = pages.get(pair, {})
            lst = pg.get("ps", [])
            k = int(psi) - 1
            if 0 <= k < len(lst):
                psv = lst[k].get("vid", "")
                cands = vid.get(psv, []) if psv and not psv.startswith("!") else []
                if cands:
                    cands.sort()
                    ch, rec = cands[0]
                    src = "ps_rev"
                    stat["ps_rev"] += 1
                else:
                    stat["ps_no_vid"] += 1
            else:
                stat["ps_oob"] += 1
        else:
            stat["unmatched_pc"] += 1
        rows.append((pair, pci, pct, pcid, psi, ch, rec, src))

    with open(os.path.join(A, "scene_anchor_rev.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("pair\tpc_index\tpc_title\tpc_id\tps_index\tchapter\trec\tsource\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print("问卷行 %d：反推成功 %d，PS 侧也是占位 %d，越界 %d，未匹配 %d" %
          (len(rows), stat["ps_rev"], stat["ps_no_vid"], stat["ps_oob"], stat["unmatched_pc"]))
    print("章分布:", dict(collections.Counter(r[5] for r in rows if r[5]).most_common()))
    print("写出 _analysis/scene_anchor_rev.tsv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
