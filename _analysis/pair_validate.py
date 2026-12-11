"""验证配对：对每个 ID 引用，试「之后第 k 条台词」的配对，看 字/秒 分布哪个最紧"""
import struct, sys, re, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')
NAMEISH = re.compile(r'^(bg|ta|ev|sc|ed|sm|kn|mn|ka|mt|ho|az|mi|nr|sh|m1|m2)[^「]{0,20}$')

def pool_start(B, code_end):
    for p in range(max(0, code_end-8192)//4, len(B)//4):
        p4 = p*4
        if B[p4] == 0: continue
        e = p4
        while e < len(B) and B[e] != 0 and e-p4 < 400: e += 1
        seg = B[p4:e]
        if len(seg) >= 12 and b"\x0d\x0a" in seg and sum(1 for c in seg if c >= 0x80) > len(seg)*0.3:
            return p4
    return None

def parse_pool(B, start):
    pos, items = start, []
    while pos + 4 <= len(B):
        if pos+12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos+n < len(B) and B[pos+n] == 0: n += 1
            pos += (n+3)//4*4; continue
        j, ok = pos, True
        while j < len(B) and B[j] != 0:
            c = B[j]
            if c == 0x0d and j+1 < len(B) and B[j+1] == 0x0a: j += 2; continue
            if c < 0x20 or c == 0x7f: ok = False; break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if not ok or j == pos: pos += 4; continue
        items.append(("TXT", pos, B[pos:j].decode("cp932", "replace"))); pos += ((j-pos)+3)//4*4
    return items

def load_dur():
    d = {}
    for line in open(r"D:\Cyc Rose\Bara_re\_analysis\id_dur.tsv", encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) == 3 and p[2] and p[2] != "seconds":
            d[p[0]] = float(p[2])
    return d

def is_line(s):
    """台词/旁白行：含 CRLF 结尾，排除资源名"""
    if "\r\n" not in s: return False
    if NAMEISH.match(s.split("\r\n")[0]): return False
    return True

def body(s):
    t = s.replace("\r\n", "").replace("\u3000", "").replace("\n", "")
    if "「" in t: t = t.split("「", 1)[1]
    return t

def run(tag, K=4):
    B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
    WC = struct.unpack("<I", B[:4])[0]
    ps = pool_start(B, 4+WC*4)
    W = struct.unpack("<%dI" % ((ps-4)//4), B[4:ps])
    items = parse_pool(B, ps)
    at = {p: (k, v) for k, p, v in items}
    refs = []
    for i, v in enumerate(W):
        b = 4*v+8
        if b in at: refs.append((i, at[b][0], at[b][1]))
    dur = load_dur()
    # 每个 ID 引用 -> 之后第 k 条“行”
    res = {k: [] for k in range(1, K+1)}
    for n, (pos, kind, val) in enumerate(refs):
        if kind != "ID" or val not in dur: continue
        cnt = 0
        for pos2, kind2, val2 in refs[n+1:]:
            if kind2 != "TXT" or not is_line(val2): continue
            cnt += 1
            if cnt > K: break
            bd = body(val2)
            if bd and dur[val] > 0.3:
                res[cnt].append((len(bd)/dur[val], val, bd[:26], dur[val]))
    print(f"\n=== {tag}：ID → 之后第 k 条行 的字/秒分布 ===")
    for k in res:
        arr = sorted(x[0] for x in res[k])
        if not arr: continue
        n = len(arr)
        q = lambda f: arr[int(n*f)]
        within = sum(1 for x in arr if 3.0 <= x <= 9.0) / n
        print(f"  k={k} n={n:>5} 中位={statistics.median(arr):.2f} 5%={q(.05):.2f} 95%={q(.95):.2f} "
              f"落在 3..9 的比例={within:.1%}")
    best = max(res, key=lambda k: sum(1 for x in res[k] if 3.0 <= x[0] <= 9.0)/max(1, len(res[k])))
    print(f"\n  最佳 k={best}，样例：")
    for r, val, bd, d in res[best][:15]:
        print(f"    {val}  {d:>6.2f}s  {r:>5.2f}字/s  {bd}")
    return res

for t in sys.argv[1:] or ["0106"]:
    run(t)
