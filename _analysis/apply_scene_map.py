"""apply_scene_map.py — 把问卷答案（scene_<章>.tsv）落进 JPVoice.map。

规则：
  key   = PC 台词去掉换行/空格/破折号变体后的归一化文本（与现有 map 同一套）
  每条台词写两个 key：`说话人+正文` 和 `正文`（现有 map 就是这么成对写的）
  play  = 1（= 让引擎播 PS2 语音）；如果同 key 已存在且 play=0（说明 PC 原生有语音），保持不动
  章    = 去掉前导 0（0103 -> 103）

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
    touched = set()          # 同一 key 在本次答案里出现多次时，以**先出现**的为准
    for r in rows:
        body = norm_key(r["text"])
        if not body or not r["vid"] or not r["rec"]:
            continue
        keys = [body]
        if r["spk"]:
            keys.append(norm_key(r["spk"] + r["text"]))
        val = "%s\t1\t%s\t%s" % (r["vid"], chcol, r["rec"])
        for k in dict.fromkeys(keys):
            if k in touched:
                skip_dup += 1
                continue
            touched.add(k)
            hit = None
            for i in idx.get(k, []):
                op = lines[i].split("\t")
                if len(op) >= 4 and op[3] == chcol:
                    hit = i
                    break
            if hit is None:
                lines.append("%s\t%s" % (k, val))
                idx[k].append(len(lines) - 1)
                add += 1
                changed.append(("+", k, "", val))
                continue
            op = lines[hit].split("\t")
            if len(op) >= 3 and op[2] == "0":
                skip_native += 1
                continue
            if len(op) >= 2 and op[1] == r["vid"]:
                # 同一个语音 ID 只是 rec 不同：不折腾，保留原来的（同一段录音，避免把秩序搞乱）
                skip_same += 1
                continue
            if lines[hit] == "%s\t%s" % (k, val):
                skip_same += 1
                continue
            lines[hit] = "%s\t%s" % (k, val)
            upd += 1
            changed.append(("~", k, "\t".join(op[1:]), val))

    print("答案行 %d：新增 %d，更新 %d，已相同 %d，跳过(PC 原生有语音) %d，跳过(同 key 重复出现) %d"
          % (len(rows), add, upd, skip_same, skip_native, skip_dup))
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

