r"""make_review.py — 把运行时没匹配上的行，做成"待人工确认"清单。

输入: <游戏目录>\JPVoice.unmatched.tsv   (章节, 记录号, 屏幕文本)
输出: _analysis\待确认清单.md            可读清单（每行带 3 个最接近的语音候选）
      _analysis\unmatched_review.tsv     同样内容，最后一列留给人工填 ID

候选算法: 对 map 的每条键建 4 字（12 字节）颗粒倒排索引，
用共享颗粒数给候选打分（同章加权），取前 3。
"""
import sys, os, collections, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SRC = os.path.join(GAME, "JPVoice.unmatched.tsv")
MAP = os.path.join(GAME, "JPVoice.map")
OUT_MD = os.path.join(A, "待确认清单.md")
OUT_TSV = os.path.join(A, "unmatched_review.tsv")


def load_map():
    keys = []           # (key, id, chapter, rec)
    for line in open(MAP, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 5:
            continue
        keys.append((p[0], p[1], int(p[3]), int(p[4])))
    return keys


def grams(s, n=4):
    return {s[i:i + n] for i in range(0, max(0, len(s) - n + 1))}


def main():
    if not os.path.exists(SRC):
        print("没有 %s —— 先玩一段，游戏里出现没匹配上的台词就会自动记下来。" % SRC)
        return
    rows = []
    seen = set()
    for line in open(SRC, encoding="utf-8", errors="replace"):
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 3:
            continue
        ch, rec, text = p[0], p[1], p[2]
        if not text or text in seen:
            continue
        seen.add(text)
        rows.append((ch, rec, text))
    print("未匹配行 %d 条（去重后）" % len(rows))

    keys = load_map()
    print("map 键 %d 条" % len(keys))

    inv = collections.defaultdict(list)
    kgrams = []
    for i, (k, vid, ch, rec) in enumerate(keys):
        g = grams(k)
        kgrams.append(g)
        for x in g:
            inv[x].append(i)

    out_md = ["# 待人工确认的台词", "",
              "游戏里匹配不到语音的行。每行给出 3 个最接近的语音候选（按共享片段打分）。",
              "确认方式：在 `unmatched_review.tsv` 最后一列填上要用的语音 ID（或填 `-` 表示放弃）。", "",
              "| 章 | 屏幕文本 | 候选1 | 候选2 | 候选3 |",
              "|---|---|---|---|---|"]
    out_tsv = ["chapter\trec\ttext\tcand1_id\tcand1_key\tcand2_id\tcand2_key\tcand3_id\tcand3_key\tpick"]

    for ch, rec, text in rows:
        g = grams(text)
        cnt = collections.Counter()
        for x in g:
            for i in inv.get(x, ()):
                cnt[i] += 1
        scored = []
        for i, c in cnt.items():
            k, vid, kch, krec = keys[i]
            score = c * (2 if str(kch) == ch else 1)
            # 长度相近的优先（差太多多半不是同一句）
            score -= abs(len(k) - len(text)) / 200.0
            scored.append((score, i))
        scored.sort(reverse=True)
        cands = []
        for score, i in scored[:3]:
            k, vid, kch, krec = keys[i]
            cands.append((vid, k, kch, krec, score))
        def cell(c):
            return "`%s` %s" % (c[0], c[1][:34]) if c else ""
        out_md.append("| %s | %s | %s | %s | %s |" % (
            ch, text[:46],
            cell(cands[0] if len(cands) > 0 else None),
            cell(cands[1] if len(cands) > 1 else None),
            cell(cands[2] if len(cands) > 2 else None)))
        row = [ch, rec, text]
        for j in range(3):
            if j < len(cands):
                row += [cands[j][0], cands[j][1]]
            else:
                row += ["", ""]
        row.append("")
        out_tsv.append("\t".join(row))

    open(OUT_MD, "w", encoding="utf-8", newline="\n").write("\n".join(out_md) + "\n")
    open(OUT_TSV, "w", encoding="utf-8", newline="\n").write("\n".join(out_tsv) + "\n")
    print("写出", OUT_MD)
    print("写出", OUT_TSV)


main()
