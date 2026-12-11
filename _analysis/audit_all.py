"""audit_all.py — 一次性体检 _answer/*.tsv（每章一个文件）。

对每章做四件事：
  1) 行号/台词是否与问卷一致；
  2) 编号是否存在、导出的 rec/vid 是否与编号一致；
  3) 相似度低的挑出来（含"同一句在别处"的错位检测）；
  4) 同一编号填给了不同台词。

用法:
  python _analysis/audit_all.py                # 只看 _answer 下全部
  python _analysis/audit_all.py 0103 0104      # 只查指定章
"""
import difflib
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(A)
ANS = os.path.join(ROOT, "_answer")


def flat(s):
    return (s or "").replace("\u23ce", "").replace("\n", "").replace("\r", "") \
                    .replace("\u3000", "").replace(" ", "")


def body(s):
    k = (s or "").find("「")
    t = flat(s[k:] if k >= 0 else s)
    for c in "「」『』":
        t = t.replace(c, "")
    return t


def sim(a, b):
    a, b = body(a), body(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.95 - abs(len(a) - len(b)) * 0.001
    return difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def load_quiz(ch):
    p = os.path.join(A, "quiz3", "%s.html" % ch)
    if not os.path.exists(p):
        return None
    h = open(p, encoding="utf-8").read()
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
        out.append({"no": p[3].strip(), "text": p[4], "num": p[5].strip(),
                    "rec": p[6].strip() if len(p) > 6 else "",
                    "vid": p[7].strip() if len(p) > 7 else ""})
    return out


def audit(ch, path):
    d = load_quiz(ch)
    if not d:
        return None
    byn = {r["n"]: r for r in d["ps"] if r.get("n")}
    idx = {}
    for r in byn.values():
        idx.setdefault(body(r["text"]), []).append(r["n"])
    pcs = d["pc"]
    rows = read_tsv(path)
    filled = [r for r in rows if r["num"]]
    bad_line, bad_no, bad_rec, low, shift, far = [], [], [], [], [], []
    for r in filled:
        try:
            i = int(r["no"]) - 1
        except ValueError:
            bad_line.append((r, "pc_no 非数字"))
            continue
        if not (0 <= i < len(pcs)):
            bad_line.append((r, "pc_no 越界"))
            continue
        if flat(pcs[i]["text"]) != flat(r["text"]):
            bad_line.append((r, "问卷该行是 %s" % pcs[i]["text"][:30]))
        n = int(r["num"]) if r["num"].isdigit() else None
        if n is None or n not in byn:
            bad_no.append((r, "编号 %s 不存在" % r["num"]))
            continue
        p = byn[n]
        if r["rec"] and r["vid"] and (r["rec"] != str(p["rec"]) or r["vid"] != p["vid"]):
            bad_rec.append((r, "导出 %s/%s ≠ #%d 的 %s/%s"
                            % (r["rec"], r["vid"], n, p["rec"], p["vid"])))
        s = sim(r["text"], p["text"])
        if s >= 0.85:
            continue
        best = None
        for k in (n - 2, n - 1, n + 1, n + 2):
            q = byn.get(k)
            if not q or len(body(q["text"])) < 0.5 * len(body(r["text"])):
                continue
            s2 = sim(r["text"], q["text"])
            if s2 > s + 0.15 and (best is None or s2 > best[1]):
                best = (k, s2, q)
        if best and best[1] >= 0.90:
            shift.append((r, n, p, best))
        else:
            low.append((r, s, p))
            if s < 0.60:
                same = [k for k in idx.get(body(r["text"]), []) if k != n]
                if same:
                    far.append((r, n, p, same[0], byn[same[0]]))
    used = {}
    for r in filled:
        if r["num"].isdigit():
            used.setdefault(int(r["num"]), []).append(flat(r["text"]))
    dup = {k: v for k, v in used.items() if len(v) > 1 and len(set(v)) > 1}
    fillable = sum(1 for r in pcs if r["kind"] in ("line", "psych") and r["state"] != "native")
    return {"ch": ch, "rows": len(rows), "filled": len(filled), "fillable": fillable,
            "bad_line": bad_line, "bad_no": bad_no, "bad_rec": bad_rec,
            "low": low, "shift": shift, "far": far, "dup": dup}


def main():
    want = [a for a in sys.argv[1:] if a.isdigit()]
    files = {}
    for f in glob.glob(os.path.join(ANS, "scene_*.tsv")):
        m = re.match(r"scene_(\d{4})\.tsv$", os.path.basename(f))
        if m:
            files[m.group(1)] = f
    chapters = want or sorted(files)
    print("%-6s %6s %6s %6s | %5s %5s %5s | %s"
          % ("章", "行", "填了", "可填", "行错", "号错", "rec错", "问题"))
    total_issues = []
    for ch in chapters:
        if ch not in files:
            print("%-6s  缺少 scene_%s.tsv" % (ch, ch))
            continue
        res = audit(ch, files[ch])
        if not res:
            print("%-6s  缺少 quiz3/%s.html" % (ch, ch))
            continue
        issues = (len(res["bad_line"]) + len(res["bad_no"]) + len(res["bad_rec"])
                  + len(res["shift"]) + len(res["far"]))
        tag = []
        if res["low"]:
            tag.append("低相似 %d" % len(res["low"]))
        if res["dup"]:
            tag.append("重号 %d" % len(res["dup"]))
        print("%-6s %6d %6d %6d | %5d %5d %5d | %s"
              % (ch, res["rows"], res["filled"], res["fillable"],
                 len(res["bad_line"]), len(res["bad_no"]), len(res["bad_rec"]),
                 "，".join(tag) if tag else "—"))
        if issues:
            total_issues.append(res)
    for res in total_issues:
        print("\n=== %s ===" % res["ch"])
        for r, why in res["bad_line"]:
            print("  行号 PC%s %s ← %s" % (r["no"], r["text"][:34], why))
        for r, why in res["bad_no"]:
            print("  编号 PC%s %s ← %s" % (r["no"], r["text"][:34], why))
        for r, why in res["bad_rec"]:
            print("  rec/ PC%s %s ← %s" % (r["no"], r["text"][:34], why))
        for r, n, p, best in res["shift"]:
            print("  错位 PC%s %s：现在 #%d「%s」→ 更像 #%d「%s」"
                  % (r["no"], r["text"][:28], n, p["text"][:24], best[0], best[2]["text"][:24]))
        for r, n, p, k, q in res["far"]:
            print("  错位 PC%s %s：现在 #%d「%s」→ 同一句在 #%d「%s」"
                  % (r["no"], r["text"][:24], n, p["text"][:20], k, q["text"][:24]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
