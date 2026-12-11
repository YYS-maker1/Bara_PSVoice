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


def flat(s):
    return (s or "").replace("\u23ce", "").replace("\n", "").replace("\r", "") \
                    .replace("\u3000", "").replace(" ", "")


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
    # 与问卷页保持一致：问卷用的是**严格**原生判定（quiz_full.py 里没加 loose），
    # 这里用 loose 会多判出一批"原生"，把用户明明填了的行丢掉。
    nat = qb.native_map(ch, units, tab)
    nat_by_text = {}
    for i, nvid in nat.items():
        if 0 <= i < len(units):
            nat_by_text.setdefault(flat(units[i]["text"]), nvid)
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
    drift = 0
    for line in recs:
        p = line.split("\t")
        if len(p) < 6 or p[0] == "chapter":
            continue
        num = p[5].strip()
        if not num:
            continue
        filled += 1
        # PC 原生语音：先按序号对，序号和台词对不上时按台词文本找
        # （问卷重排过序号就会漂，不能只信位置）
        pc_txt = flat(p[4])
        nv = None
        try:
            idx = int(p[3]) - 1
            if 0 <= idx < len(units) and flat(units[idx]["text"]) == pc_txt:
                nv = nat.get(idx)
            else:
                nv = nat_by_text.get(pc_txt)
        except Exception:
            nv = nat_by_text.get(pc_txt)
        if nv:
            skip_native += 1
            continue
        # spt 里有些记录是「\n+旁白（引号被换行切掉了），问卷会把它们当成台词行。
        # 它们不该有语音：填了也只是让旁白冒出一句无关的录音。
        _pt = p[4].replace("\u23ce", "\n")
        if _pt.startswith("「\n") and "「" not in _pt[2:]:
            continue
        # 一条答案的语音，以问卷导出时记下的 ps_rec/ps_vid 为准：那就是用户
        # 点选时看到的那一句。只有导出没记下来时，才用编号回查问卷页面
        # （编号可能是整章数字，也可能是分场景的字母编号）。
        r = byn.get(num)
        rec, vid, text = (str(r["rec"]), r["vid"], r["text"]) if r else ("", "", "")
        tsv_rec = p[6].strip() if len(p) > 6 else ""
        tsv_vid = p[7].strip() if len(p) > 7 else ""
        tsv_txt = p[8].replace("\u23ce", "").replace("\n", "") if len(p) > 8 else ""
        if tsv_rec and tsv_vid:
            if rec and (rec != tsv_rec or vid != tsv_vid):
                drift += 1
            rec, vid = tsv_rec, tsv_vid
            if tsv_txt:
                text = tsv_txt
        if not rec or not vid:
            miss += 1
            continue
        row = [p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else "", p[3], p[4].replace("\u23ce", ""),
               num, rec, vid, text.replace("\n", "⏎"), "1",
               p[10] if len(p) > 10 else ""]
        out.append("\t".join(x.replace("\t", " ") for x in row))
    tmp = os.path.join(A, "_apply_%s.tsv" % ch)
    open(tmp, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print("答案 %d 行（填了 %d），跳过原生语音 %d 条，编号查不到 %d 条，按导出内容纠正 %d 条 → 生成 %s"
          % (len(recs) - 1, filled, skip_native, miss, drift, os.path.basename(tmp)))
    # 只做"按位置补一条"，不翻动 play=0：问卷里 state=map 的行本来就带预填值，
    # 用户把它抄一遍不等于那行没有原生语音（0104/0105 等章有几百条这种）。
    cmd = [sys.executable, os.path.join(A, "apply_scene_map.py"), ch, tmp]
    if dry:
        cmd.append("--dry")
    subprocess.run(cmd, cwd=ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())


