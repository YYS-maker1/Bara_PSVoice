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
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz_full as qf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

VID = re.compile(rb"[a-z]{2}[0-9]{6}")


def spt_ids(ch):
    b = bytes(v ^ 0xFF for v in open(os.path.join(qb.SPT, ch + ".spt"), "rb").read())
    return [m.group().decode() for m in VID.finditer(b)]


def native_map(ch, units, tab):
    """spt 里的语音 ID 序列 → PC 行号。返回 {line_no: vid}。

    先用「ID ↔ PS 文本 ↔ PC 行」的完全相同当锚点（实测单调、无逆序），
    再在相邻锚点之间用模糊匹配把剩下的 ID 分配掉；实在分不掉的按顺序补。
    """
    ids = spt_ids(ch)
    ps_text = {}
    for rec, vid, text in tab.get(ch, []):
        if vid:
            ps_text.setdefault(vid, []).append(qb.ps_info(text)[1])
    idx = collections.defaultdict(list)
    for u in units:
        if u["kind"] in ("line", "psych") and u["key"]:
            idx[u["key"]].append(u["no"])
    anchors = []
    for i, vid in enumerate(ids):
        for t in ps_text.get(vid, []):
            k = qb.norm(t)
            if len(k) >= 6 and len(idx.get(k, [])) == 1:
                anchors.append((idx[k][0], i, vid))
                break
    anchors.sort()
    out = {a[0]: a[2] for a in anchors}
    taken = set(out)

    bounds = [(-1, -1)] + [(a[0], a[1]) for a in anchors] + [(len(units), len(ids))]
    for (l0, i0), (l1, i1) in zip(bounds, bounds[1:]):
        gap_ids = [ids[k] for k in range(i0 + 1, i1)]
        if not gap_ids:
            continue
        cand = [u for u in units if l0 < u["no"] < l1
                and u["kind"] in ("line", "psych") and u["no"] not in taken]
        if not cand:
            continue
        j = 0
        for vid in gap_ids:
            texts = [qb.norm(t) for t in ps_text.get(vid, [])]
            best = None
            if texts:
                for c in cand[j:]:
                    r = max(difflib.SequenceMatcher(None, c["key"], t).ratio() for t in texts)
                    if r >= 0.55 and (best is None or r > best[0]):
                        best = (r, c)
                    if best and r >= 0.95:
                        break
            if best:
                out[best[1]["no"]] = vid
                taken.add(best[1]["no"])
                j = cand.index(best[1]) + 1
            else:
                # 没有 PS 文本（复刻版自己加的录音）：按顺序落到下一个空行上
                while j < len(cand) and cand[j]["no"] in taken:
                    j += 1
                if j < len(cand):
                    out[cand[j]["no"]] = vid
                    taken.add(cand[j]["no"])
                    j += 1
    return out


