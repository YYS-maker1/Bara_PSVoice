"""从 PC cdvaw 包读每条语音的 OGG 并算精确时长（Ogg 末页 granulepos）
用于交叉验证 PS2 名字表 -> AFS 条目 的下标映射
"""
import sys, os, struct, glob, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\pc_dur.tsv"

def parse_vtb(b):
    out = []
    for i in range(0, len(b) - 11, 12):
        nm = b[i:i+8].rstrip(b"\x00").decode("cp932", "replace")
        off = struct.unpack("<I", b[i+8:i+12])[0]
        if nm:
            out.append((nm, off))
    return out

def ogg_dur(b):
    """末页 granulepos / 采样率；返回 (秒, 采样率, 声道)"""
    if b[:4] != b"OggS":
        return None
    # 找第一个 vorbis 头里的采样率
    i = b.find(b"\x01vorbis")
    rate = struct.unpack("<I", b[i+12:i+16])[0] if i >= 0 else 0
    # 末页
    j = b.rfind(b"OggS")
    if j < 0:
        return None
    gp = struct.unpack("<q", b[j+6:j+14])[0]
    return (gp / rate if rate else None, rate)

rows = []
for p in sorted(glob.glob(os.path.join(ROOT, "cdvaw", "*.vtb"))):
    ch = os.path.basename(p)[:-4]
    recs = parse_vtb(open(p, "rb").read())
    vp = open(os.path.join(ROOT, "cdvaw", ch + ".vpk"), "rb").read()
    n = 0
    for k, (nm, off) in enumerate(recs):
        start = 0x40 + off
        end = 0x40 + recs[k+1][1] if k + 1 < len(recs) else len(vp)
        chunk = vp[start:end]
        o = chunk.find(b"OggS")
        if o < 0:
            continue
        d = ogg_dur(chunk[o:])
        if d and d[0]:
            rows.append((nm, ch, d[0], d[1]))
            n += 1
    print(f"{ch}: {len(recs)} 条 -> 解析出时长 {n}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("id\tpack\tseconds\trate\n")
    for r in rows:
        f.write(f"{r[0]}\t{r[1]}\t{r[2]:.4f}\t{r[3]}\n")
print(f"写出 {OUT}: {len(rows)} 条")
