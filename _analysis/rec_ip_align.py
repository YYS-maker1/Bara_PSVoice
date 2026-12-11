import re, os, sys, glob, unicodedata
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")


def norm(s):
    s = s.replace("\u3000", "").replace(" ", "").replace("\t", "")
    s = s.replace("\r", "").replace("\n", "")
    for ch in "‐—―－":
        s = s.replace(ch, "")
    return s


# --- 1. 读 run3：LINE 文本 + 紧随的 VMIP ---
pairs = []
cur = None
for s in open(ROOT + r"\_analysis\记录号_VM日志_run3.log", encoding="utf-8", errors="replace"):
    m = REC.match(s.rstrip("\n"))
    if not m:
        continue
    k, arg, rest = m.group(2), int(m.group(3)), m.group(4)
    if k == "LINE":
        cur = rest
    elif k == "VMIP" and cur:
        d = dict(re.findall(r"(\w+)=([0-9A-F]+)", rest))
        pairs.append((arg, d.get("op"), d.get("sub"), d.get("arg"), cur))
        cur = None          # 一行只取第一条

uniq = []
seen = set()
for p in pairs:
    if p[0] in seen:
        continue
    seen.add(p[0])
    uniq.append(p)
print("run3 唯一 IP 行 %d 条" % len(uniq))

# --- 2. 把答案表里的 pc_text 建成索引 ---
idx = {}
for f in sorted(glob.glob(ROOT + r"\_answer\scene_*.tsv")):
    ch_file = os.path.basename(f)[6:10]
    with open(f, encoding="utf-8", errors="replace") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            c = line.rstrip("\n").split("\t")
            if len(c) < 9:
                continue
            pc_no, pc_text, ps_num, ps_rec, ps_vid = c[3], c[4], c[5], c[6], c[7]
            for k in {norm(pc_text), norm(pc_text).strip("「」『』")}:
                if len(k) < 4:
                    continue
                idx.setdefault(k, []).append((ch_file, pc_no, ps_rec, ps_vid))

print("答案表索引 key %d 个" % len(idx))
print("\nIP → 答案表：")
hit = 0
for ip, op, sub, arg, txt in uniq:
    k = norm(txt)
    cands = idx.get(k) or idx.get(k.strip("「」『』"))
    if cands:
        hit += 1
        c = cands[0]
        print("  ip=%-6d %-28s → 章%s pc_no=%s ps_rec=%s %s" % (
            ip, txt[:28], c[0], c[1], c[2], c[3]))
    else:
        print("  ip=%-6d %-28s → （没对上）" % (ip, txt[:28]))
print("\n命中 %d/%d" % (hit, len(uniq)))
