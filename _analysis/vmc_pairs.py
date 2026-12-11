"""vmc_pairs.py：从 .vmc 解码出 (行号, 语音ID, 台词) 记录
指令集（由「精确解析到末尾」求解）:
  0,1,2,4,6,19 -> 0 参 | 3,11(2),12,13,14,15 -> 见下 | 16 -> 2 参 | 18,20 -> 3 参
  11 -> 2 参
行记录边界: op18(1,3,3) 开始, op20(4,3,15) 结束（容错：任一 op18(1,..)/op20(4,..)）
指针判据: 值 V >= minptr（池区字地址）时，4V+8 = 池项起始
"""
import struct, sys, os, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import vmc_decode as V

ARITY = {0: 0, 1: 0, 2: 0, 3: 1, 4: 0, 5: 1, 6: 0, 7: 0, 8: 0, 9: 0, 10: 0,
         11: 2, 12: 1, 13: 1, 14: 1, 15: 1, 16: 2, 17: 0, 18: 3, 19: 0, 20: 3}

TAGS = [f[:-8] for f in sorted(os.listdir(V.VMCDIR)) if f.endswith(".vmc.bin") and len(f) == 12 and f[:4].isdigit()]


def decode_stream(tag):
    W, at, items = V.load(tag)
    n = len(W)
    minptr = min(p for _, p, _ in items) // 4
    ins, i = [], 0
    while i < n:
        op = W[i]
        a = ARITY.get(op)
        if a is None or op > 32:
            break
        ins.append((i, op, tuple(W[i + 1:i + 1 + a])))
        i += 1 + a
    return W, at, items, minptr, ins, i == n


def is_ptr(v, minptr):
    return v >= minptr


def extract(tag):
    W, at, items, minptr, ins, exact = decode_stream(tag)
    recs = []
    cur = None
    for pos, op, args in ins:
        if op == 18 and len(args) == 3 and args[0] == 1:
            if cur:
                recs.append(cur)
            cur = {"pos": pos, "no": None, "id": None, "idpos": None,
                   "txt": None, "txtpos": None, "others": [], "flags": []}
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
            if is_ptr(v, minptr):
                b = 4 * v + 8
                if b in at:
                    k, s, idx = at[b]
                    if k == "ID" and cur["id"] is None:
                        cur["id"] = s; cur["idpos"] = pos
                    elif k == "TXT" and cur["id"] is None and re.fullmatch(r"[0-9]{8}", s):
                        # 纯数字语音 ID 是以文本形式存的（学生壱/学生弐 这类配角）
                        cur["id"] = s; cur["idpos"] = pos
                    elif k == "TXT" and cur["txt"] is None:
                        cur["txt"] = s; cur["txtpos"] = pos
                    else:
                        cur["others"].append((k, s))
                else:
                    cur["others"].append(("BADPTR", v))
            else:
                if cur["no"] is None:
                    cur["no"] = v
                else:
                    cur["others"].append(("num", v))
        elif op == 18 and len(args) == 3:
            cur["flags"].append(args)
    if cur:
        recs.append(cur)
    return recs, exact, (len(W), minptr)


if __name__ == "__main__":
    tot = ok = withpair = 0
    out = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pairs.tsv", "w", encoding="utf-8")
    out.write("file\trec\tpos\tno\tvoice_id\ttxtpos\ttext\n")
    for t in TAGS:
        recs, exact, info = extract(t)
        n_id = sum(1 for r in recs if r["id"])
        n_tx = sum(1 for r in recs if r["txt"])
        n_both = sum(1 for r in recs if r["id"] and r["txt"])
        print(f"{t}: N={info[0]} 全长解析={exact} 记录={len(recs)} 有ID={n_id} 有文本={n_tx} 两者都有={n_both}")
        tot += len(recs); ok += n_both
        for i, r in enumerate(recs):
            txt = (r["txt"] or "").replace("\t", " ").replace("\r\n", "\\n").replace("\n", "\\n")
            out.write(f"{t}\t{i}\t{r['pos']}\t{r['no']}\t{r['id'] or ''}\t{r['txtpos'] or ''}\t{txt}\n")
    out.close()
    print(f"\n合计记录 {tot}，其中 (ID+文本) 配对 {ok}")
