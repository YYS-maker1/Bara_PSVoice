"""map_refix.py — 按 R1（同一语音不喂两句）+ R4（文本必须吻合）做一轮受约束重配。

流程：
  1) 每章把 PC 显示行喂 JVTest，拿到 (累积文本, 实播ID, 命中的 map key)；
  2) 在该章的语音清单里给违规行找替代：说话人一致、没被别的行占用、文本最相似；
  3) 认不出来就标 NOMAP（不播）；
  4) 直接把修正写回 `JPVoice.map`（按"命中的 key"改 id/rec/章），改前留 .bak。

约束（按用户原则）：同章、同一说话人、一条语音只对应一句、文本要么包含要么高度相似
（敏感词差异放行）。

用法: python _analysis/map_refix.py [--apply]
"""
import collections
import difflib
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SPT = os.path.join(ROOT, "spt")
JVTEST = os.path.join(ROOT, "JVTest.exe")
MAP = os.path.join(ROOT, "JPVoice.map")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
OUT = os.path.join(A, "map_fix.tsv")

NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,8}$")
SENSITIVE = ["小使い", "小使", "処女", "犯", "淫", "陰間", "売春", "娼", "痴", "獣",
             "牝", "雌", "精", "孕", "堕", "姦", "虐", "豚", "便所", "穢", "非人",
             "乞食", "土方", "畜", "奴"]


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in "、。！？…―─「」『』（）()・,.!?\"'")


def body(s):
    k = s.find("「")
    return norm(s[k:] if k >= 0 else s)


def extract_texts(path):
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


def pc_lines(ch):
    p = os.path.join(SPT, "%s.spt" % ch)
    if not os.path.exists(p):
        return []
    out = []
    for t in extract_texts(p):
        for part in t.split("\r\n"):
            s = part.strip()
            if s:
                out.append(s)
    return out


def load_speakers():
    names = collections.Counter()
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        first = p[6].replace("\\n", "\n").split("\n")[0].strip()
        if NAME.fullmatch(first):
            names[first] += 1
    return [n for n, c in names.most_common() if c >= 3]


def load_voices():
    """{chapter: [(rec, id, speaker, body_text)]} 按 rec 排序"""
    out = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        raw = p[6].replace("\\n", "\n")
        first = raw.split("\n")[0].strip()
        spk = first if NAME.fullmatch(first) else ""
        out[p[0]].append((int(p[1]), p[4], spk, body(raw)))
    for k in out:
        out[k].sort()
    return out


def run(ch, feed):
    if os.path.exists(LOG):
        os.remove(LOG)
    fp = os.path.join(A, "eval", "fixfeed_%s.txt" % ch)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w", encoding="utf-8", newline="\n").write("\n".join(feed) + "\n")
    subprocess.run([JVTEST, "-c", str(int(ch)), fp], cwd=ROOT, capture_output=True)
    acc, selkey, pairs = [], "", []
    if not os.path.exists(LOG):
        return pairs
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if not line or line[0] == "#":
            continue
        f = line.rstrip("\r\n").split("\t")
        if len(f) < 4:
            continue
        k, v = f[1], f[3]
        if k == "SELF":
            acc.append(v)
            if len(acc) > 12:
                acc = acc[-12:]
        elif k == "SEL":
            selkey = v
        elif k in ("AV-DRY", "AV-PLAY"):
            pairs.append(("".join(acc), v, selkey, int(f[2]) if f[2].lstrip("-").isdigit() else -1))
            acc = []
    return pairs


def main():
    apply = "--apply" in sys.argv
    known = load_speakers()
    voices = load_voices()
    chapters = sorted(f[:4] for f in os.listdir(SPT) if f.endswith(".spt") and f[:4].isdigit())

    fixes = []       # (chapter, selkey, old_id, new_id, rec, sim, pc_text, why)
    dropped = []
    for ch in chapters:
        feed = pc_lines(ch)
        if not feed:
            continue
        pairs = run(ch, feed)
        inv = voices.get(ch, [])
        by_id = collections.defaultdict(list)
        for v in inv:
            by_id[v[1]].append(v)
        used = set()
        first_text = {}
        for text, vid, key, rec in pairs:
            used.add(vid)
            first_text.setdefault(vid, norm(text))

        # 第二遍：判违规并找替代
        seen = collections.Counter()
        for text, vid, key, rec in pairs:
            a = body(text)
            # 这个 ID 在本章里最贴合当前 PC 文本的那条记录
            cands = by_id.get(vid, [])
            cur = max(cands, key=lambda v: difflib.SequenceMatcher(a=a, b=v[3],
                      autojunk=False).ratio()) if cands else None
            b = cur[3] if cur else ""
            sim_cur = difflib.SequenceMatcher(a=a[-max(len(b) + 30, 40):], b=b,
                                              autojunk=False).ratio() if (a and b) else 0.0
            ok = bool(a and b and (b in a or a in b)) or sim_cur >= 0.90
            seen[vid] += 1
            dup = seen[vid] > 1 and first_text.get(vid) != norm(text)
            if ok and not dup:
                continue
            spk = ""
            for k in known:
                if text.strip().endswith(k):
                    spk = k
                    break
            best, bs = None, -1.0
            for vrec, vid2, vspk, vbody in inv:
                if vid2 in used:
                    continue
                if spk and vspk and spk != vspk:
                    continue
                if not vbody:
                    continue
                sc = difflib.SequenceMatcher(a=a[-max(len(vbody) + 30, 40):], b=vbody,
                                             autojunk=False).ratio()
                if vbody in a or a in vbody:
                    sc = max(sc, 0.99)
                if sc > bs:
                    best, bs = (vrec, vid2), sc
            if best and bs >= 0.92:
                used.add(best[1])
                fixes.append((ch, key, vid, best[1], best[0], bs, text,
                              "R4" if not ok else "R1"))
            else:
                dropped.append((ch, key, vid, text, "%.2f" % bs))
        print("%s: 对 %d，修正 %d，丢弃 %d" % (ch, len(pairs), len(fixes), len(dropped)), flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("chapter\tmap_key\told_id\tnew_id\trec\tsim\trule\tpc_text\n")
        for r in fixes:
            pc = r[6].replace("\t", " ").replace("\n", " ")[:80]
            f.write("%s\t%s\t%s\t%s\t%d\t%.3f\t%s\t%s\n" % (r[0], r[1], r[2], r[3], r[4], r[5], r[7], pc))
    print("\n可修正 %d 行，认不出（建议 NOMAP）%d 行 → %s" % (len(fixes), len(dropped), OUT))

    if not apply:
        for r in fixes[:5]:
            print("   %s  %s -> %s (%.2f) %s" % (r[0], r[2], r[3], r[5], r[6][:40]))
        print("（--apply 才写回 JPVoice.map）")
        return 0

    # 写回：按 (chapter, key) 替换 id/rec
    import shutil
    shutil.copy2(MAP, MAP + ".bak-refix")
    newid = {(r[0], r[1]): (r[3], r[4]) for r in fixes}
    lines, hit = [], 0
    for line in open(MAP, encoding="utf-8"):
        raw = line.rstrip("\n")
        p = raw.split("\t")
        if len(p) >= 5:
            k = (p[3], p[0])
            if k in newid:
                nid, nrec = newid[k]
                p[1] = nid
                p[4] = str(nrec)
                raw = "\t".join(p)
                hit += 1
        lines.append(raw)
    open(MAP, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("已写回 %d 行（备份 JPVoice.map.bak-refix）" % hit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
