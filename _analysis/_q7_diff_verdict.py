r"""_q7_diff_verdict.py —— 把「补丁的判定」和「引擎真值」摆在一起看。

来源
----
  · `REC2 ... chap=<章> rec=<条号> vid=<id>`：**补丁自己查表**得到的判定（VoiceOfRec）
  · `observed_native.tsv` 里的 PC 行：**引擎 PlayChannel 真值**

输出 `_analysis\quiz7\verdict_diff.tsv`：
  chap  rec  rec2_vid  pc_vid  verdict   text
  verdict = match / DIFF / pc_only / rec2_only / rec2_empty

用法：python _analysis\_q7_diff_verdict.py [日志路径]
"""
import csv
import os
import re
import sys
from collections import Counter

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ7 = os.path.join(ROOT, "_analysis", "quiz7")
TSV = os.path.join(QUIZ7, "observed_native.tsv")
OUT = os.path.join(QUIZ7, "verdict_diff.tsv")
LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")
ID_RE = re.compile(r"^[a-z]{2}[0-9]{7,8}$")     # ka070001 / m1040045 都见过
REC_RE = re.compile(r"chap=(\d+) rec=(\d+) vid=(\S+)")


def main():
    log = sys.argv[1] if len(sys.argv) > 1 else LOG
    rec2 = {}      # (chap,rec) -> vid（取第一条非 '-' 的）
    n_rec2 = 0
    with open(log, "rb") as f:
        for raw in f:
            if b"\tREC2\t" not in raw and b"\tREC2B\t" not in raw:
                continue
            try:
                ln = raw.decode("utf-8", "replace")
            except Exception:                        # noqa: BLE001
                continue
            if "\tREC2\t" not in ln and "\tREC2B\t" not in ln:
                continue
            m = REC_RE.search(ln)
            if not m:
                continue
            n_rec2 += 1
            chap, rec, vid = int(m.group(1)), int(m.group(2)), m.group(3)
            if vid == "-":
                continue
            rec2.setdefault((chap, rec), vid)
    print("日志里 REC2 行 %d，带 vid 的唯一 (章,条号) = %d" % (n_rec2, len(rec2)))

    truth = {}     # (chap,rec) -> (pc_vid, text)
    with open(TSV, encoding="utf-8") as f:
        rd = csv.reader(f, delimiter="\t")
        next(rd, None)
        for p in rd:
            if len(p) < 3 or not p[0].isdigit():
                continue
            truth[(int(p[0]), int(p[1]))] = (p[2], p[5] if len(p) > 5 else "")
    print("observed_native.tsv 的 (章,条号) = %d" % len(truth))

    keys = sorted(set(rec2) | set(truth))
    cnt = Counter()
    rows = []
    diffs = []
    for k in keys:
        rv = rec2.get(k)
        tv = truth.get(k, (None, ""))
        pv = tv[0]
        if rv and pv:
            verdict = "match" if rv == pv else "DIFF"
            if verdict == "DIFF":
                diffs.append((k[0], k[1], rv, pv, tv[1]))
        elif pv:
            verdict = "pc_only"
        elif rv:
            verdict = "rec2_only"
        else:
            verdict = "?"
        cnt[verdict] += 1
        rows.append((k[0], k[1], rv or "-", pv or "-", verdict,
                     (tv[1] or "").replace("\t", " ")))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("chap\trec\trec2_vid\tpc_vid\tverdict\ttext\n")
        for r in rows:
            f.write("%d\t%d\t%s\t%s\t%s\t%s\n" % r)

    print("\n=== 判定统计 ===")
    for k, v in cnt.most_common():
        print("  %-10s %d" % (k, v))
    print("\n写出 %s" % OUT)
    if diffs:
        print("\nDIFF 前 20 条（补丁判定 vs 引擎真值）:")
        for d in diffs[:20]:
            print("  chap=%-4d rec=%-5d 表=%-10s 引擎=%-10s %s" % d)


main()
