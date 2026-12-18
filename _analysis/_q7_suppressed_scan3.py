# -*- coding: utf-8 -*-
"""Broad scan: single-record gaps whose script text just appeared within 5s
(no 415 requirement; 415 itself is also deduped by CmpRecent)."""
import csv, glob, importlib.util, json, os, re, sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"; A = os.path.join(ROOT, "_analysis")
spec = importlib.util.spec_from_file_location("l2", os.path.join(A, "_q7_build_lines2.py"))
l2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(l2)

def nl(s): return (s or "").replace("\r", "").replace("\n", "")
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

rows = []
for f in sorted(glob.glob(os.path.join(A, "quiz7", "scenes", "*.tsv"))):
    blocks = l2.parse_slice(f)
    if not blocks: continue
    for k in range(len(blocks) - 1):
        a, b = blocks[k], blocks[k+1]
        if not a["rec"] or not b["rec"]: continue
        ca, ra = a["rec"]; cb, rb = b["rec"]
        if ca != cb or rb - ra != 2: continue
        r = ra + 1
        q = q6row(ca, r)
        if not q: continue
        qt = nl(q.get("text"))
        if not qt: continue
        hit = None
        for j in range(k, -1, -1):
            if a["tlines"][-1] - blocks[j]["t0"] > 5000: break
            if nl(blocks[j]["text"]) == qt:
                hit = blocks[j]; break
        if not hit: continue
        rows.append((os.path.basename(f), ca, r, (q.get("spk") or ""), q.get("kind", ""), qt,
                     (q.get("mps") or ""), (q.get("state") or ""), a["tlines"][-1] - hit["t0"],
                     hit["text"], a["text"], q.get("native", False)))
uniq = {}
for row in rows:
    uniq.setdefault((row[1], row[2]), []).append(row)
print("events", len(rows), "unique", len(uniq), "by kind", dict(collections.Counter(v[0][4] for v in uniq.values())))
out = os.path.join(A, "quiz7", "suppressed_candidates3.tsv")
with open(out, "w", encoding="utf-8", newline="\n") as w:
    w.write("chap\trec\tq6spk\tkind\ttext\tmps\tstate\tdelta\tn_scenes\tscenes\n")
    for (ch, rec) in sorted(uniq):
        rr = uniq[(ch, rec)]
        w.write("%d\t%d\t%s\t%s\t%s\t%s\t%s\t%d\t%d\t%s\n" % (
            ch, rec, rr[0][3], rr[0][4], nl(rr[0][5]).replace("\t", " "), rr[0][6], rr[0][7],
            rr[0][8], len(rr), ",".join(x[0] for x in rr)))
print("wrote", out)
for key in sorted(uniq):
    rr = uniq[key]
    if key[0] == 102:
        print(key, rr[0][4], repr(nl(rr[0][5])[:40]), "spk", rr[0][3], "delta", rr[0][8], "n", len(rr))
