"""gen_map.py：生成运行时文件
  JPVoice.map : UTF-8, 每行 key<TAB>id<TAB>play   (key 已归一化: 去空格/换行/全角空格)
  JPVoice.idx : 每行 id<TAB>AFS条目号            (音频文件 <条目号:05d>.ogg)
"""
import sys, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
OUTMAP = r"D:\Cyc Rose\Bara_re\JPVoice.map"
OUTIDX = r"D:\Cyc Rose\Bara_re\JPVoice.idx"

idx = {}
for line in open(A + r"\id_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3 and p[1].isdigit():
        idx[p[0]] = int(p[1])


# only the "soft" dash family is dropped: the remake trimmed these ("――") from
# lines, and one dash used to make a whole line unmatchable.  Brackets and ！？…
# are kept - 「先生」 and 「先生！」 are different recordings.
PUNCT = set("‐—―－")


def strip_punct(s):
    return "".join(c for c in s if c not in PUNCT)


def norm(s):
    s = s.replace("\u3000", "").replace(" ", "").replace("\t", "").replace("\r", "").replace("\n", "")
    # the 2023 remake dropped or changed decorative punctuation ("――", "！", "…"),
    # so both sides are compared without it - otherwise one dash makes the whole
    # line unmatchable
    return strip_punct(s)


NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)")

rows = []
seen = set()
for line in open(A + r"\jpvoice_map.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 9 or p[0] == "file":
        continue
    f, vid, pc, name, key, text = p[0], p[3], p[5], p[6], p[7], p[8]
    rec = p[1]
    if not vid:
        continue
    full = norm(text.replace("\\n", ""))
    # the speaker-name prefix is found on the RAW text: the quote mark it keys on
    # is gone once punctuation is stripped
    body = full
    m = NAME.match(text.replace("\\n", ""))
    if m:
        body = norm(text.replace("\\n", "")[m.end():])
    for k in (full, body):
        if len(k) < 2:
            continue
        t = (k, vid, 0 if pc == "1" else 1, int(f), int(rec))
        if t in seen:
            continue
        seen.add(t)
        rows.append(t)

# 附加剧本（file=-1）的条目只在"这个文本没有任何章本地条目用过"时才保留，
# 否则像「…………」这种通用句会把该章自己的匹配抢走
local_keys = {r[0] for r in rows if r[3] >= 0}
before = len(rows)
rows = [r for r in rows if r[3] >= 0 or r[0] not in local_keys]
print(f"附加剧本条目: {before - len(rows)} 条因与章内文本重复被丢弃，剩 {len(rows) - sum(1 for r in rows if r[3] >= 0)} 条")

print(f"map 条目 {len(rows)}  涉及 ID {len({r[1] for r in rows})}")
# 同 key 多 ID 的情况
byk = collections.defaultdict(set)
for r in rows:
    byk[r[0]].add(r[1])
amb = {k: v for k, v in byk.items() if len(v) > 1}
print(f"同 key 对应多个不同 ID 的: {len(amb)} 个（例: {list(amb.items())[:2]}）")

with open(OUTMAP, "w", encoding="utf-8", newline="\n") as f:
    for k, v, pl, fi, rc in rows:
        f.write(f"{k}\t{v}\t{pl}\t{fi}\t{rc}\n")
print("写出", OUTMAP)

with open(OUTIDX, "w", encoding="utf-8", newline="\n") as f:
    for i in sorted(idx):
        f.write(f"{i}\t{idx[i]}\n")
print("写出", OUTIDX, len(idx), "条")

gaps = [r for r in rows if r[2] == 1]
print(f"可补配音的 map 条目: {len(gaps)}  唯一 ID {len({r[1] for r in gaps})}")
