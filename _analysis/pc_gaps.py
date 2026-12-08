"""pc_gaps.py — 从 PC 自己的脚本（spt，XOR 0xFF 解密）里挖出全部台词，
离线算出「哪些台词在 map 里没有对应语音」，输出待确认清单（不需要玩）。

用法: pc_gaps.py            → _analysis\PC缺口清单.md / pc_gaps.tsv
"""
import sys, os, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SPT = os.path.join(GAME, "spt")
MAP = os.path.join(GAME, "JPVoice.map")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def load_map_keys():
    keys = set()
    for line in open(MAP, encoding="utf-8"):
        p = line.split("\t")
        if p and p[0]:
            keys.add(p[0])
    return keys


def extract_texts(path):
    """解密后按 [u16 长度][cp932 文本] 抽字符串；长度不可靠时退回 NUL 分隔扫描。"""
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out = []
    # 直接扫：连续的可打印 cp932 片段，含 \r\n
    i = 0
    n = len(b)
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
                    # 记录前面有两个字节的杂数据（不是长度），
                    # 真正的台词要么以说话人名开头，要么直接以 \r\n 开头
                    k = t.find("\r\n")
                    if k > 0 and not re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fffA-Za-z]{1,6}", t[:k]):
                        t = t[k:]
                    out.append(t)
            i = j
        i += 1
    return out


def main():
    keys = load_map_keys()
    print("map 键 %d 条" % len(keys))

    rows = []
    files = sorted(f for f in os.listdir(SPT) if f.endswith(".spt"))
    for f in files:
        chapter = f[:4]
        if not chapter.isdigit():
            continue
        texts = extract_texts(os.path.join(SPT, f))
        for t in texts:
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts:
                continue
            # 只关心"台词"：以「/（/『 开头，或 说话人名 + 引号
            line0 = parts[-1] if len(parts) >= 2 else parts[0]
            is_dialog = line0.lstrip().startswith(("「", "（", "『"))
            body = parts
            if body and NAME.match(body[0].strip()):
                body = body[1:]
            if not body or not body[0].lstrip().startswith(("「", "（", "『")):
                is_dialog = False
            key = norm("".join(body))
            full = norm(t)
            hit = (key in keys) or (full in keys)
            # 折行的前半句：是本句键的前缀也算覆盖
            pref = False
            if not hit:
                for k in (full, key):
                    if len(k) >= 6:
                        for mk in keys:
                            if mk.startswith(k):
                                pref = True
                                break
                    if pref:
                        break
            if not is_dialog and not (hit or pref):
                continue          # 旁白之类本来就没配音，不进清单
            rows.append((chapter, t, hit or pref, key))
        print("%s: 文本 %d 条" % (f, len(texts)))

    uniq = {}
    for ch, t, ok, key in rows:
        if ok:
            continue
        k = (ch, key)
        if k not in uniq:
            uniq[k] = t
    print("\nPC 台词段落 %d 条，其中**没有对应语音**的 %d 条（去重后）"
          % (len(rows), len(uniq)))

    out = [f"# PC 侧没有对应语音的台词（离线算出，无需游玩）", "",
           f"从 25 个 `spt\\*.spt`（XOR 0xFF 解密）抽出 {len(rows)} 段台词，",
           f"与 map 比对后剩下 **{len(uniq)} 条**没有对应语音。", "",
           "| 章 | 台词 |", "|---|---|"]
    tsv = ["chapter\ttext"]
    for (ch, key), t in sorted(uniq.items()):
        out.append("| %s | %s |" % (ch, t.replace("\r\n", "⏎")[:70]))
        tsv.append("%s\t%s" % (ch, t.replace("\r\n", "⏎")))
    open(os.path.join(A, "PC缺口清单.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    open(os.path.join(A, "pc_gaps.tsv"), "w", encoding="utf-8", newline="\n").write("\n".join(tsv) + "\n")
    print("写出 PC缺口清单.md / pc_gaps.tsv")

    by = collections.Counter(ch for ch, _ in uniq)
    print("按章:", dict(sorted(by.items())))


main()
