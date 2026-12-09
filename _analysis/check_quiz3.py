"""check_quiz3.py — 检查整章问卷（quiz3/<章>.html）导出的答案 TSV。

核对四件事：
  1) 行号和台词：TSV 的 pc_no(1 起) 与问卷里的 PC 行对得上吗、台词是否一字不差；
  2) 编号是否真实存在，导出里的 ps_rec/ps_vid 与该编号是否一致；
  3) 台词与语音文本的相似度（低分的挑出来，多半是跨场景抓错）；
  4) 同一个语音编号被填给了几句不同的话。

用法: python _analysis/check_quiz3.py 0103 "_answer/scene_0103 (3).tsv" [--cmp 旧答案.tsv]
"""
import difflib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(A)


def flat(s):
    return (s or "").replace("\u23ce", "").replace("\n", "").replace("\r", "") \
                    .replace("\u3000", "").replace(" ", "")


def body(s):
    k = (s or "").find("「")
    return flat(s[k:] if k >= 0 else s)


def sim(a, b):
    a, b = body(a), body(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.95
    return difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def load_quiz(ch):
    h = open(os.path.join(A, "quiz3", "%s.html" % ch), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});", h, re.S).group(1))
    return d


def read_tsv(path):
    rows, cur = [], None
    for line in open(path, encoding="utf-8").read().split("\n"):
        if re.match(r"^\d{4}\t", line):
            if cur is not None:
                rows.append(cur)
            cur = line
        elif cur is not None:
            cur += "\n" + line
    if cur is not None:
        rows.append(cur)
    out = []
    for r in rows:
        p = r.split("\t")
        if len(p) < 6 or p[0] == "chapter":
            continue
        out.append({"pc_no": p[3].strip(), "pc_text": p[4], "num": p[5].strip(),
                    "rec": p[6].strip() if len(p) > 6 else "",
                    "vid": p[7].strip() if len(p) > 7 else "",
                    "ps_text": p[8] if len(p) > 8 else "",
                    "score": p[9] if len(p) > 9 else ""})
    return out


def main():
    ch = sys.argv[1]
    src = sys.argv[2]
    old = None
    if "--cmp" in sys.argv:
        old = read_tsv(sys.argv[sys.argv.index("--cmp") + 1])

    d = load_quiz(ch)
    byn = {r["n"]: r for r in d["ps"] if r.get("n")}
    pcs = d["pc"]

    rows = read_tsv(src)
    filled = [r for r in rows if r["num"]]
    print("答案行 %d，填了编号 %d 条" % (len(rows), len(filled)))

    bad_no, bad_text, bad_ps, low, nores = [], [], [], [], []
    for r in filled:
        try:
            i = int(r["pc_no"]) - 1
        except ValueError:
            bad_text.append((r, "pc_no 不是数字"))
            continue
        if not (0 <= i < len(pcs)):
            bad_text.append((r, "pc_no 越界"))
            continue
        if flat(pcs[i]["text"]) != flat(r["pc_text"]):
            bad_text.append((r, "问卷该行是：%s" % pcs[i]["text"][:36]))
        n = None
        if r["num"].isdigit():
            n = int(r["num"])
        if n is None or n not in byn:
            nores.append((r, "编号 %s 不在问卷的语音表里" % r["num"]))
            continue
        p = byn[n]
        if r["rec"] and r["vid"]:
            if r["rec"] != str(p["rec"]) or r["vid"] != p["vid"]:
                bad_ps.append((r, "导出 %s/%s ≠ 编号 %d 的 %s/%s"
                               % (r["rec"], r["vid"], n, p["rec"], p["vid"])))
        s = sim(r["pc_text"], p["text"])
        if s < 0.80:
            low.append((r, s, p["text"]))

    print("\n[1] 行号/台词对不上：%d 条" % len(bad_text))
    for r, why in bad_text[:10]:
        print("    PC%s %s  ← %s" % (r["pc_no"], r["pc_text"][:34], why))

    print("\n[2] 编号不存在：%d 条" % len(nores))
    for r, why in nores[:10]:
        print("    PC%s %s  ← %s" % (r["pc_no"], r["pc_text"][:34], why))

    print("\n[3] 导出记录与编号不一致：%d 条" % len(bad_ps))
    for r, why in bad_ps[:10]:
        print("    PC%s %s  ← %s" % (r["pc_no"], r["pc_text"][:34], why))

    low.sort(key=lambda x: x[1])
    print("\n[4] 相似度 < 0.80：%d 条（挑最差的 15 条）" % len(low))
    for r, s, t in low[:15]:
        print("    %.2f PC%s %s" % (s, r["pc_no"], r["pc_text"][:40]))
        print("         PS %s %s" % (r["num"], t[:40]))

    used = {}
    for r in filled:
        used.setdefault(r["num"], []).append(flat(r["pc_text"]))
    dup = {k: v for k, v in used.items() if len(v) > 1 and len(set(v)) > 1}
    print("\n[5] 同一编号填给不同台词：%d 处" % len(dup))
    for k, v in list(dup.items())[:10]:
        print("    %s → %s" % (k, " | ".join(x[:26] for x in v)))

    if old is not None:
        def index(rs):
            m = {}
            for r in rs:
                if not r["num"] or not (r["rec"] or r["vid"]):
                    continue
                key = flat(r["pc_text"])
                m.setdefault(key, []).append(r)
            return m
        om, nm = index(old), index(filled)
        both = set(om) & set(nm)
        diff = []
        for k in both:
            a = om[k][0]
            b = nm[k][0]
            av = a["vid"] or a["rec"]
            bv = b["vid"] or b["rec"]
            if av and bv and av != bv:
                diff.append((k, a, b))
        print("\n[6] 与旧答案同一句话给出不同语音：%d 处" % len(diff))
        for k, a, b in diff[:15]:
            print("    %s" % k[:42])
            print("        旧 %s rec%s %s" % (a["num"], a["rec"], (a["ps_text"] or "")[:34]))
            print("        新 %s rec%s %s" % (b["num"], b["rec"], (b["ps_text"] or "")[:34]))
        only_old = [k for k in om if k not in nm]
        only_new = [k for k in nm if k not in om]
        print("    旧有新无 %d 句，新有旧无 %d 句（按台词文本比对）"
              % (len(only_old), len(only_new)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
