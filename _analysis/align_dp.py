"""单调 DP 对齐：.vmc 文本段 ↔ PS2 语音 ID
信号：① 说话人 vs ID 前缀  ② 文本字数 vs 音频时长
输出：_analysis\jpvoice_map.tsv  和验证报告
"""
import sys, re, struct, collections, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
POOL = r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv"

# ---------- 时长表 ----------
f = open(AFS, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); nent = struct.unpack("<I", f.read(4))[0]
t = f.read(nent * 8); ent = sorted(struct.unpack("<II", t[i*8:i*8+8]) for i in range(nent))
last_end = max(o + s for o, s in ent)
f.seek(last_end); tail = f.read(total - last_end)
names = [m.group(1).decode() for m in re.finditer(rb'([a-z0-9]{8})\.adx', tail)]
DUR = {}
for k, nm in enumerate(names):
    if k >= len(ent):
        break
    o, s = ent[k]
    f.seek(o); hd = f.read(16)
    if len(hd) < 16:
        continue
    rate = struct.unpack(">I", hd[8:12])[0]; ns = struct.unpack(">I", hd[12:16])[0]
    if rate:
        DUR[nm] = ns / rate
f.close()
print("时长表:", len(DUR))

# ---------- 常量池 ----------
per = collections.defaultdict(list)
for r in open(POOL, encoding="utf-8").read().splitlines():
    if r.startswith("#") or r.startswith("file"):
        continue
    fl, kind, pos, val = r.split("\t")
    per[fl].append((kind, val))

def speaker_of(txt):
    s = txt.replace("\\n", "\n")
    first = s.split("\n")[0].strip()
    if 1 <= len(first) <= 5 and not first.startswith("「") and not first.startswith("（"):
        return first
    return None

def chars_of(txt):
    s = txt.replace("\\n", "")
    return len(s)

def align(F, verbose=True, iters=3):
    it = per[F]
    # 文本段 = 出现在 ID 之前的连续文本；ID = 12 字节连续记录
    seq = []
    for kind, val in it:
        seq.append((kind, val))
    texts = []   # (spk, chars, text)
    ids = []     # (prefix, num, dur)
    order = []   # 'T' or 'I'
    for kind, val in seq:
        if kind == "TXT":
            texts.append((speaker_of(val), chars_of(val), val)); order.append("T")
        else:
            m = re.match(r'^(..)(\d\d)(\d{4})$', val)
            if m and val in DUR:
                ids.append((m.group(1), int(m.group(3)), DUR[val], val)); order.append("I")
            else:
                ids.append((val[:2], 0, 0.0, val)); order.append("I")
    n, m = len(texts), len(ids)
    if n < 20 or m < 10:
        return None
    # 初始：均匀分配
    assign = [round(k * n / m) for k in range(m)]

    pref2spk = collections.defaultdict(collections.Counter)
    for k in range(iters):
        # 拟合时长模型
        xs = [texts[assign[k]][1] for k in range(m) if ids[k][2] > 0]
        ys = [ids[k][2] for k in range(m) if ids[k][2] > 0]
        if len(xs) < 10:
            return None
        mx = statistics.mean(xs); my = statistics.mean(ys)
        b = sum((x-mx)*(y-my) for x, y in zip(xs, ys)) / max(1e-9, sum((x-mx)**2 for x in xs))
        a = my - b*mx
        sd = statistics.pstdev([y - (a + b*x) for x, y in zip(xs, ys)]) or 0.5
        # DP
        NEG = -1e18
        dp = [[NEG]*(m+1) for _ in range(n+1)]
        bk = [[0]*(m+1) for _ in range(n+1)]
        for i in range(n+1):
            dp[i][0] = 0.0
        for i in range(1, n+1):
            spk, ch, _ = texts[i-1]
            pred = a + b*ch
            row = dp[i]; prev = dp[i-1]; brow = bk[i]
            for j in range(1, min(i, m)+1):
                # 跳过文本 i
                best = prev[j]; act = 0
                # 匹配
                pf, num, dur, _ = ids[j-1]
                sc = dp[i-1][j-1]
                if spk and pf in pref2spk and pref2spk[pf]:
                    tot = sum(pref2spk[pf].values())
                    if pref2spk[pf][spk] / tot > 0.5:
                        sc += 2.0
                    else:
                        sc -= 1.0
                if dur > 0:
                    sc -= min(3.0, abs(dur - pred) / sd) * 0.5
                if sc > best:
                    best = sc; act = 1
                row[j] = best; brow[j] = act
        # 回溯
        i, j = n, m
        assign = [0]*m
        while i > 0 and j > 0:
            if bk[i][j] == 1:
                assign[j-1] = i-1; i -= 1; j -= 1
            else:
                i -= 1
        # 更新前缀→说话人
        pref2spk = collections.defaultdict(collections.Counter)
        for k in range(m):
            spk = texts[assign[k]][0]
            if spk:
                pref2spk[ids[k][0]][spk] += 1
    # 评估
    xs = [texts[assign[k]][1] for k in range(m) if ids[k][2] > 0]
    ys = [ids[k][2] for k in range(m) if ids[k][2] > 0]
    mx = statistics.mean(xs); my = statistics.mean(ys)
    r = sum((x-mx)*(y-my) for x, y in zip(xs, ys)) / max(1e-9,
        (sum((x-mx)**2 for x in xs)**0.5) * (sum((y-my)**2 for y in ys)**0.5))
    # 前缀→说话人 纯度
    purity = {}
    for pf, c in pref2spk.items():
        spk, cnt = c.most_common(1)[0]
        purity[pf] = (spk, cnt, sum(c.values()))
    return dict(F=F, n=n, m=m, r=r, a=a, b=b, assign=assign, texts=texts, ids=ids,
                purity=purity, pref2spk=pref2spk)

if __name__ == "__main__":
    targets = sys.argv[1:] or ["0106", "0102", "0304"]
    for F in targets:
        res = align(F)
        if not res:
            print(F, "数据不足"); continue
        print("=" * 70)
        print(f"{F}: 文本 {res['n']}, ID {res['m']}, 时长↔字数相关 r={res['r']:.3f}, "
              f"dur = {res['a']:.2f} + {res['b']:.3f}*chars")
        ps = sorted(res["purity"].items(), key=lambda x: -x[1][1])
        print(" 前缀→说话人（纯度）:", ", ".join(f"{p}:{s}({c}/{t})" for p, (s, c, t) in ps[:10]))
        conf = sum(c for s, c, t in res["purity"].values()) / max(1, res["m"])
        print(f" 纯度加权覆盖: {conf*100:.1f}%")
