import sys, re, struct, os, collections, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"

# ---------- 1. AFS02: ID -> (index, duration, channels) ----------
f = open(AFS, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); nent = struct.unpack("<I", f.read(4))[0]
t = f.read(nent * 8); ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(nent)]
ent.sort()
last_end = max(o + s for o, s in ent)
f.seek(last_end); tail = f.read(total - last_end)
names = [m.group(1).decode() for m in re.finditer(rb'([a-z0-9]{8})\.adx', tail)]

INFO = {}
f.seek(0)
for k, nm in enumerate(names):
    if k >= len(ent):
        break
    o, s = ent[k]
    f.seek(o); hd = f.read(16)
    if len(hd) < 16 or hd[0:2] != b"\x80\x00":
        continue
    ch = hd[7]
    rate = struct.unpack(">I", hd[8:12])[0]
    ns = struct.unpack(">I", hd[12:16])[0]
    if rate == 0:
        continue
    INFO[nm] = (k, ns / rate, ch, s)
f.close()
print("AFS02 名字表:", len(names), " 可解析时长:", len(INFO))

# ---------- 2. 解析 .vmc 常量池 ----------
IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')

def is_text_start(B, p):
    c = B[p]
    return c != 0 and (0x20 <= c < 0x7f or 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc)

def parse_pool(B, start):
    pos = start; items = []; bad = 0
    while pos + 4 <= len(B):
        if IDREC.match(B[pos:pos+12] if pos + 12 <= len(B) else b""):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos + n < len(B) and B[pos+n] == 0:
                n += 1
            items.append(("PAD", pos, n)); pos += (n + 3) // 4 * 4; continue
        # 文本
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
        s = B[pos:j].decode("cp932", "replace")
        items.append(("TXT", pos, s)); pos += ((j - pos) + 3) // 4 * 4
    return items, bad

def find_pool_start(B):
    # 第一个"长日文文本"起点
    for i in range(len(B) // 4):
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

def clusters(items):
    out = []; texts = []
    for k, p, v in items:
        if k == "TXT":
            texts.append((p, v))
        elif k == "ID":
            if out and out[-1][2] and out[-1][1][-1][0] + 12 == p:
                out[-1][1].append((p, v))
            else:
                out.append((texts, [(p, v)], True))
            texts = []
        else:
            pass
    return out, texts

for fn in ("0106.vmc.bin",):
    B = open(os.path.join(VMCDIR, fn), "rb").read()
    st = find_pool_start(B)
    items, bad = parse_pool(B, st)
    cl, rest = clusters(items)
    txt = [x for x in items if x[0] == "TXT"]
    ids = [x for x in items if x[0] == "ID"]
    print()
    print(f"=== {fn} 池起点 {st:#x} 文本 {len(txt)} 条, ID {len(ids)} 条, 簇 {len(cl)} 个, 无法解析 {bad} 处")
    print()
    # 等量簇 → 1:1 假设，检查字/秒
    eq = [(t, i) for t, i, _ in cl if len(t) == len(i) and len(t) > 0]
    print(f"等量簇(文本数==ID数): {len(eq)} 个; 不等量: {len([1 for t,i,_ in cl if len(t)!=len(i)])} 个")
    rates = []; pairs = []
    for t, i in eq:
        for (tp, tv), (ip, iv) in zip(t, i):
            if iv in INFO:
                dur = INFO[iv][1]
                chars = len(tv.replace("\r\n", ""))
                if dur > 0.2 and chars > 0:
                    rates.append(chars / dur); pairs.append((chars, dur, iv, tv))
    if rates:
        print(f"  chars/sec 中位 {statistics.median(rates):.2f}  均值 {statistics.mean(rates):.2f}  n={len(rates)}")
        pairs.sort(key=lambda x: -x[1])
        print("  最长几条:")
        for chars, dur, iv, tv in pairs[:6]:
            print(f"   {iv} {dur:6.2f}s {chars:3d}字 {chars/dur:5.2f}c/s  {tv[:40]!r}")
        pairs.sort(key=lambda x: x[1])
        print("  最短几条:")
        for chars, dur, iv, tv in pairs[:6]:
            print(f"   {iv} {dur:6.2f}s {chars:3d}字 {chars/dur:5.2f}c/s  {tv[:40]!r}")
