"""build_map.py：生成正式映射表 jpvoice_map.tsv
列: file  rec  no  voice_id  seconds  pc_has  key(用于运行时文本匹配)  text
并把 voiceflag.tbl（PC 已配音的 7250 条）读进来做覆盖统计
"""
import sys, struct, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
ROOT = r"D:\Cyc Rose\Bara_re"

# ---- PC voiceflag.tbl ----
vf = set()
p = ROOT + r"\spt\voiceflag.tbl"
B = open(p, "rb").read()
print(f"voiceflag.tbl {len(B)} 字节, 头 {B[:16]!r}")
for i in range(0, len(B) - 15):
    pass
# 12 还是 16 字节记录？按 16 字节从头部之后扫
m = re.search(rb"VOICEFLAGANDNAME", B)
off = m.end() if m else 0
print(f"表头标记结束于 {off}")
rec = 16
n = (len(B) - off) // rec
for i in range(n):
    s = B[off + i*rec: off + (i+1)*rec]
    nm = s[0:8].rstrip(b"\x00").decode("cp932", "replace")
    if nm and re.fullmatch(r"[a-z0-9]{8}", nm):
        vf.add(nm)
print(f"PC 已配音 ID: {len(vf)}")

# ---- 时长 ----
dur = {}
for line in open(A + r"\id_dur.tsv", encoding="utf-8"):
    q = line.rstrip("\n").split("\t")
    if len(q) == 3 and q[2] and q[2] != "seconds":
        dur[q[0]] = float(q[2])

NAME_RE = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s


def split_name(text):
    """把 '要\r\n「...」' 拆成 (名字, 台词) —— 名字只在第一行且很短时成立"""
    s = text.replace("\r\n", "\n")
    if "\n" in s:
        head, rest = s.split("\n", 1)
        if NAME_RE.fullmatch(head.strip()):
            return head.strip(), rest
    return "", s


rows = []
collide = collections.Counter()
for line in open(A + r"\vmc_pairs.tsv", encoding="utf-8"):
    q = line.rstrip("\n").split("\t")
    if len(q) < 7 or q[0] == "file":
        continue
    f, rec, pos, no, vid, txtpos, text = q[0], q[1], q[2], q[3], q[4], q[5], q[6]
    raw = text.replace("\\n", "\n")
    name, body = split_name(raw)
    key = norm(body)
    if not key:
        key = norm(raw)
    rows.append({"file": f, "rec": rec, "no": no, "id": vid, "txt": raw,
                 "name": name, "key": key, "dur": dur.get(vid), "pc": vid in vf})

print(f"记录 {len(rows)}  有 ID {sum(1 for r in rows if r['id'])}  "
      f"有 key {sum(1 for r in rows if r['key'])}")

# 匹配键唯一性（注意：同一句在不同分支出现多次是正常的）
kc = collections.Counter(r["key"] for r in rows if r["id"])
multi = {k: c for k, c in kc.items() if c > 1}
print(f"有 ID 的 key 去重后 {len(kc)} 个，其中重复 {len(multi)} 个（同一句多分支/多角色）")

with open(A + r"\jpvoice_map.tsv", "w", encoding="utf-8") as fo:
    fo.write("file\trec\tno\tvoice_id\tseconds\tpc_has\tname\tkey\ttext\n")
    for r in rows:
        d = "" if r["dur"] is None else f"{r['dur']:.3f}"
        t = r["txt"].replace("\t", " ").replace("\r\n", "\\n").replace("\n", "\\n")
        fo.write(f"{r['file']}\t{r['rec']}\t{r['no']}\t{r['id']}\t{d}\t{int(r['pc'])}\t"
                 f"{r['name']}\t{r['key']}\t{t}\n")
print("写出 jpvoice_map.tsv")

# ---- 覆盖统计 ----
tot = [r for r in rows if r["id"]]
cov = sum(1 for r in tot if r["pc"])
print(f"\n=== 覆盖统计（有语音ID的行）===")
print(f"  PS2 有配音的行: {len(tot)}   其中 PC 已配音: {cov} ({cov/len(tot):.1%})   "
      f"PC 缺口(可补): {len(tot)-cov}")
uniq = {}
for r in tot:
    if not r["pc"]:
        uniq.setdefault(r["id"], 0)
        uniq[r["id"]] += 1
print(f"  缺口涉及的**唯一语音ID** 数: {len(uniq)}")
have = [v for v in uniq if v in dur]
print(f"  这些 ID 里能取到音频的: {len(have)}   缺音频: {len(uniq)-len(have)}")
tot_sec = sum(dur[v] for v in have)
print(f"  音频总时长: {tot_sec/3600:.2f} 小时")

# 按章节统计
print(f"\n{'章':<6}{'有ID行':>8}{'PC已配':>8}{'缺口':>7}{'唯一ID缺口':>10}")
by = collections.defaultdict(lambda: [0, 0, set()])
for r in tot:
    by[r["file"]][0] += 1
    if r["pc"]:
        by[r["file"]][1] += 1
    else:
        by[r["file"]][2].add(r["id"])
for f in sorted(by):
    a, b, s = by[f]
    print(f"{f:<6}{a:>8}{b:>8}{a-b:>7}{len(s):>10}")
