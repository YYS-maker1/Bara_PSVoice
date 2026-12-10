# -*- coding: utf-8 -*-
"""序章（PC spt/op.spt ↔ PSP script `op`）可行性摸底：
   PC 侧单元多少条、PSP 侧有配音的行多少条、PSP 的语音 ID 能不能在 JPVoice.idx 里找到。"""
import os, re, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import quiz_build as qb
import quiz5_build as q5

# --- PC 侧
qb.spt_records = q5.spt_records_relaxed
psp = collections.defaultdict(list)
for line in open(os.path.join(ROOT, "_analysis", "psp_pairs.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "file":
        continue
    psp[p[0]].append((int(p[1]), p[3].strip(), p[4]))
names = qb.ps_speakers(qb.ps_records()) | set()
units = q5.chapter_units("op", names)
print("PC op 单元 %d 条，类型 %s" % (len(units), dict(collections.Counter(u["kind"] for u in units))))

# --- PSP 侧
JUNK = re.compile(r"^(bg|ta|ev|se|sy|sp)[_0-9A-Za-z]*$")
rows = []
for rec, vid, text in psp["op"]:
    t = (text or "").strip("\n")
    if not t or JUNK.match(t.strip()):
        continue
    rows.append((rec, vid, t))
voiced = [r for r in rows if r[1]]
print("PSP op 台词行 %d 条，其中有语音 ID 的 %d 条" % (len(rows), len(voiced)))

# --- ID 能不能落地
idx = {}
for line in open(os.path.join(ROOT, "JPVoice.idx"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 2 and p[0]:
        idx[p[0]] = int(p[1])
miss = sorted({r[1] for r in voiced if r[1] not in idx})
print("PSP op 用到的语音 ID %d 个；JPVoice.idx 里查不到的 %d 个" % (len({r[1] for r in voiced}), len(miss)))
if miss:
    print("   缺：", " ".join(miss[:20]))

# --- PC 原生语音（spt 里内嵌的 ID）
ids = qb.spt_ids("op")
print("PC op.spt 内嵌 ID 共 %d 个，样例 %s" % (len(ids), " ".join(ids[:8])))
nat = qb.native_map("op", units, {"op": [(r[0], r[1], r[2]) for r in rows]})
print("PC 原生（已有语音）的单元：%d 条" % len(nat))
todo = [u for u in units if u["no"] not in nat and u["kind"] in ("line", "psych")]
print("需要填编号的台词/心理行：%d 条" % len(todo))
print("其中 PSP 也有语音的（按正文能对上的），稍后由预填给出")