def hits_local(ch, units, tab):
    """每条 PS 记录保留多个候选落点，再用"邻居的中位位置"做一次一致性平滑。

    同一句在别处也出现时（如「ええ、ありがとうございます」），原来会跳到很远的同名句上；
    这里要求落点要和前后句的落点保持一致。
    """
    m = qb.Matcher(units)
    multi = {}
    for rec, vid, text in tab.get(ch, []):
        sp, body, kind = qb.ps_info(text)
        k = qb.norm(body)
        if len(k) < 6:
            continue
        cands = []
        for n, ratio in m.find(k, topk=8):
            u = units[n]
            sc = ratio
            if sp and u["speaker"]:
                sc = sc + 0.12 if sp == u["speaker"] else sc * 0.6
            if u["kind"] != kind:
                sc *= 0.8
            if ratio >= 0.62:
                cands.append((sc, n, ratio))
        if cands:
            cands.sort(key=lambda x: -x[0])
            multi[rec] = [(n, r) for _s, n, r in cands[:5]]
    pos = {r: max(c, key=lambda x: x[1])[0] for r, c in multi.items()}
    rs = sorted(pos)
    for r in rs:
        near = [pos[x] for x in rs if x != r and abs(x - r) <= 25]
        if not near:
            continue
        med = sorted(near)[len(near) // 2]
        best = min(multi[r], key=lambda c: abs(c[0] - med))
        if abs(best[0] - med) <= 80:
            pos[r] = best[0]
    ratio = {r: max(c, key=lambda x: x[1])[1] for r, c in multi.items()}
    return {r: (pos[r], ratio[r]) for r in pos}


def build(ch):
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    answers = qb.load_answers()
    anchor = qb.load_anchor()
    mapkeys = qb.load_map_keys()
    units = qb.pc_units(ch, names)
    hits = hits_local(ch, units, tab)
    nat = native_map(ch, units, tab)
    mapdict = {}
    for line in open(os.path.join(qb.ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5 and p[0]:
            mapdict[p[0]] = p[1]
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
    for si, s in enumerate(slots):
        lo, hi = s["lo"], s["hi"]
        # 先按锚点 ±420 条 rec 收；如果收进来的有语音句相对 PC 行太少（<0.45），
        # 说明这个场景跨度更大，再用 ±700 收一次。
        def collect(radius):
            got = [recs_r for recs_r in recs
                   if abs(recs_r - s["rec"]) <= radius
                   and lo - 15 <= hits.get(recs_r, (10 ** 9, 0))[0] < hi + 15]
            return got
        prs = collect(420)
        if len(prs) < 0.45 * max(1, hi - lo):
            wide = collect(700)
            if len(wide) > len(prs):
                prs = wide
        # 同一句文本在本章别处也出现（同一句录了两遍），会同时命中同一个 PC 行 →
        # 只在「落点 + 文本都相同」时去重，留离本场锚点最近的那条；
        # 落点相同但文本不同的（不同句被模糊到同一行）都保留。
        best = {}
        for r in prs:
            h = hits.get(r)
            if not h:
                continue
            key = (h[0], qb.norm(by_rec[r][2]))
            cur = best.get(key)
            if cur is None or abs(r - s["rec"]) < abs(cur[0] - s["rec"]):
                best[key] = (r, h[1])
        prs = sorted(v[0] for v in best.values())
        # 再按"rec 连续"把这块补全：从锚点往两侧走，遇到 3 条以上连续空记录才停
        # （空记录是场景之间的填充）。这样不会因为某句落点跑偏而把整块切短。
        j0 = recs.index(s["rec"]) if s["rec"] in recs else None
        if j0 is not None:
            keep = set(prs) | {recs[j0]}
            for step in (1, -1):
                j = j0 + step
                gap = 0
                while 0 <= j < len(recs) and len(keep) < 260:
                    r = recs[j]
                    if not by_rec[r][2].strip():
                        gap += 1
                        if gap >= 3:
                            break
                    else:
                        gap = 0
                    keep.add(r)
                    j += step
            prs = sorted(keep)
        # 左栏按"落点"排序（= PC 顺序），这样和右栏从同一处开始，而不是按 rec 排
        def rank(r):
            if r in hits:
                return (hits[r][0], r)
            prev = [hits[x][0] for x in prs if x < r and x in hits]
            return (prev[-1] + 0.5 if prev else 10 ** 9, r)
        prs.sort(key=rank)
        # 头尾若落在"余量区"（严格区间之外）就切掉：那是邻场漏进来的。中间的一句不动。
        while prs and prs[0] in hits and not (lo <= hits[prs[0]][0] < hi):
            prs.pop(0)
        while prs and prs[-1] in hits and not (lo <= hits[prs[-1]][0] < hi):
            prs.pop()
        ps_blk = [by_rec[r] for r in prs if by_rec[r][2].strip()]
        # 用本场这批 PS 记录里「有语音」的那些的落点收紧 PC 区间
        pos = [hits[r][0] for r in prs if r in hits and by_rec[r][1]
               and not by_rec[r][1].startswith("!")]
        if not pos:
            pos = [hits[r][0] for r in prs if r in hits]
        if pos:
            lo = max(lo, min(pos) - 1)
            hi = min(hi, max(pos) + 2)
            if hi <= lo:
                hi = lo + 1
        pc_blk = units[lo:hi]
        if not ps_blk or not pc_blk:
            continue
        ps_at = len(ps_all)
        tag = chr(65 + si) if si < 26 else "A" + chr(65 + si - 26)
        num = 0
        rows = []
        for rec, vid, text in ps_blk:
            sp, body, kind = qb.ps_info(text)
            if not body or body.startswith("bg"):
                continue
            n = None
            if vid and not vid.startswith("!"):
                num += 1
                n = "%s%d" % (tag, num)
            rows.append({"rec": rec, "vid": vid, "spk": sp, "text": body, "kind": kind, "n": n})
        if not rows:
            continue
        ps_all.extend(rows)
        pc_at = len(pc_all)
        by_vid = {}
        for r in rows:
            if r["n"] and r["vid"]:
                by_vid.setdefault(r["vid"], r["n"])
        for u in pc_blk:
            nid = nat.get(u["no"])
            mp = mapdict.get(u["key"])
            state = "native" if nid else ("map" if mp else "todo")
            pc_all.append({"no": u["no"], "spk": u["speaker"] or "", "text": u["text"],
                           "kind": u["kind"], "state": state, "nvid": nid or "",
                           "mps": by_vid.get(mp, "") if mp else "",
                           "native": state == "native",
                           "mapped": u["kind"] in ("line", "psych") and state != "native",
                           "key": u["key"]})
        psn = [(r["n"], r["spk"], r["text"], r["kind"]) for r in rows if r["n"]]
        pre = qb.prefill(pc_blk, psn)
        # 补丁已经配过的，直接用 map 里的 ID 反查场景内的编号（比文本模糊匹配准）
        for e in pc_all[pc_at:]:
            if e["state"] == "map" and e["mps"]:
                pre[e["no"]] = (e["mps"], 1.0)
        for m in s["metas"]:
            out_scenes.append({"title": "PC%02d %s" % (m["pc_index"], m["pc_title"]),
                               "pair": m["pair"], "ps_title": m["ps_title"], "rec": s["rec"],
                               "tag": tag,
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




