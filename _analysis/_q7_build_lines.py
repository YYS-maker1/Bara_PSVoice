r"""_q7_build_lines.py —— 把 482 个逐场留档（scenes\gNN_sMMM.tsv）解析成**句子级台账**。

每场留档里的事件（按时间）：
    CMPTXT a4=415  说话人名（独立一层）
    CMPTXT a4=465/497/529  正文首行 / 折行（同一句可能分多帧、k=1..3 渐进显示）
    REC2 chap=.. rec=.. vid=.. k=..   章/条号 + 补丁判定
    PC <id>        引擎自己播的原生语音（真值）
    AV-DRY <id>    补丁本来要自播的（= PS2 有、PC 没有）

本脚本按 (chap, rec) 聚合：
  · 正文片段按出现顺序拼起来（k=2/3 只是"第一行/第二行…"逐步显示，不重复计）
  · 说话人取该记录里 a4=415 的文字（没有就是旁白）
  · PC 用 (chap,rec) 去 observed_native.tsv 里取真值（driver 已经配好了）
  · AV-DRY 直接记在本文件里

输出 `_analysis\quiz7\lines_all.tsv`：
    chap  rec  speaker  text  pc_vid  avdry_vid  n_scenes  scenes
"""
import csv
import glob
import json
import os
import re
from collections import defaultdict

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ7 = os.path.join(ROOT, "_analysis", "quiz7")
SCENES = os.path.join(QUIZ7, "scenes")
OUT = os.path.join(QUIZ7, "lines_all.tsv")

REC_RE = re.compile(r"chap=(\d+) rec=(\d+) vid=(\S+)")


def main():
    # PC 真值（driver 已经配好 PC→REC2）
    pc = {}
    for r in list(csv.reader(open(os.path.join(QUIZ7, "observed_native.tsv"), encoding="utf-8"),
                              delimiter="\t"))[1:]:
        if len(r) >= 3 and r[0].isdigit():
            pc[(int(r[0]), int(r[1]))] = r[2]

    recs = defaultdict(lambda: {"speaker": "", "parts": [], "seen": set(),
                                "avdry": "", "scenes": set()})
    n_files = 0
    for f in sorted(glob.glob(os.path.join(SCENES, "*.tsv"))):
        n_files += 1
        meta = open(f, encoding="utf-8").readline()
        m = re.search(r"gid=(\d+) idx=(\d+)", meta)
        tag = "g%02d_s%03d" % (int(m.group(1)), int(m.group(2))) if m else os.path.basename(f)
        pending = []                                   # (a4, text)
        cur = None                                     # (chap,rec)
        for line in open(f, encoding="utf-8"):
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 3 or p[0] == "t":
                continue
            kind = p[1]
            if kind == "CMPTXT":
                a4 = p[2]
                txt = p[3] if len(p) > 3 else ""
                pending.append((a4, txt))
            elif kind == "REC2":
                mm = REC_RE.search(p[3] if len(p) > 3 else "")
                if not mm:
                    pending = []
                    continue
                key = (int(mm.group(1)), int(mm.group(2)))
                d = recs[key]
                d["scenes"].add(tag)
                for (a4, txt) in pending:
                    if a4 == "415":
                        if txt.strip():
                            d["speaker"] = txt.strip()
                    elif a4.isdigit() and int(a4) >= 465:
                        t = txt.strip()
                        if t and t not in d["seen"]:
                            d["seen"].add(t)
                            d["parts"].append(t)
                    # a4<400 的（列表标签）在留档时已被过滤
                pending = []
                cur = key
            elif kind == "AV-DRY":
                if cur is not None:
                    recs[cur]["avdry"] = p[3].strip() if len(p) > 3 else ""

    rows = []
    for (chap, rec) in sorted(recs):
        d = recs[(chap, rec)]
        text = "".join(d["parts"])
        rows.append((chap, rec, d["speaker"], text, pc.get((chap, rec), ""),
                     d["avdry"], len(d["scenes"]), ",".join(sorted(d["scenes"]))))

    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("chap\trec\tspeaker\ttext\tpc_vid\tavdry_vid\tn_scenes\tscenes\n")
        for r in rows:
            f.write("%d\t%d\t%s\t%s\t%s\t%s\t%d\t%s\n"
                    % (r[0], r[1], r[2], r[3].replace("\t", " "), r[4], r[5], r[6], r[7]))
    os.replace(tmp, OUT)

    n_pc = sum(1 for r in rows if r[4])
    n_ad = sum(1 for r in rows if r[5])
    n_spk = sum(1 for r in rows if r[2])
    n_txt = sum(1 for r in rows if r[3])
    print("留档文件 %d 个 → 唯一 (章,条号) %d 条" % (n_files, len(rows)))
    print("  有正文 %d；有说话人 %d；有 PC 真值 %d；有 AV-DRY %d" % (n_txt, n_spk, n_pc, n_ad))
    print("写出 %s" % OUT)


main()
