"""build_map_from_pc.py — 用 PC 自己的脚本重建运行时 map。

思路：
  1. 解 spt（XOR 0xFF），抽出 PC 的真实台词（带说话人名）；
  2. 每句去和 PS2/PSP 的配对（vmc_pairs_all.tsv）比对：
       精确（归一化后相同）→ 退而求其次：同章内 difflib 相似度最高且 >= 0.72；
  3. 命中就用 PS2 的语音 ID；PC 本来就配音的（voiceflag 里有）标 play=0，只推进游标。

输出 JPVoice.map（PC 文本为键），另外输出未命中的台词清单。
"""
import sys, os, re, collections, difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SPT = os.path.join(GAME, "spt")
OUTMAP = os.path.join(GAME, "JPVoice.map")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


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
                    # 记录前面带 1~2 字节的杂数据（半角/ASCII），剥掉
                    for cut in (1, 2):
                        if len(t) > cut + 4 and (t[0].isascii() or 0xFF61 <= ord(t[0]) <= 0xFF9F):
                            c = t[cut]
                            if "\u3040" <= c <= "\u9fff":
                                t = t[cut:]
                                break
                    out.append(t)
            i = j
        i += 1
    return out


def ps2_pairs():
    """(chapter, key_full, key_body, id) —— 只取有 ID 的"""
    rows = []
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        ch, vid, text = p[0], p[4], p[6].replace("\\n", "\n")
        parts = [x for x in text.split("\n") if x.strip()]
        if not parts:
            continue
        full = norm(text)
        body = full
        if NAME.match(parts[0].strip()):
            body = norm("".join(parts[1:]))
        rows.append((ch, full, body, vid, int(p[1])))
    return rows


def main():
    vf = set()
    B = open(os.path.join(GAME, "spt", "voiceflag.tbl"), "rb").read()
    m = re.search(rb"VOICEFLAGANDNAME", B)
    off = m.end() if m else 0
    for i in range((len(B) - off) // 16):
        s = B[off + i * 16: off + (i + 1) * 16]
        nm = s[0:8].rstrip(b"\x00").decode("cp932", "replace")
        if nm and re.fullmatch(r"[a-z0-9]{8}", nm):
            vf.add(nm)
    print("PC 已配音 ID: %d" % len(vf))

    pairs = ps2_pairs()   # (chapter, full, body, id)
    print("PS2/PSP 配对: %d 条" % len(pairs))

    # 索引：归一化全文/正文 -> [(id, chapter, full, body)]
    idx = collections.defaultdict(list)
    for ch, full, body, vid, rec in pairs:
        idx[full].append((vid, ch, full, body, rec))
        if body != full:
            idx[body].append((vid, ch, full, body, rec))

    # 4 字颗粒倒排索引，给模糊比对做候选粗筛
    def grams(s, n=4):
        return {s[i:i + n] for i in range(0, max(0, len(s) - n + 1))}

    gidx = collections.defaultdict(list)
    gbody = []
    for k, (ch, full, body, vid, rec) in enumerate(pairs):
        g = grams(body)
        gbody.append(g)
        for x in g:
            gidx[x].append(k)

    out = []
    seen = set()
    gaps = []
    exact = fuzzy = 0
    files = sorted(f for f in os.listdir(SPT) if f.endswith(".spt") and f[:4].isdigit())
    for f in files:
        chapter = f[:4]
        for t in pc_texts(os.path.join(SPT, f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts:
                continue
            full = norm(t)
            body = full
            if NAME.match(parts[0].strip()) and len(parts) > 1:
                body = norm("".join(parts[1:]))
            else:
                body = full
            if not body or not body.lstrip("「（『"):
                pass
            hit = idx.get(full) or idx.get(body) or []
            hit = [h for h in hit if h[1] in (chapter, "-1")]
            vid = None
            hitrec = 0
            if hit:
                vid = hit[0][0]
                hitrec = hit[0][4]
                exact += 1
            else:
                # 模糊：先用共享颗粒粗筛候选，再对前几名算相似度
                g = grams(body)
                cnt = collections.Counter()
                for x in g:
                    for i in gidx.get(x, ()):
                        if pairs[i][0] in (chapter, "-1"):
                            cnt[i] += 1
                best = (0.0, None, 0)
                for i, c in cnt.most_common(8):
                    r = difflib.SequenceMatcher(a=body, b=pairs[i][2]).ratio()
                    if r > best[0]:
                        best = (r, pairs[i][3], pairs[i][4])
                if best[0] >= 0.72 and best[1]:
                    vid = best[1]
                    hitrec = best[2]
                    fuzzy += 1
            if not vid:
                gaps.append((chapter, t))
                continue
            for k in {full, body}:
                if not k or (k, vid) in seen:
                    continue
                seen.add((k, vid))
                out.append((k, vid, 0 if vid in vf else 1, chapter, hitrec))

    with open(OUTMAP, "w", encoding="utf-8", newline="\n") as fo:
        for k, vid, play, ch, rc in out:
            fo.write("%s\t%s\t%d\t%d\t%d\n" % (k, vid, play,
                                               int(ch) if ch.lstrip("-").isdigit() else -1, rc))

    print("PC 台词命中的: 精确 %d / 模糊 %d / 完全没命中 %d" % (exact, fuzzy, len(gaps)))
    print("写出 %s（%d 行）" % (OUTMAP, len(out)))

    gp = os.path.join(A, "PC未命中.tsv")
    with open(gp, "w", encoding="utf-8", newline="\n") as fo:
        for ch, t in gaps:
            fo.write("%s\t%s\n" % (ch, t.replace("\r\n", "⏎")))
    print("未命中清单:", gp)


main()
