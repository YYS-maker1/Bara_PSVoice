r"""_q7_status.py —— 汇总成 quiz7 的三态台账（给页面用）。

输入
----
  JPVoice.recs                     全量 (章,条号) 数 42203（问卷缺句要注意：见文档）
  _analysis\quiz7\lines_all.tsv    第二轮逐场留档拼出来的句子级台账（文本/说话人/PC/AV-DRY）
  _analysis\quiz7\observed_native.tsv  引擎 PC 真值（两轮累计）

三态
----
  native   实机 PC 响了 → 原生语音，native_id 就是引擎真播的 id
  novoice  回放里放到过、但 PC 没响 → 这一行没有原生语音（要填）
  unknown  这轮回放没覆盖到

输出 `_analysis\quiz7\quiz7_status.tsv`：
    chap rec state native_id speaker text recs_text avdry_id
"""
import csv
import os

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ7 = os.path.join(ROOT, "_analysis", "quiz7")
OUT = os.path.join(QUIZ7, "quiz7_status.tsv")


def main():
    # recs 全量
    recs = {}
    for l in open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8", errors="replace"):
        if l.startswith("#"):
            continue
        p = l.rstrip("\n").split("\t")
        if len(p) >= 3 and p[0].isdigit():
            recs.setdefault((int(p[0]), int(p[1])), p[2])

    # PC 真值
    pc = {}
    for r in list(csv.reader(open(os.path.join(QUIZ7, "observed_native.tsv"), encoding="utf-8"),
                              delimiter="\t"))[1:]:
        if len(r) >= 3 and r[0].isdigit():
            pc[(int(r[0]), int(r[1]))] = r[2]

    # 留档台账
    seen = {}
    for r in list(csv.reader(open(os.path.join(QUIZ7, "lines_all.tsv"), encoding="utf-8"),
                              delimiter="\t"))[1:]:
        seen[(int(r[0]), int(r[1]))] = r

    keys = sorted(set(recs) | set(seen) | set(pc))
    rows = []
    cnt = {"native": 0, "novoice": 0, "unknown": 0}
    for k in keys:
        if k in pc:
            state = "native"
        elif k in seen:
            state = "novoice"
        else:
            state = "unknown"
        cnt[state] += 1
        s = seen.get(k)
        rows.append((k[0], k[1], state, pc.get(k, ""),
                     s[2] if s else "", s[3] if s else "",
                     recs.get(k, "").replace("\t", " "),
                     s[5] if s else ""))

    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("chap\trec\tstate\tnative_id\tspeaker\ttext\trecs_text\tavdry_id\n")
        for r in rows:
            f.write("%d\t%d\t%s\t%s\t%s\t%s\t%s\t%s\n" % r)
    os.replace(tmp, OUT)
    print("台账 %d 行 → %s" % (len(rows), OUT))
    for k in ("native", "novoice", "unknown"):
        print("  %-8s %d" % (k, cnt[k]))


main()
