"""eval_chapters.py — 全章节离线验证：喂「屏幕行」给 JPVoice.dll，统计匹配对不对。

做法：把 vmc_pairs.tsv 里某章的台词按「游戏会显示的行」切好喂给 JVTest，
DLL 只记日志（AV-DRY / AV-PLAY / AV-PC / AV-AMBIG / AV-NOIDX）。
再把日志里的「实际匹配到的 ID 序列」与「剧本应有的 ID 序列」做序列对齐，
得到 命中率 / 误配率 / 漏配位置。

用法: eval_chapters.py [章 ...]     默认全部 17 章
"""
import sys, os, re, json, subprocess, difflib, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
GAME = ROOT
JVTEST = os.path.join(GAME, "JVTest.exe")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
EVAL = os.path.join(A, "eval")

NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}$")
MARKER = re.compile(r"^(bg|ta|ev)")


def load_rows():
    rows = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        rows[p[0]].append((int(p[1]), p[4], p[6].replace("\\n", "\n")))
    for k in rows:
        rows[k].sort()
    return rows


def build_feed(recs, drop_markers=True):
    """-> (feed_lines, expected)  expected = [(rec, id)] 只含有 ID 的记录"""
    feed, expect = [], []
    for rec, vid, text in recs:
        parts = [x.rstrip() for x in text.split("\n")]
        parts = [x for x in parts if x.strip()]
        if parts and NAME.fullmatch(parts[0].strip()):
            parts = parts[1:]
        if drop_markers:
            parts = [x for x in parts if not MARKER.match(x.strip())]
        if not parts:
            continue
        feed.extend(parts)
        if vid:
            expect.append((rec, vid))
    return feed, expect


def run_chapter(tag, feed, chapter=None):
    os.makedirs(EVAL, exist_ok=True)
    fp = os.path.join(EVAL, "feed_%s.txt" % tag)
    with open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(feed) + "\n")
    # never lose a real play-through log to a test run
    if os.path.exists(LOG):
        keep = os.path.join(EVAL, "logs")
        os.makedirs(keep, exist_ok=True)
        import shutil, time as _t
        shutil.copy2(LOG, os.path.join(keep, "session-%s.log" % _t.strftime("%Y%m%d-%H%M%S")))
        os.remove(LOG)
    cmd = [JVTEST]
    if chapter:
        cmd += ["-c", str(chapter)]
    cmd.append(fp)
    r = subprocess.run(cmd, cwd=GAME, capture_output=True)
    played, ambig, stats = [], 0, collections.Counter()
    if not os.path.exists(LOG):
        return played, 0, stats
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if not line or line[0] == "#":
            continue
        f = line.rstrip("\r\n").split("\t")
        if len(f) < 4:
            continue
        kind, arg, ident = f[1], f[2], f[3]
        stats[kind] += 1
        if kind in ("AV-DRY", "AV-PLAY", "AV-PC", "AV-NOIDX"):
            played.append(ident)
        elif kind == "AV-AMBIG":
            ambig += 1
    return played, ambig, stats


def main():
    rows = load_rows()
    tags = sys.argv[1:] or sorted(rows.keys())
    total = collections.Counter()
    report = []
    for tag in tags:
        feed, expect = build_feed(rows[tag])
        exp_ids = [e[1] for e in expect]
        played, ambig, stats = run_chapter(tag, feed, chapter=int(tag))
        sm = difflib.SequenceMatcher(a=exp_ids, b=played, autojunk=False)
        matched = sum(bl.size for bl in sm.get_matching_blocks())
        n_exp, n_play = len(exp_ids), len(played)
        miss = n_exp - matched
        extra = n_play - matched
        rec = dict(tag=tag, lines=len(feed), records=len(rows[tag]), expected=n_exp,
                   played=n_play, matched=matched, missed=miss, extra=extra,
                   recall=matched / max(n_exp, 1), precision=matched / max(n_play, 1),
                   ambig=ambig, pc=stats.get("AV-PC", 0), noidx=stats.get("AV-NOIDX", 0))
        report.append(rec)
        total["expected"] += n_exp
        total["played"] += n_play
        total["matched"] += matched
        total["ambig"] += ambig
        total["records"] += len(rows[tag])
        print("%s  行%5d  记录%5d  应有%5d  实播%5d  对%5d  漏%4d  多%4d  召回%6.2f%%  精确%6.2f%%  AMBIG %d"
              % (tag, rec["lines"], rec["records"], n_exp, n_play, matched, miss, extra,
                 100 * rec["recall"], 100 * rec["precision"], ambig), flush=True)
        # 记录漏掉的样例（供后面看原因）
        rec["miss_samples"] = [(i, exp_ids[i]) for i in range(min(len(exp_ids), 4000))
                               if i not in set()][:0]
        with open(os.path.join(EVAL, "miss_%s.txt" % tag), "w", encoding="utf-8") as f:
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op == "equal":
                    continue
                for i in range(i1, i2):
                    f.write("MISS\trec=%s\tid=%s\n" % (expect[i][0], exp_ids[i]))
                for j in range(j1, j2):
                    f.write("EXTRA\tid=%s\n" % played[j])

    n_exp = total["expected"]
    n_play = total["played"]
    n_m = total["matched"]
    print("\n合计: 应有 %d  实播 %d  对上 %d  召回 %.2f%%  精确 %.2f%%  AMBIG %d"
          % (n_exp, n_play, n_m, 100 * n_m / max(n_exp, 1), 100 * n_m / max(n_play, 1), total["ambig"]))
    with open(os.path.join(EVAL, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
