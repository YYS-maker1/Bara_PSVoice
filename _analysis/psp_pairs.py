"""psp_pairs.py — 解 PSP 的 .vmc，抽 (行号, 语音ID, 台词)，写 psp_pairs.tsv。"""
import sys, os, struct
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import vmc_decode as V

PPSPDIR = r"D:\Cyc Rose\Bara_re\_analysis\psp\vmc"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\psp_pairs.tsv"

ARITY = {0: 0, 1: 0, 2: 0, 3: 1, 4: 0, 5: 1, 6: 0, 7: 0, 8: 0, 9: 0, 10: 0,
         11: 2, 12: 1, 13: 1, 14: 1, 15: 1, 16: 2, 17: 0, 18: 3, 19: 0, 20: 3}


def load(tag):
    B = open(os.path.join(PPSPDIR, tag + ".vmc"), "rb").read()
    WC = struct.unpack("<I", B[:4])[0]
    ps = V.pool_start(B, 4 + WC * 4)
    if ps is None:
        return None
    W = struct.unpack("<%dI" % ((ps - 4) // 4), B[4:ps])
    items = V.parse_pool(B, ps)
    at = {p: (k, v, i) for i, (k, p, v) in enumerate(items)}
    return W, at, items


def extract(tag):
    r = load(tag)
    if not r:
        return None, False, 0
    W, at, items = r
    minptr = min(p for _, p, _ in items) // 4
    n = len(W)
    ins, i = [], 0
    while i < n:
        op = W[i]
        a = ARITY.get(op)
        if a is None or op > 32:
            break
        ins.append((i, op, tuple(W[i + 1:i + 1 + a])))
        i += 1 + a
    exact = (i == n)

    recs, cur = [], None
    for pos, op, args in ins:
        if op == 18 and len(args) == 3 and args[0] == 1:
            if cur:
                recs.append(cur)
            cur = {"no": None, "id": None, "txt": None}
            continue
        if op == 20 and len(args) == 3 and args[0] == 4:
            if cur:
                recs.append(cur)
            cur = None
            continue
        if cur is None:
            continue
        if op == 3 and len(args) == 1:
            v = args[0]
            if v >= minptr:
                b = 4 * v + 8
                if b in at:
                    k, s, _ = at[b]
                    if k == "ID" and cur["id"] is None:
                        cur["id"] = s
                    elif k == "TXT" and cur["id"] is None and s.isdigit() and len(s) == 8:
                        cur["id"] = s          # 纯数字语音 ID（学生壱/学生弐 等配角）
                    elif k == "TXT" and cur["txt"] is None:
                        cur["txt"] = s
            elif cur["no"] is None:
                cur["no"] = v
    if cur:
        recs.append(cur)
    return recs, exact, n


if __name__ == "__main__":
    tags = sorted(f[:-4] for f in os.listdir(PPSPDIR) if f.endswith(".vmc"))
    tot = pairs = 0
    out = open(OUT, "w", encoding="utf-8", newline="\n")
    out.write("file\trec\tno\tvoice_id\ttext\n")
    for t in tags:
        recs, exact, n = extract(t)
        if recs is None:
            print("%s: 解不开" % t)
            continue
        a = sum(1 for r in recs if r["id"])
        b = sum(1 for r in recs if r["txt"])
        c = sum(1 for r in recs if r["id"] and r["txt"])
        print("%s: N=%d 全长解析=%s 记录=%d 有ID=%d 有文本=%d 配对=%d" % (t, n, exact, len(recs), a, b, c))
        tot += len(recs); pairs += c
        for i, r in enumerate(recs):
            txt = (r["txt"] or "").replace("\t", " ").replace("\r\n", "\\n").replace("\n", "\\n")
            out.write("%s\t%d\t%s\t%s\t%s\n" % (t, i, r["no"], r["id"] or "", txt))
    out.close()
    print("\n合计记录 %d，配对 %d -> %s" % (tot, pairs, OUT))
