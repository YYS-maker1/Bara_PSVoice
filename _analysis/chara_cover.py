# -*- coding: utf-8 -*-
"""统计补丁语音 id 能否被 DLL 归到 8 个主角之一。

判定顺序与 DLL 的 GroupOfId 一致：
  1) JPVoice.chara 精确命中
  2) g_prefGrp 前缀表（两位字母 / 两位数字）
"""
import io, os, collections

ROOT = r"D:\Cyc Rose\Bara_re"

PREF = {"ka": 0, "kn": 0, "m1": 1, "mi": 1, "az": 2, "a1": 2, "69": 2, "70": 2,
        "ho": 3, "h1": 3, "h5": 3, "48": 3, "sh": 4, "h2": 4, "ma": 5, "my": 5,
        "mt": 6, "mn": 6, "nr": 7, "nz": 7, "35": 7}

def read_lines(p):
    with io.open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()

chara = {}
for ln in read_lines(os.path.join(ROOT, "JPVoice.chara")):
    if not ln or ln.startswith("#"):
        continue
    f = ln.split("\t")
    if len(f) >= 2:
        chara[f[0]] = int(f[1])

patch = []
for ln in read_lines(os.path.join(ROOT, "_analysis", "id_dur.tsv")):
    if ln.startswith("id\t"):
        continue
    f = ln.split("\t")
    if len(f) >= 2:
        patch.append((f[0], int(f[1])))

# 说话人名（从 PSP 配对表里取），只为给"没覆盖"的 id 归类看看是谁
speaker = {}
for ln in read_lines(os.path.join(ROOT, "_analysis", "psp_pairs.tsv")):
    f = ln.split("\t")
    if len(f) >= 5 and f[3]:
        t = f[4].split("\n")[0].strip()
        if t:
            speaker.setdefault(f[3], t[:12])

stat = collections.Counter()
by_grp = collections.Counter()
left_ids = []
for vid, ent in patch:
    g = chara.get(vid)
    how = "table"
    if g is None:
        g = PREF.get(vid[:2])
        how = "prefix"
    if g is None:
        how = "none"
    stat[how] += 1
    if g is None:
        left_ids.append((vid, ent, speaker.get(vid, "")))
    else:
        by_grp[g] += 1

tot = len(patch)
print("patch ids=%d  table=%d  prefix=%d  none=%d  => covered %.1f%%"
      % (tot, stat["table"], stat["prefix"], stat["none"],
         100.0 * (stat["table"] + stat["prefix"]) / tot))
print("covered by group:", dict(sorted(by_grp.items())))
print("uncovered sample:")
for row in left_ids[:20]:
    print("   %s ent=%d speaker=%r" % row)

c = collections.Counter(r[2] for r in left_ids)
print("uncovered top speakers:")
for name, n in c.most_common(15):
    print("   %-14r %4d" % (name, n))
