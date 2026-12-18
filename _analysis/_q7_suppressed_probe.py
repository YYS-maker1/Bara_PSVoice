# -*- coding: utf-8 -*-
"""统计：因 CmpRecent(5s 同文本去重) 被吞掉的疑似记录；以及叙述行误带说话人的数量。"""
import collections, glob, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
sys.path.insert(0, A)
import importlib.util
spec = importlib.util.spec_from_file_location("l2", os.path.join(A, "_q7_build_lines2.py"))
l2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(l2)

def compact(s):
    return "".join(ch for ch in (s or "") if ch not in set(" \u3000\r\n\t「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★\"'"))

Q6 = {}
for f in sorted(glob.glob(os.path.join(A, "quiz6", "*.html"))):
    b = os.path.basename(f)
    if b == "index.html": continue
    s = open(f, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    d, _ = json.JSONDecoder().raw_decode(s[m.end():])
    ch = 1000 if d["chapter"] == "op" else int(d["chapter"])
    for i, r in enumerate(d["pc"]):
        Q6[(ch, i)] = (r.get("spk") or "", compact(r.get("text") or ""))

cand = collections.Counter()
samples = []
for f in sorted(glob.glob(os.path.join(A, "quiz7", "scenes", "*.tsv"))):
    blocks = l2.parse_slice(f)
    if not blocks: continue
    for i in range(len(blocks) - 1):
        a = blocks[i]; b = blocks[i + 1]
        if not a["rec"] or not b["rec"]: continue
        ca, ra = a["rec"]; cb, rb = b["rec"]
        if ca != cb or rb <= ra + 1: continue
        lo = a["tlines"][-1]
        hi = b["tlines"][0]
        for rec in range(ra + 1, rb):
            q = Q6.get((ca, rec))
            if not q: continue
            qspk, qt = q
            if not qt: continue
            # 前面 5 秒内同文本的已显示块？
            hit = None
            for k in range(i, -1, -1):
                if blocks[k]["t0"] < lo - 5200: break
                if compact(blocks[k]["text"]) == qt and blocks[k]["t0"] <= hi:
                    hit = blocks[k]; break
            if hit is not None:
                cand[ca] += 1
                if len(samples) < 40:
                    samples.append((os.path.basename(f), ca, rec, qspk, qt[:20], hit["t0"] - lo, hit["text"][:20]))
print("candidate suppressed/dup missing records:", sum(cand.values()), dict(cand))
for s in samples: print("  ", s)
# narration with speaker
rows = list(__import__("csv").reader(open(os.path.join(A, "quiz7", "lines_all2.tsv"), encoding="utf-8"), delimiter="\t"))[1:]
bad = [r for r in rows if r[3] and not r[4].lstrip().startswith(("「", "『", "（", "("))]
print("narration rows with speaker:", len(bad))
for r in bad[:20]: print("  ", r[:5])
