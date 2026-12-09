"""apply_from_quiz.py — 用整章问卷（quiz3/<章>.html）的编号表，把答案 TSV 补成
apply_scene_map 需要的格式（带 ps_rec / ps_vid），再交给它写进 JPVoice.map。

问卷导出的 TSV 里 ps_rec/ps_vid 可能是空的（旧版导出的 bug），所以这里按编号反查。

用法: python _analysis/apply_from_quiz.py 0102 "_answer/scene_0102 (1).tsv" [--dry]
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = qb.A
ROOT = qb.ROOT


def load_quiz(ch):
    p = os.path.join(A, "quiz3", "%s.html" % ch)
    h = open(p, encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});", h, re.S).group(1))
    return {str(r["n"]): r for r in d["ps"] if r.get("n")}


def main():
    ch = sys.argv[1]
    src = sys.argv[2]
    dry = "--dry" in sys.argv
    byn = load_quiz(ch)
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    units = qb.pc_units(ch, names)
    nat = qb.native_map(ch, units, tab, loose=True)   # PC 本来就有语音的行
    raw = open(src, encoding="utf-8").read().split("\n")
    recs, cur = [], None
    for line in raw:
        if re.match(r"^\d{4}\t", line):
            if cur is not None:
                recs.append(cur)
            cur = line
        elif cur is not None:
            cur += "\n" + line
    if cur is not None:
        recs.append(cur)

    out = ["chapter\tscene\tpair\tpc_no\tpc_text\tps_num\tps_rec\tps_vid\tps_text\tscore\tspeaker"]
    miss = 0
    skip_native = 0
    filled = 0
    for line in recs:
        p = line.split("\t")
        if len(p) < 6 or p[0] == "chapter":
            continue
        num = p[5].strip()
        if not num:
            continue
        filled += 1
        try:
            if int(p[3]) - 1 in nat:
                skip_native += 1
                continue
        except Exception:
            pass
        r = byn.get(num)
        if not r:
            miss += 1
            continue
        row = [p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else "", p[3], p[4].replace("\u23ce", ""),
               num, str(r["rec"]), r["vid"], r["text"].replace("\n", "⏎"), "1",
               p[10] if len(p) > 10 else ""]
        out.append("\t".join(x.replace("\t", " ") for x in row))
    tmp = os.path.join(A, "_apply_%s.tsv" % ch)
    open(tmp, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print("答案 %d 行（填了 %d），跳过原生语音 %d 条，编号查不到 %d 条 → 生成 %s" % (len(recs) - 1, filled, skip_native, miss, os.path.basename(tmp)))
    cmd = [sys.executable, os.path.join(A, "apply_scene_map.py"), ch, tmp]
    if dry:
        cmd.append("--dry")
    subprocess.run(cmd, cwd=ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())


