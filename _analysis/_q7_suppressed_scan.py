# -*- coding: utf-8 -*-
"""扫描 CmpRecent 吞行候选，输出 TSV 供人工核对。"""
import bisect, collections, glob, importlib.util, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"; A = os.path.join(ROOT, "_analysis")
spec = importlib.util.spec_from_file_location("l2", os.path.join(A, "_q7_build_lines2.py"))
l2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(l2)

def read_events(f):
    out = []
    for line in open(f, encoding="utf-8"):
        if line.startswith("#") or not line.strip(): continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit(): continue
        out.append((int(p[0]), p[1], p[2], p[3] if len(p) > 3 else ""))
    return out

# quiz6 pc 行文本（极少量页面用到，按需缓存）
q6cache = {}
def q6row(ch, rec):
    if ch not in q6cache:
        lb = "op" if ch == 1000 else "%04d" % ch
        s = open(os.path.join(A, "quiz6", lb + ".html"), encoding="utf-8").read()
        m = re.search(r"const DATA\s*=\s*", s)
        d, _ = json.JSONDecoder().raw_decode(s[m.end():])
        q6cache[ch] = d["pc"]
    rows = q6cache[ch]
    return rows[rec] if 0 <= rec < len(rows) else None

def gap_spks(blocks, evs):
    spks = [(t, pl.strip()) for (t, k, a4, pl) in evs if k == "CMPTXT" and a4 == "415" and pl.strip()]
    ttimes = sorted((tl, i) for i, b in enumerate(blocks) for tl in b["tlines"])
    ts = [x[0] for x in ttimes]
    starts = [b["t0"] for b in blocks]
    for (t, txt) in spks:
        j = bisect.bisect_left(ts, t)
        if j < len(ts) and ts[j] == t: continue
        dp = t - ts[j-1] if j > 0 else None
        dn = ts[j] - t if j < len(ts) else None
        if (dp is not None and dp <= 120 and (dn is None or dp <= dn)) or \
           (dn is not None and dn <= 120 and (dp is None or dn < dp)):
            continue
        k = bisect.bisect_right(starts, t) - 1
        if k < 0 or k + 1 >= len(blocks): continue
        a = blocks[k]["rec"]; nb = blocks[k+1]["rec"]
        if a and nb and a[0] == nb[0] and nb[1] - a[1] > 1 and t < blocks[k+1]["t0"]:
            yield t, txt, k

def nl(s): return (s or "").replace("\r", "").replace("\n", "")
rows = []
for f in sorted(glob.glob(os.path.join(A, "quiz7", "scenes", "*.tsv"))):
    evs = read_events(f); blocks = l2.parse_slice(f)
    if not blocks: continue
    for (t, txt, k) in gap_spks(blocks, evs):
        a = blocks[k]; b = blocks[k+1]
        ca, ra = a["rec"]; cb, rb = b["rec"]
        if ca != cb or rb - ra != 2: continue
        r = ra + 1
        q = q6row(ca, r)
        if not q: continue
        qt = nl(q.get("text"))
        if not qt: continue
        hit = None
        for j in range(k, -1, -1):
            if blocks[j]["t0"] < t - 5000: break
            if nl(blocks[j]["text"]) == qt:
                hit = blocks[j]; break
        if not hit: continue
        rows.append((os.path.basename(f), ca, r, txt, q.get("spk", ""), qt, q.get("kind", ""),
                     a["text"], hit["text"], t - hit["t0"], q.get("mps", ""),
                     q.get("state", ""), q.get("native", False)))
# 去重（同章同 rec 多场景）
uniq = {}
for row in rows:
    uniq.setdefault((row[1], row[2]), []).append(row)
print("events", len(rows), "unique", len(uniq))
out = os.path.join(A, "quiz7", "suppressed_candidates.tsv")
with open(out, "w", encoding="utf-8", newline="\n") as w:
    w.write("chap\trec\tspk415\tq6spk\tkind\ttext\tmps\tstate\tn_scenes\tscenes\tprev\tdup_delta\n")
    for (ch, rec) in sorted(uniq):
        rr = uniq[(ch, rec)]
        w.write("%d\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%d\t%s\t%s\t%s\n" % (
            ch, rec, rr[0][3], rr[0][4], rr[0][6], nl(rr[0][5]).replace("\t", " "), rr[0][10], rr[0][11],
            len(rr), ",".join(x[0] for x in rr), rr[0][7][:30].replace("\t", " "), rr[0][9]))
print("wrote", out)
for (ch, rec) in list(sorted(uniq))[:20]:
    rr = uniq[(ch, rec)][0]
    print(ch, rec, rr[3], repr(nl(rr[5])[:60]), "delta", rr[9], "q6kind", rr[6], rr[10], rr[11])
