"""_check_op_wiring.py — 用 DLL 的同一套规则核对：序章答案 → recs → recvoice 是否对得上。

DLL 的运行时链路（recplay=1）：
  屏幕文本 --归一化--> FNV1a --在 recs 里找 (章,条号)--> recvoice[(章,条号)] = 语音ID --> idx --> pz.vpk

这里不改任何文件，只按同样的归一化规则（DROP + CUT + variants）重建键，
核对三件事：
  1. 答案里每条"填了语音"的行，它的正文能在 recs(1000) 里找到，且唯一指向一条记录；
  2. 那条记录的 recvoice 值 == 答案里的语音 ID；
  3. recvoice(1000) 的所有条号都在 recs(1000) 里（没有孤儿）。
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
CUT = "\u23ce\u21b5"
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")


def norm(s):
    s = "".join(c for c in (s or "") if c not in CUT)
    return "".join(c for c in s if c not in DROP)


def variants(text, spk):
    out = []
    for cand in (text, text[text.find("「"):] if "「" in text else text,
                 (spk + text) if spk else text):
        k = norm(cand)
        if len(k) >= 2 and k not in out:
            out.append(k)
    return out


def main():
    # recs: (chap, rec) -> set(keys)
    recs = {}
    keys = {}
    for line in io.open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        c, r, k = int(p[0]), int(p[1]), p[2]
        recs.setdefault((c, r), set()).add(k)
        keys.setdefault((c, k), []).append(r)
    rv = {}
    for line in io.open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        rv[(int(p[0]), int(p[1]))] = p[2]

    rows = []
    for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_op.tsv"),
                        encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 11 or p[0] == "chapter":
            continue
        rows.append({"pc_no": int(p[3]), "text": p[4].replace("⏎", ""),
                     "spk": p[10], "num": p[5].strip(), "vid": p[7].strip()})

    n_ok = n_multi = n_miss = n_bad = 0
    bad = []
    # 按运行时顺序模拟：命中的条号要单调往前走（DLL 的 RECNEXT / RecPick 就是这个意思），
    # 同文多记录（「…………」这种）靠"上一条 +1"挑。
    last = -1
    for r in rows:
        rec = r["pc_no"] - 1
        cand = []
        for k in variants(r["text"], r["spk"]):
            cand = keys.get((1000, k)) or []
            if cand:
                break
        hit = None
        if cand:
            later = [x for x in cand if x > last]
            hit = min(later) if later else min(cand, key=lambda x: abs(x - last))
            last = max(last, hit)
        if not (r["num"] and r["vid"]):
            continue
        if hit is None:
            n_miss += 1
            bad.append(("MISS", r["pc_no"], r["text"][:24], r["vid"]))
            continue
        if hit != rec:
            n_multi += 1
            bad.append(("REC-DIFF", r["pc_no"], "recs=%d 期望=%d" % (hit, rec), r["vid"]))
            continue
        got = rv.get((1000, hit))
        if got != r["vid"]:
            n_bad += 1
            bad.append(("VID-DIFF", r["pc_no"], "recvoice=%s" % got, r["vid"]))
            continue
        n_ok += 1

    # 孤儿：recvoice 有、recs 没有
    orphans = [k for k in rv if k[0] == 1000 and k not in recs]
    # recs(1000) 的记录数
    n1000 = sum(1 for (c, _r) in recs if c == 1000)
    nrv1000 = sum(1 for (c, _r) in rv if c == 1000)

    L = []
    A = L.append
    A("recs(1000) 记录 %d 条 / 键 %d 个｜recvoice(1000) %d 条"
      % (n1000, sum(1 for (c, k) in keys if c == 1000), nrv1000))
    A("答案里填了语音的行：%d" % (n_ok + n_multi + n_miss + n_bad))
    A("  对得上（键→同一条记录→同一个 ID）：%d" % n_ok)
    A("  键能查到但落到别的条号：%d" % n_multi)
    A("  键查不到，或同键多条记录（DLL 会放弃）：%d" % n_miss)
    A("  条号对、但 recvoice 的 ID 不一致：%d" % n_bad)
    A("recvoice(1000) 里在 recs(1000) 找不到的孤儿条号：%d %s" % (len(orphans), orphans[:8]))
    if bad:
        A("")
        A("明细：")
        for t in bad:
            A("  %-10s 行%-4s %s  答案=%s" % t)
    txt = "\n".join(L)
    io.open(os.path.join(ROOT, "_analysis", "_op_wiring.txt"), "w",
            encoding="utf-8", newline="\n").write(txt)
    print(txt)


main()
