"""用真实屏幕日志校准匹配器：模拟「累积显示行 -> 前缀匹配 map -> 选 ID」"""
import sys, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"

def norm(s):
    s = s.replace("\u3000", "").replace(" ", "").replace("\t", "")
    return s.strip()

entries = []   # (key, id, dur, file)
dur = {}
for line in open(A + r"\id_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3 and p[2] and p[2] != "seconds":
        dur[p[0]] = float(p[2])
vmf = open(A + r"\vmc_pairs.tsv", encoding="utf-8")
for line in vmf:
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] == "file":
        continue
    f, vid, text = p[0], p[4], p[6].replace("\\n", "\n")
    if not vid:
        continue
    # 全文本 + 去掉说话人名的正文，两种 key
    full = norm(text)
    body = full
    m = re.match(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)", full)
    if m:
        body = full[m.end():]
    for k in {full, body}:
        if k:
            entries.append((k, vid, f))

print(f"map 条目 {len(entries)}")
idx = collections.defaultdict(list)
for k, vid, f in entries:
    idx[k].append((vid, f))

# 真实屏幕日志里的台词行（去掉 CG 乱码行）
lines = [
    "光伸はいるだろうか。",
    "要は教室をのぞき込んだが、彼の姿はどこにも見えな",
    "い。",
    "要がきょろきょろとしていることに気付いて、学生の",
    "一人が話しかけてきた。",
]

acc = ""
print("\n--- 模拟匹配 ---")
for L in lines:
    n = norm(L)
    if not n:
        continue
    cand = acc + n
    hit = [(k, v) for k, vid, f in entries if k.startswith(cand)] if len(cand) >= 4 else []
    if hit:
        acc = cand
        print(f"  累积 {len(cand)} 字 -> 候选 {len(hit)}  {acc[:30]!r}")
        ids = {v[0] for v in hit}
        if len(ids) == 1 and acc in idx:
            v = hit[0][1]
            print(f"      唯一候选 id={v[0]} file={v[1]} dur={dur.get(v[0])}")
    else:
        acc = n
        hit = [(k, v) for k, vid, f in entries if k.startswith(n)] if len(n) >= 4 else []
        print(f"  重开 {n[:24]!r} -> 候选 {len(hit)}")
        if len(hit) == 1:
            v = hit[0][1]
            print(f"      唯一候选 id={v[0]} dur={dur.get(v[0])}")

# 关键检验：这些句子在 map 里存在吗
print("\n--- 直接查这 5 句 ---")
for L in lines:
    n = norm(L)
    ex = idx.get(n)
    pre = [(k, v) for k, vid, f in entries if k.startswith(n)]
    print(f"  {n[:28]!r:<32} 精确={ex}  前缀命中={len(pre)}")
