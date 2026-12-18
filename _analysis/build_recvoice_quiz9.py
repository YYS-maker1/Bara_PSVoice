# -*- coding: utf-8 -*-
"""build_recvoice_quiz9.py — 按 quiz9 标准答案重建 JPVoice.recvoice。

规则（和 2026-12-17 确认的一致）：
  · 同一 (章, rec) 只要有一处填了，就取那一处填的语音 ID；
  · 同一 rec 出现多个不同的已填语音 ID（rec 冲突）→ "-"（不放音）；
  · 同一 rec 同时出现在 X陵辱X使用 场景和非 X 场景（X 共享）→ "-"；
  · 一条已填都没有（全空）→ "-"；
  · quiz9 可填集合之外的旧 recvoice 条目原样保留。

输入：
  _analysis/quiz9/prefill.tsv         （pc_no / rec / scene）
  _answer/quiz9/scene9_*.tsv          （标准答案，只读无 " (" 后缀的当前文件）
  发布/v1.3.3/JPVoice.recvoice        （旧基线：提供 quiz9 未覆盖的键）

用法：
  python _analysis/build_recvoice_quiz9.py --out _analysis\\_rv_new.tsv
  python _analysis/build_recvoice_quiz9.py                 # 写根目录 JPVoice.recvoice
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREFILL = os.path.join(ROOT, "_analysis", "quiz9", "prefill.tsv")
ANS_DIR = os.path.join(ROOT, "_answer", "quiz9")
BASELINE = os.path.join(ROOT, "发布", "v1.3.3", "JPVoice.recvoice")
OUT_DEFAULT = os.path.join(ROOT, "JPVoice.recvoice")
X_RE = re.compile(r"^[^\s（(]+陵辱[^\s（(]+使用")

HEADER = ("# JPVoice.recvoice — quiz9 标准答案 + v1.3.8 native 屏蔽："
          "混合=已填；rec冲突=-；X共享=-；全空=-；native PC 行=-；quiz9 未覆盖的旧条目保留")


def read_answers():
    out = {}
    for fn in sorted(os.listdir(ANS_DIR)):
        if not fn.startswith("scene9_") or not fn.endswith(".tsv") or " (" in fn:
            continue
        p = os.path.join(ANS_DIR, fn)
        rows = {}
        with open(p, encoding="utf-8") as f:
            header = f.readline().rstrip("\n").split("\t")
            if "chapter" not in header:
                continue
            for line in f:
                a = line.rstrip("\n").split("\t")
                if len(a) < 11 or not a[3].isdigit():
                    continue
                rows[int(a[3])] = (a[5].strip(), a[7].strip())
        if not rows:
            continue
        with open(p, encoding="utf-8") as f:
            first = f.readline().rstrip("\n").split("\t")
            second = f.readline().rstrip("\n").split("\t")
        ch = second[0] if second else ""
        if ch:
            out[ch] = rows
            print("answer %-5s rows=%d filled=%d" % (
                ch, len(rows), sum(1 for v in rows.values() if v[0] and v[1])))
    return out


def read_baseline(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            a = line.rstrip("\n").split("\t")
            if len(a) >= 3 and a[0].isdigit() and a[1].isdigit():
                out[(int(a[0]), int(a[1]))] = a[2]
    return out


def read_native_vids():
    """quiz9 页面里 native=true 的 PC 原生语音 ID 集合。

    这些行本来就由引擎自己的原生通道播放，补丁不应该再给它们写 pz 语音/♪。
    只按 nvid 匹配时，极少数非 native 行也可能选到同一个 ID（16 个），所以
    下面只屏蔽 **不在 quiz9 答题集合(prefill)** 里的键；答题集合内的键一律
    保留 quiz9 答案的映射。
    """
    native = set()
    for p in glob.glob(os.path.join(ROOT, "_analysis", "quiz9", "*.html")):
        try:
            s = open(p, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"const DATA = (\{.*?\});", s, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        for r in d.get("pc", []):
            if r.get("native") and r.get("nvid"):
                native.add(r["nvid"])
    return native


def read_groups(answers):
    groups = defaultdict(list)
    with open(PREFILL, encoding="utf-8") as f:
        f.readline()
        for line in f:
            a = line.rstrip("\n").split("\t")
            if len(a) < 4 or not a[3].isdigit():
                continue
            label = a[0]
            ch = 1000 if label == "op" else int(label)
            rec = int(a[3])
            pcn = int(a[2])
            ans = answers.get(label, {}).get(pcn)
            if ans is None:
                raise SystemExit("prefill row has no answer: %s pc_no=%s" % (label, pcn))
            num, vid = ans
            filled = bool(num and vid)
            groups[(ch, rec)].append({
                "label": label, "scene": a[1], "pc_no": pcn,
                "filled": filled, "vid": vid,
                "x": bool(X_RE.match(a[1] or "")),
            })
    return groups


def classify(groups):
    new = {}
    counts = defaultdict(int)
    for key, occ in groups.items():
        x = any(o["x"] for o in occ) and any(not o["x"] for o in occ)
        vids = [o["vid"] for o in occ if o["filled"]]

        # X 共享优先于其它规则
        if x:
            vid = "-"
            cat = "x_shared"
        elif len(set(vids)) > 1:
            vid = "-"
            cat = "rec_conflict"
        elif len(set(vids)) == 1:
            vid = vids[0]
            cat = "unique_or_mixed"
            counts["mixed" if any(not o["filled"] for o in occ) else "unique"] += 1
        else:
            vid = "-"
            cat = "all_blank"

        if cat != "unique_or_mixed":
            counts[cat] += 1
        new[key] = vid
    return new, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--baseline", default=BASELINE)
    args = ap.parse_args()

    answers = read_answers()
    groups = read_groups(answers)
    baseline = read_baseline(args.baseline)
    new_quiz, counts = classify(groups)

    out = dict(baseline)
    out.update(new_quiz)

    # v1.3.8：native PC 语音行只留在引擎原生通道；补丁侧记为 "-"（识别到但不播、
    # 不写 pz/♪）。quiz9 答题集合内的键即使 vid 与某个 native nvid 相同，也保护
    # 不动（那是非 native 行选到了同 ID）。
    native_vids = read_native_vids()
    prefill_keys = set(groups)
    masked = []
    protected = []
    for key, vid in list(out.items()):
        if vid in native_vids:
            if key in prefill_keys:
                protected.append((key, vid))
            else:
                out[key] = "-"
                masked.append((key, vid))
    rows = sorted(out.items())

    print("quiz9 keys=%d  prefill rows=%d  baseline rows=%d  output rows=%d"
          % (len(groups), sum(len(v) for v in groups.values()),
             len(baseline), len(rows)))
    print("categories:", dict(sorted(counts.items())))
    print("native vids=%d  native-masked=%d  answer-set protected=%d"
          % (len(native_vids), len(masked), len(protected)))
    print("target 105/3141 ->", out.get((105, 3141)))
    print("native examples:", masked[:5])
    print("protected examples:", protected[:5])

    # 当前根目录文件的差异（如果存在）
    if os.path.exists(OUT_DEFAULT):
        cur = read_baseline(OUT_DEFAULT)
        diff = [(k, cur.get(k), out.get(k)) for k in sorted(set(cur) | set(out))
                if cur.get(k) != out.get(k)]
        print("diff vs current %s: %d" % (OUT_DEFAULT, len(diff)))
        for d in diff[:30]:
            print("  DIFF", d)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER + "\n")
        for (ch, rec), vid in rows:
            f.write("%d\t%d\t%s\n" % (ch, rec, vid))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
