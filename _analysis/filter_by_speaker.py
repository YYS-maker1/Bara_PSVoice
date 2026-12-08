r"""filter_by_speaker.py — 按"说话人一致"清理 map 里的误配。

做法：
  1. 从 PS2 脚本里收集全部说话人名（要/光伸/学生壱/大家/菊千代…）；
  2. PC 每句台词的第一行有 1~3 字节杂数据，所以用"后缀命中已知名"来识别说话人；
  3. 对每句 PC 台词找到它映射到的 PS2 记录，比较两边的说话人；
  4. 两边都知道、且不一致 → 从 map 里删掉这条（同时记录到日志）。

用法: filter_by_speaker.py [--apply]
"""
import sys, os, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
MAP = os.path.join(GAME, "JPVoice.map")
APPLY = "--apply" in sys.argv

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,8}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(s):
    k = s.find("「")
    return norm(s[k:] if k >= 0 else s)


def pc_texts(path):
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out, i, n = [], 0, len(b)
    while i < n:
        if b[i] in (0x0D, 0x0A) or b[i] >= 0x80 or 0x20 <= b[i] < 0x7F:
            j = i
            while j < n and (b[j] in (0x0D, 0x0A) or b[j] >= 0x80 or 0x20 <= b[j] < 0x7F):
                j += 1
            seg = b[i:j]
            if len(seg) >= 12 and b"\r\n" in seg:
                try:
                    t = seg.decode("cp932")
                except Exception:
                    t = None
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
                    k = t.find("\r\n")
                    if k > 0 and not re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fffA-Za-z]{1,6}", t[:k]):
                        t = t[k:]
                    out.append(t)
            i = j
        i += 1
    return out


def main():
    # PS2 记录：(chapter, rec) -> (speaker, id)
    ps2 = collections.defaultdict(dict)
    names = collections.Counter()
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        t = p[6].replace("\\n", "\n")
        parts = [x for x in t.split("\n") if x.strip()]
        sp = parts[0].strip() if parts and NAME.match(parts[0].strip()) else ""
        ps2[p[0]][int(p[1])] = (sp, p[4])
        if sp:
            names[sp] += 1
    # 只保留出现 >=3 次的名字，避免把普通台词当成名字
    known = [n for n, c in names.items() if c >= 3 and len(n) >= 1]
    known.sort(key=len, reverse=True)
    print("已知说话人 %d 个：%s" % (len(known), " ".join(known[:20])))

    def speaker_of_pc(first_line):
        s = first_line.strip()
        for k in known:
            if s.endswith(k):
                return k
        return ""

    # map：key -> list of (id, chapter, rec, line)
    entries = collections.defaultdict(list)
    order = []
    for line in open(MAP, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 5:
            continue
        entries[p[0]].append(p)
        order.append(p)

    drop = []
    checked = ok = unknown = 0
    for f in sorted(x for x in os.listdir(os.path.join(GAME, "spt")) if x.endswith(".spt") and x[:4].isdigit()):
        ch = f[:4]
        for t in pc_texts(os.path.join(GAME, "spt", f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts or not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            pspk = speaker_of_pc(parts[0])
            if not pspk:
                unknown += 1
                continue
            full = norm(t)
            body = body_of(t)
            cand = entries.get(full) or entries.get(body)
            if not cand:
                continue
            e = None
            for c in cand:
                if c[3] == ch or int(c[3]) < 0:
                    e = c
                    break
            if e is None:
                continue
            try:
                rec = int(e[4])
            except ValueError:
                continue
            if rec < 0:
                continue
            info = ps2.get(ch, {}).get(rec)
            if not info or not info[0]:
                unknown += 1
                continue
            checked += 1
            sspk = info[0]
            if pspk.endswith(sspk) or sspk.endswith(pspk):
                ok += 1
            else:
                drop.append((ch, e[0], e[1], rec, pspk, sspk, t.replace("\r\n", "")))

    print("可比对 %d 条：一致 %d，**不一致 %d**（说话人无法判断 %d）"
          % (checked, ok, len(drop), unknown))
    for d in drop[:15]:
        print("  %s rec%-5d PC=%-5s PS2=%-5s %s" % (d[0], d[3], d[4], d[5], d[6][:36]))

    with open(os.path.join(A, "说话人不一致.tsv"), "w", encoding="utf-8", newline="\n") as fo:
        fo.write("chapter\trec\tpc_speaker\tps2_speaker\tpc_text\tmap_key\tvoice_id\n")
        for ch, key, vid, rec, pk, sk, tx in drop:
            fo.write("%s\t%d\t%s\t%s\t%s\t%s\t%s\n" % (ch, rec, pk, sk, tx, key, vid))
    print("写出 说话人不一致.tsv")

    if APPLY and drop:
        bad = {(k, vid) for _c, k, vid, _r, _p, _s, _t in drop}
        with open(MAP, "w", encoding="utf-8", newline="\n") as fo:
            n = 0
            for p in order:
                if (p[0], p[1]) in bad:
                    n += 1
                    continue
                fo.write("\t".join(p) + "\n")
        print("已从 map 删除 %d 条误配" % n)
    elif drop:
        print("（加 --apply 才会真的删除）")


main()
