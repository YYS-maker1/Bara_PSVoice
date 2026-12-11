"""把全部 .vmc 的常量池导出为 TSV（供后续配对使用）
输出: _analysis/vmc_pool.tsv
列: file  kind  pos  value
  kind = TXT / ID / PAD
"""
import sys, re, struct, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv"
IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')

def find_pool_start(B, lo):
    for i in range(lo // 4, len(B) // 4):
        p = i * 4
        if B[p] == 0:
            continue
        e = p
        while e < len(B) and B[e] != 0 and e - p < 400:
            e += 1
        seg = B[p:e]
        if len(seg) >= 12 and b"\x0d\x0a" in seg and sum(1 for c in seg if c >= 0x80) > len(seg) * 0.3:
            return p
    return None

def parse_pool(B, start):
    pos = start; items = []; bad = 0
    while pos + 4 <= len(B):
        if pos + 12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos + n < len(B) and B[pos+n] == 0:
                n += 1
            items.append(("PAD", pos, n)); pos += (n + 3) // 4 * 4; continue
        j = pos; ok = True
        while j < len(B) and B[j] != 0:
            c = B[j]
            if c == 0x0d and j + 1 < len(B) and B[j+1] == 0x0a:
                j += 2; continue
            if c < 0x20 or c == 0x7f:
                ok = False; break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if not ok or j == pos:
            bad += 1; pos += 4; continue
        items.append(("TXT", pos, B[pos:j].decode("cp932", "replace")))
        pos += ((j - pos) + 3) // 4 * 4
    return items, bad

rows = []
summary = []
for fn in sorted(os.listdir(VMCDIR)):
    if not fn.endswith(".bin"):
        continue
    B = open(os.path.join(VMCDIR, fn), "rb").read()
    if len(B) < 4000:
        continue
    words = struct.unpack("<I", B[:4])[0]
    code_end = 4 + words * 4
    st = find_pool_start(B, max(0, code_end - 8192))
    if st is None:
        print(f"{fn}: 未找到常量池"); continue
    items, bad = parse_pool(B, st)
    ntx = sum(1 for k, _, _ in items if k == "TXT")
    nid = sum(1 for k, _, _ in items if k == "ID")
    summary.append((fn, len(B), words, code_end, st, ntx, nid, bad))
    tag = fn.replace(".vmc.bin", "")
    for k, p, v in items:
        if k == "PAD":
            continue
        v = v.replace("\t", " ").replace("\r\n", "\\n").replace("\n", "\\n")
        rows.append(f"{tag}\t{k}\t{p}\t{v}")

# 摘要写到文件头注释
with open(OUT, "w", encoding="utf-8") as f:
    f.write("# file\tkind\tpos\tvalue\n")
    f.write("#\n")
    for t in summary:
        f.write("# %s size=%d words=%d code_end=%d pool=%d txt=%d id=%d bad=%d\n" % t)
    f.write("#\n")
    f.write("\n".join(rows))
print(f"写出 {OUT}: {len(rows)} 行")
print(f"{'file':<16}{'size':>9}{'words':>9}{'code_end':>10}{'pool':>9}{'txt':>6}{'id':>6}{'bad':>4}")
for t in summary:
    print(f"{t[0]:<16}{t[1]:>9}{t[2]:>9}{t[3]:>10}{t[4]:>9}{t[5]:>6}{t[6]:>6}{t[7]:>4}")
