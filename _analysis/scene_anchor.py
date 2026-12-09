"""scene_anchor.py — 把 PC 活动写真的每个场景锚到 (章, rec)。

方法：活动写真条目自带 PC 语音 ID（`!xx000000` 表示该场景 PC 无配音）。
用 ID 去 vmc_pairs.tsv 反查它所在的 (章, rec)；同一个 ID 可能在多处出现，
所以取"和本组上一个场景锚点最近、且 rec 不倒退"的那一条。占位条目用邻居推。

输出 `_analysis/scene_anchor.tsv`：pair / idx / 场景标识 / 语音ID / 标题 / 章 / rec / 来源
"""
import collections
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")


def parse_pc():
    secs = collections.OrderedDict()
    sec = None
    for l in open(os.path.join(ROOT, "nya", "scenevoice.xtx"), encoding="cp932", errors="replace"):
        s = l.strip()
        if not s:
            continue
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1]
            secs.setdefault(sec, [])
            continue
        if s.startswith("@sc") and sec is not None:
            p = s[3:].split()
            if not p:
                continue
            secs[sec].append({"id": p[0], "vid": p[1] if len(p) > 1 else "",
                              "title": " ".join(p[2:])})
    for k in secs:                      # 去重（日×金 / 金×日 两份）
        seen, keep = set(), []
        for r in secs[k]:
            t = (r["id"], r["vid"], r["title"])
            if t in seen:
                continue
            seen.add(t)
            keep.append(r)
        secs[k] = keep
    return secs


def load_vid():
    m = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        m[p[4]].append((p[0], int(p[1])))
    return m


def main():
    secs = parse_pc()
    vid = load_vid()
    rows = []
    stat = collections.Counter()
    for pair, items in secs.items():
        last_ch, last_rec = None, -1
        for i, it in enumerate(items, 1):
            v = it["vid"]
            ch = rec = ""
            src = "none"
            if v and not v.startswith("!"):
                cands = vid.get(v, [])
                if cands:
                    if last_ch:
                        near = [c for c in cands if c[0] == last_ch and c[1] >= last_rec]
                        cands2 = near or [c for c in cands if c[0] == last_ch] or cands
                    else:
                        cands2 = cands
                    cands2.sort(key=lambda c: (abs(c[1] - max(last_rec, 0)), c[1]))
                    ch, rec = cands2[0]
                    src = "vid"
                    last_ch, last_rec = ch, rec
                    stat["vid"] += 1
                else:
                    stat["vid_missing"] += 1
            else:
                stat["placeholder"] += 1
            rows.append((pair, i, it["id"], v, it["title"], ch, rec, src))

    with open(os.path.join(A, "scene_anchor.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("pair\tidx\tscene_id\tvoice_id\ttitle\tchapter\trec\tsource\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print("总场景 %d：语音ID 命中 %d，占位 %d，ID 查不到 %d" %
          (len(rows), stat["vid"], stat["placeholder"], stat["vid_missing"]))
    print("章分布:", dict(collections.Counter(r[5] for r in rows if r[5]).most_common()))
    print("写出 _analysis/scene_anchor.tsv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
