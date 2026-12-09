"""apply_scene_map.py — 把问卷答案（scene_<章>.tsv）落进 JPVoice.map。

规则：
  key   = PC 台词去掉换行/空格/破折号变体后的归一化文本（与现有 map 同一套）
          注意：只认**台词本身**，问卷里它被分到哪个场景不参与判断。
  每条台词写两个 key：`说话人+正文` 和 `正文`（现有 map 就是这么成对写的）
  play  = 1（= 让引擎播 PS2 语音）；如果同 key 已存在且 play=0（说明 PC 原生有语音），保持不动
  章    = 去掉前导 0（0103 -> 103）
  重复  = 同一句话在本章出现多次、且各自有不同录音时，写多条同 key 记录；
          运行时按光标取"当前句之后最近的一条"，场景划分错了也不会串音。

用法:
  python _analysis/apply_scene_map.py 0103 <答案.tsv> --dry    # 只报告
  python _analysis/apply_scene_map.py 0103 <答案.tsv>          # 备份后写回 JPVoice.map
"""
import collections
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = qb.ROOT
MAP = os.path.join(ROOT, "JPVoice.map")
PUNCT = set("‐—―－")


def norm_key(s):
    s = (s or "").replace("\r\n", "").replace("\n", "").replace("\u23ce", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def read_answers(path):
    raw = open(path, encoding="utf-8").read().split("\n")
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
    out = []
    for line in recs:
        p = line.split("\t")
        if len(p) < 8 or p[0] == "chapter":
            continue
        num = p[5].strip()
        if not num:
            continue
        out.append({"ch": p[0], "scene": p[1], "no": int(p[3]), "text": p[4],
                    "rec": p[6].strip(), "vid": p[7].strip(),
                    "spk": p[10].strip() if len(p) > 10 else ""})
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    ch = sys.argv[1]
    ans_path = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None
    dry = "--dry" in sys.argv
    force = "--force" in sys.argv
    if not ans_path:
        print("用法: apply_scene_map.py <章> <答案.tsv> [--dry]")
        return 1

    rows = read_answers(ans_path)
    lines = open(MAP, encoding="utf-8").read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    idx = collections.defaultdict(list)          # key -> [行号]
    for i, line in enumerate(lines):
        idx[line.split("\t")[0]].append(i)
    chcol = str(int(ch))

    upd = add = skip_native = skip_same = skip_dup = 0
    changed = []
    for r in rows:
        body = norm_key(r["text"])
        if not body or not r["vid"] or not r["rec"]:
            continue
        keys = [body]
        if r["spk"]:
            keys.append(norm_key(r["spk"] + r["text"]))
        val = "%s\t1\t%s\t%s" % (r["vid"], chcol, r["rec"])
        for k in dict.fromkeys(keys):
            hits = idx.get(k, [])
            fields = [lines[i].split("\t") for i in hits]

            def same_chapter(f):
                try:
                    return int(f[3]) == int(chcol)
                except (IndexError, ValueError):
                    return False

            # 只有"本章同一个位置"的原生记录才拦。以前是"本章只要有一条 play=0 就
            # 整句不动"，结果把同一句话在别处的位置也一起压住了（0305 有 22 条：
            # PC404「え？」该配 rec 1016，而 map 里的原生记录在 rec 412，是另一处）。
            same = [i for i, f in zip(hits, fields)
                    if len(f) >= 5 and same_chapter(f) and f[1] == r["vid"] and f[4] == r["rec"]]
            if same and lines[same[0]].split("\t")[2] != "0":
                skip_same += 1
                continue
            same_pos = [i for i, f in zip(hits, fields)
                        if len(f) >= 5 and same_chapter(f) and f[4] == r["rec"]]
            if same_pos:
                if lines[same_pos[0]].split("\t")[2] == "0":
                    if not force:
                        # 该位置本来是 PC 原生语音：不覆盖、也不另加
                        skip_native += 1
                        continue
                    # 问卷页把这行当成"待填"（页面的原生判定是逐行的），
                    # 说明 map 里这个 play=0 是错的 —— 按用户填的改成补丁语音
                    lines[same_pos[0]] = "%s\t%s" % (k, val)
                    upd += 1
                    changed.append(("~", k, "\t".join(fields[hits.index(same_pos[0])][1:]), val))
                    continue
                lines[same_pos[0]] = "%s\t%s" % (k, val)
                upd += 1
                changed.append(("~", k, "\t".join(fields[hits.index(same_pos[0])][1:]), val))
                continue
            # 同一句话在本章另一个位置出现：map 允许多条同 key 记录，
            # 运行时按光标取"当前句之后最近的一条"，所以这里要**再加一条**。
            lines.append("%s\t%s" % (k, val))
            idx[k].append(len(lines) - 1)
            add += 1
            changed.append(("+", k, "", val))

    print("答案行 %d：新增 %d，更新 %d，已相同 %d，跳过(PC 原生有语音) %d"
          % (len(rows), add, upd, skip_same, skip_native))
    for op, k, o, v in changed[:12]:
        print("   %s %s\n       %s -> %s" % (op, k[:44], o, v))
    if dry:
        print("\n[dry] 没有写入")
        return 0
    bak = MAP + ".bak-scene-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(MAP, bak)
    open(MAP, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("\n已备份 %s\n写回 %s（%d 行）" % (os.path.basename(bak), MAP, len(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

